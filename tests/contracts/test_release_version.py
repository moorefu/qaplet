# SPDX-License-Identifier: MIT
"""Exercise the checkout version check without building or running a supplied SDK."""
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from git_fixture import fixture_clone, isolated_git_module as setUpModule

ROOT = Path(__file__).resolve().parents[2]
ALPHA = "0.1.0-alpha.1"
PORTABLE = "0.2.0-alpha.1"
DX = "0.2.0-alpha.2"
INSTALLER = "0.2.0-alpha.3"


def copy_scripts(root):
    shutil.copytree(ROOT / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(ROOT / "VERSION", root / "VERSION")
    (root / "tests/fixtures/node-exceptions").mkdir(parents=True, exist_ok=True)


def replace_packaged_matrix(producer, root, components):
    from sdk import relative_identity

    name = "sdk/compat/matrix.json"
    shutil.copyfile(ROOT / "compat/matrix.json", root / name)
    identity = relative_identity(root / name, root)
    for rows in (producer["package"]["members"], producer["distribution"],
                 producer["sdk"]["components"], components):
        next(row for row in rows if row["file"] == name).update(identity)


class RuntimeVersionContract(unittest.TestCase):
    def check(self, root, *args, code=0):
        result = subprocess.run([sys.executable, "-B", "scripts/release_version.py", *args],
                                cwd=root, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, code, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "fail" if code else "pass")
        self.assertEqual(report["scope"], "runtime-version-source")
        self.assertIs(report["preview_ready"], False)
        self.assertIs(report["release_ready"], False)
        return report

    def test_invalid_matrix_writes_failure_reports(self):
        # Exercise matrix validation inside a private checkout, including on Actions.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture_clone(root)
            copy_scripts(root)
            matrix = root / "compat/matrix.json"
            matrix.parent.mkdir()
            for case, raw in (("missing", None), ("malformed", b"{"), ("absent", b'{"identity":{}}'),
                              ("boolean", b'{"identity":{"version":true}}')):
                if raw is not None:
                    matrix.write_bytes(raw)
                path = root / (case + ".json")
                for tool, args in (("sdk", ["matrix", "--report", str(path)]),
                                   ("release_alpha", ["--source-commit", "unused", "--build-report", "unused",
                                                      "--build-sha256", "unused", "--artifact-dir", "unused",
                                                      "--toolchain-archive", "unused"])):
                    with self.subTest(case=case, tool=tool):
                        result = subprocess.run([sys.executable, "-B", f"scripts/{tool}.py", *args],
                                                cwd=root, capture_output=True, timeout=30,
                                                env={**os.environ, "GITHUB_ACTIONS": "true"})
                        self.assertEqual(result.returncode, 1)
                        self.assertTrue(result.stdout, result.stderr)
                        report = json.loads(result.stdout)
                        self.assertEqual(report["status"], "fail")
                        self.assertIn("compat/matrix.json", report["reason"])
                        if tool == "sdk":
                            self.assertIs(report["report_written"], True)
                            saved = json.loads(path.read_bytes())
                            self.assertEqual((saved["status"], saved["reason"]), ("fail", report["reason"]))
                            self.assertEqual(saved["commands"], [])
                        else:
                            self.assertEqual(report["supply_status"], "fail")
                            self.assertIs(report["preview_ready"], False)
                            self.assertIs(report["release_ready"], False)

    def test_checkout_matches_cli_sdk_and_generated_identity(self):
        raw = (ROOT / "compat/matrix.json").read_bytes()
        version = json.loads(raw)["identity"]["version"]
        result = self.check(ROOT)
        self.assertEqual(result["version"], version)
        self.assertEqual(result["matrix_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(result["sdk_manifest_version"], version)
        self.assertEqual(result["cli_version_contract"], f"qaplet {version} (Embed SDK ABI 1)\n")
        self.assertEqual(result["sdk_abi"], 1)
        self.check(ROOT, "--alpha", code=int(version != ALPHA))

    def test_rehearsal_requires_exact_source_and_optional_tag_before_acquisition(self):
        from unittest.mock import patch
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import release_version
            import verification_release
            from version import product_version, tag
        value, commit = product_version(), "a" * 40

        def source(repo, *args):
            self.assertEqual(repo, ROOT)
            return {("rev-parse", "HEAD"): commit.encode(), ("show", "HEAD:VERSION"): (ROOT / "VERSION").read_bytes()}[args]

        with patch.object(release_version, "git_read", side_effect=source):
            check = release_version.check_request
            check(value, commit)
            check(value, commit, tag())
            check(value, commit, ref="refs/tags/" + tag(), sha=commit)
            for bad, proposed in ((tag(), None), (value + " ", None), ("1.02.3", None),
                                  (value, value), (value, tag() + "\n"), (value, "v99.99.99")):
                with self.subTest(version=bad, tag=proposed), self.assertRaises(ValueError):
                    check(bad, commit, proposed)
            for ref, sha in (("refs/tags/v99.99.99", commit), ("refs/tags/" + tag(), "b" * 40)):
                with self.assertRaises(ValueError):
                    check(value, commit, tag(), ref=ref, sha=sha)
            with self.assertRaises(ValueError):
                check(value, "b" * 40)
            with tempfile.TemporaryDirectory() as folder:
                args = ["verification_release.py", "assemble", "--version", value, "--tag", value, "--rehearse",
                        "--commit", commit, "--run-id", "1", "--attempt", "1", "--run", "absent",
                        "--catalog", "absent", "--output", str(Path(folder, "inventory"))]
                with patch.object(sys, "argv", args), patch.object(verification_release, "acquire") as acquire:
                    self.assertEqual(verification_release.main(), 1)
                    acquire.assert_not_called()
                report = json.loads(Path(folder, "inventory-assembly.json").read_bytes())
                self.assertIn("Tag", report["reason"])

    def test_rehearsal_binds_manual_main_run_and_five_host_plan(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            import verification_release as release

        commit, other = "a"*40, "b"*40
        args = SimpleNamespace(commit=commit, run_id="42", attempt="2", rehearse=True, version="1.0.0")
        run = dict(id=42, run_attempt=2, repository=dict(full_name="moorefu/qaplet", id=1440808250),
                   workflow_id=463757936, path=".github/workflows/ci.yml", status="completed", conclusion="success",
                   event="workflow_dispatch", head_branch="main", head_sha=commit)
        hosted = dict(GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REF="refs/heads/main",
                      GITHUB_WORKFLOW_REF="moorefu/qaplet/.github/workflows/release.yml@refs/heads/main",
                      GITHUB_WORKFLOW_SHA=commit, GITHUB_SHA=commit)
        with patch.object(release, "os") as host, patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            host.getenv.side_effect = hosted.get
            release.check_rehearsal_run(args, run)
            for change in (dict(event="pull_request"), dict(event="push"), dict(head_branch="other"),
                           dict(head_sha=other), dict(run_attempt=1), dict(workflow_id=1), dict(path="other")):
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, "manual qualification"):
                    release.acquire(args, dict(run, **change))
            for key in hosted.keys() - {"GITHUB_ACTIONS"}:
                with self.subTest(key=key), patch.dict(hosted, {key: other}), self.assertRaisesRegex(
                        ValueError, "release workflow"):
                    release.check_rehearsal_run(args, run)

        digest = hashlib.sha256(b"blob").hexdigest()
        source = dict(event="workflow_dispatch", ref="refs/heads/main", head=commit, base="", tree="t",
                      workflow=digest, inputs=digest)
        plan = dict(source=source, platform_scope="all")
        blobs = {"HEAD": commit.encode(), "HEAD^{tree}": b"t", "HEAD:.github/workflows/ci.yml": b"blob",
                 "HEAD:toolchains/qaplet.lock.json": b"blob"}
        with patch.object(release, "os") as host, patch.object(release, "check_qualification"), \
                patch.object(release, "git_read", side_effect=lambda repo, cmd, arg: blobs[arg]), \
                patch.object(release, "check_source", return_value=dict(version="2.0.0")):
            host.getenv.side_effect = {}.get
            with self.assertRaisesRegex(ValueError, "version differs"):
                release.assemble(plan, {}, args, run, [])
            for bad in (dict(source=source), dict(plan, platform_scope="product"),
                        *(dict(plan, source=dict(source, **change)) for change in (
                            dict(event="pull_request"), dict(ref="refs/pull/1/merge"), dict(head=other),
                            dict(base=other), dict(workflow="wrong"), dict(inputs="wrong")))):
                with self.subTest(plan=bad), self.assertRaisesRegex(ValueError, "five-platform"):
                    release.assemble(bad, {}, args, run, [])

    def test_repeated_release_inputs_cannot_override_invalid_values(self):
        for script, operation in (("release_version", []), ("verification_release", ["assemble"])):
            for flag in ("--tag", "--version", "--commit"):
                with self.subTest(script=script, flag=flag):
                    result = subprocess.run([sys.executable, "-B", f"scripts/{script}.py", *operation,
                                             flag, "wrong", flag, "replacement"],
                                            cwd=ROOT, capture_output=True, timeout=30)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(b"Duplicate release input", result.stderr)

    def test_workflow_checks_selected_source_before_downloading_provider_archives(self):
        job = json.loads((ROOT / ".github/workflows/release.yml").read_bytes())["jobs"]["candidate-assemble"]
        checkout, = [step for step in job["steps"] if step.get("uses", "").startswith("actions/checkout")]
        self.assertEqual(checkout["with"]["ref"], "${{ inputs.source_commit }}")
        runs = [step.get("run", "") for step in job["steps"]]
        guard, = [cmd for cmd in runs if "release_version.py" in cmd]
        assemble, = [cmd for cmd in runs if "verification_release.py" in cmd]
        self.assertLess(runs.index(guard), runs.index(assemble))
        for cmd in (guard, assemble):
            for flag in ('--version "$VERSION"', '--commit "$SOURCE"', '--tag="$TAG"'):
                self.assertIn(flag, cmd)

    def test_embedded_cli_payload_is_the_complete_matrix(self):
        raw = (ROOT / "compat/matrix.json").read_bytes()
        matrix = json.loads(raw)
        sha = hashlib.sha256(raw).hexdigest()
        header = (ROOT / "src/version_generated.h").read_text(encoding="utf-8").splitlines()
        self.assertIn(f'#define QAPLET_RUNTIME_VERSION "{matrix["identity"]["version"]}"', header)
        source = (ROOT / "src/capabilities_generated.h").read_text(encoding="utf-8")
        self.assertIn(f'#define QAPLET_MATRIX_SHA256 "{sha}"', source.splitlines())
        literals = source.split("static const char qaplet_capabilities_json[] =\n", 1)[1].split(";\n", 1)[0]
        payload = "".join(json.loads(line) for line in literals.splitlines())
        self.assertIn(f"#define QAPLET_CAPABILITIES_JSON_SIZE {len(payload.encode('ascii'))}", header)
        self.assertEqual(json.loads(payload), {**matrix, "matrix_sha256": sha})

    @unittest.skipUnless(os.environ.get("QAPLET_ALPHA_BUILD_SHA256"), "Select a retained Ubuntu SDK report")
    def test_selected_package_cannot_be_relabelled_across_versions(self):
        if __package__:
            from .test_sdk_package_version import rewrite_manifest
        else:
            from test_sdk_package_version import rewrite_manifest
        from sdk import BuildError, check_package, digest, recipe, recipe_identity

        raw = Path(os.environ["QAPLET_SDK_BUILD_REPORT"]).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), os.environ["QAPLET_ALPHA_BUILD_SHA256"])
        producer = json.loads(raw)
        supplied = Path(os.environ["QAPLET_SDK_ARTIFACT_DIR"])
        manifest = json.loads((supplied / "sdk/manifest.json").read_bytes())
        matrix = (supplied / "sdk/compat/matrix.json").read_bytes()
        original = json.loads(matrix)["identity"]["version"]
        self.assertEqual(manifest["version"], original)
        selected = self.check(ROOT)
        self.assertIn(original, ("0.1.0", ALPHA, PORTABLE, DX, INSTALLER, selected["version"]))
        if original == selected["version"]:
            check_package(producer, supplied)
            import local_check
            with local_check.selected_catalog(local_check.select_cases("engine")):
                check_package(producer, supplied)
        else:
            with self.assertRaisesRegex(BuildError, "unsupported SDK version"):
                check_package(producer, supplied)

        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory) / "artifacts"
            shutil.copytree(supplied, copy)

            def rejected(receipt, reason):
                with self.assertRaises(BuildError) as caught:
                    check_package(receipt, copy)
                self.assertEqual(str(caught.exception), reason)

            if original == selected["version"]:
                rejected(rewrite_manifest(producer, copy, "capability_names", []),
                         "SDK manifest capability names differ from the public contract")
                restored = rewrite_manifest(producer, copy, "capability_names", manifest["capability_names"])
                check_package(restored, copy)
                for field in ("sdk_recipe_id", "recipe_files"):
                    with self.subTest(record=field):
                        build = deepcopy(producer["build"])
                        build[field] = [] if field == "recipe_files" else "0" * 64
                        build["sha256"] = digest({k: v for k, v in build.items() if k != "sha256"})
                        rejected(dict(restored, build=build), "SDK package differs from the producer build recipe")
                for key in ("original", "retained"):
                    with self.subTest(snapshot=key):
                        snapshot = deepcopy(producer["build_input_snapshot"])
                        entry = next(row for row in snapshot["inputs"] if row["file"] == "compat/matrix.json")
                        entry[key]["sha256"] = "0" * 64
                        rejected(dict(restored, build_input_snapshot=snapshot),
                                 "SDK version input differs from the producer snapshot: compat/matrix.json")

            mismatch = "SDK version input differs from the build recipe: "
            other = selected["version"]
            if original == other:
                other = ALPHA if original == "0.1.0" else "0.1.0"
            changed = rewrite_manifest(producer, copy, "version", other)
            if original == selected["version"]:
                rejected(changed, "SDK package has an unsupported SDK version")
                changed = rewrite_manifest(producer, copy, "version", original)
            else:
                rejected(changed, "SDK version differs from the packaged capability matrix")
                replace_packaged_matrix(changed, copy, manifest["components"])
                changed = rewrite_manifest(changed, copy, "components", manifest["components"])
                rejected(changed, mismatch + "compat/matrix.json")

            # Align all version inputs except one header digest in each negative copy.
            for name in ("src/version_generated.h", "src/capabilities_generated.h"):
                with self.subTest(header=name):
                    files = recipe()
                    next(row for row in files if row["path"] == name)["sha256"] = selected["matrix_sha256"]
                    bad = recipe_identity(files, producer["input_lock"]["input_id"])
                    receipt = dict(changed, sdk_recipe={**changed["sdk_recipe"], **bad},
                                   sdk={**changed["sdk"], "recipe_id": bad["sha256"]})
                    rejected(rewrite_manifest(receipt, copy, "sdk_recipe_id", bad["sha256"]), mismatch + name)

    def test_alpha_documents_must_match_the_matrix(self):
        from unittest.mock import patch
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            from release_version import check_documents, check_source
            facts = check_source()
        self.assertEqual(facts["version"], (ROOT / "VERSION").read_text(encoding="ascii").removesuffix("\n"))
        releases = ROOT / "docs/releases"
        notes = (releases / ("v" + INSTALLER) / "RELEASE-NOTES.md").read_text(encoding="utf-8")
        self.assertTrue(notes.startswith(f"# Qaplet v{INSTALLER} · Offline Installer Preview\n"))
        self.assertIn(f"`qaplet {INSTALLER} (Embed SDK ABI 1)`", notes)
        notes = (releases / ("v" + DX) / "RELEASE-NOTES.md").read_text(encoding="utf-8")
        self.assertTrue(notes.startswith(f"# Qaplet v{DX} · Developer Experience Preview\n"))
        self.assertIn(f"`qaplet {DX} (Embed SDK ABI 1)`", notes)
        previous = (releases / ("v" + PORTABLE) / "RELEASE-NOTES.md").read_text(encoding="utf-8")
        self.assertTrue(previous.startswith(f"# Qaplet v{PORTABLE} · Portable Application Preview\n"))
        self.assertIn(f"`qaplet {PORTABLE} (Embed SDK ABI 1)`", previous)
        # Do not relabel the Runtime Preview SBOM for a later preview.
        with self.assertRaisesRegex(ValueError, "SBOM version"):
            check_documents(ROOT / "docs/releases" / ("v" + ALPHA), facts)

    def test_frozen_runtime_preview_documents(self):
        from unittest.mock import patch
        with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
            from release_version import check_documents
        if __package__:
            from .runtime_preview_fixture import MATRIX_SHA256
        else:
            from runtime_preview_fixture import MATRIX_SHA256
        facts = dict(version=ALPHA, sdk_abi=1, cli_version_contract=f"qaplet {ALPHA} (Embed SDK ABI 1)\n",
                     matrix_sha256=MATRIX_SHA256)
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            release = ROOT / "docs/releases" / ("v" + ALPHA)
            for name in ("SBOM.json", "RELEASE-NOTES.md", "SOURCES.json"):
                shutil.copyfile(release / name, directory / name)
            check_documents(directory, facts)
            for name, value in (("SBOM.json", ALPHA), ("SBOM.json", facts["matrix_sha256"]),
                                ("RELEASE-NOTES.md", "v" + ALPHA), ("RELEASE-NOTES.md", "ABI 1"),
                                ("RELEASE-NOTES.md", "examples-" + ALPHA)):
                with self.subTest(document=name, value=value):
                    path = directory / name
                    original = path.read_bytes()
                    path.write_bytes(original.replace(value.encode(), b"stale", 1))
                    with self.assertRaises(ValueError):
                        check_documents(directory, facts)
                    path.write_bytes(original)

            path = directory / "SBOM.json"
            raw = path.read_bytes()
            for ref in ("sdk", "cli", "examples", "lib-x86_64", "lib-aarch64", "sdk_abi"):
                with self.subTest(component=ref):
                    sbom = json.loads(raw)
                    components = {c["bom-ref"]: c for c in sbom["components"]}
                    if ref == "sdk_abi":
                        prop, = [p for p in components["sdk"]["properties"] if p["name"] == "qaplet:sdk_abi"]
                        prop["value"] = "2"
                    else:
                        components[ref]["version"] = "0.1.0"
                    path.write_bytes(json.dumps(sbom).encode())
                    with self.assertRaises(ValueError):
                        check_documents(directory, facts)
            path.write_bytes(raw)
            (directory / "SOURCES.json").write_bytes(b"{}")
            with self.assertRaises(ValueError):
                check_documents(directory, facts)

    def test_stale_headers_and_regenerated_non_target_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            copy_scripts(root)
            matrix = json.loads((ROOT / "compat/matrix.json").read_bytes())
            files = ["compat/matrix.json", "compat/matrix.schema.json", "toolchains/node-oracle.lock.json",
                     "third_party/quickjs/source.lock.json", "src/node_buffer.js", "include/qaplet.h",
                     *(case["source"] for case in matrix["cases"])]
            for name in set(files):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, root / name)

            def regenerate():
                subprocess.run([sys.executable, "-B", "scripts/capabilities.py"], cwd=root, check=True, timeout=30)

            regenerate()
            self.check(root)
            matrix["identity"]["version"] = "99.0.0"
            (root / "compat/matrix.json").write_text(json.dumps(matrix), encoding="utf-8")
            self.assertIn("VERSION", self.check(root, code=1)["reason"])
            (root / "VERSION").write_bytes(b"99.0.0\n")
            self.assertIn("drift", self.check(root, code=1)["reason"])
            regenerate()
            self.assertEqual(self.check(root)["version"], "99.0.0")
            self.assertIn("version", self.check(root, "--alpha", code=1)["reason"].lower())


if __name__ == "__main__":
    unittest.main()
