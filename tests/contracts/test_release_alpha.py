# SPDX-License-Identifier: MIT
"""Offline Alpha supply checks. Only the integration cases require a real producer."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "scripts/release_alpha.py"
TARGET = "0.1.0-alpha.1"


def write_fixture(path, raw, pin=None):
    path.write_bytes(raw)
    return dict(build_report=path, build_sha256=pin or hashlib.sha256(raw).hexdigest())


def digest(body):
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def reference_dependencies(directory):
    """Read independently retained GCC depfiles and input bytes, without using effective_headers."""
    cache = next(p for p in directory.parents if p.name == ".cache")
    units = {"launch", "loader", "start", "systemcall", "packer-apelink", "packer-blake2b",
             "packer-notice", "packer-parsesupportvector"}
    deps = {}
    for unit in sorted(units):
        raw = (directory / (unit + ".o.d")).read_text(encoding="utf-8")
        target, paths = raw.replace("\\\n", " ").split(":", 1)
        if PurePosixPath(target).name != unit + ".o":
            raise ValueError("Unexpected compiler dependency target")
        for name in paths.split():
            # Remap Ubuntu cache paths to the explicitly selected physical cache.
            rel = PurePosixPath(name.split("/.cache/", 1)[1])
            if rel.is_absolute() or ".." in rel.parts or "\\" in name or ":" in name:
                raise ValueError("Invalid dependency path")
            if rel.parts[:2] == ("sources", "ape-loader"):
                logical = "ape/" + "/".join(rel.parts[3:])
            elif rel.parts[:2] == ("toolchains", "cosmocc"):
                logical = "cosmocc/" + "/".join(rel.parts[4:])
            else:
                logical = "patched/" + (cache / rel).relative_to(directory / "source").as_posix()
            raw_input = (cache / rel).read_bytes()
            deps[name] = dict(path=logical, size_bytes=len(raw_input), sha256=hashlib.sha256(raw_input).hexdigest())
    return list(deps.values())


def package_tools():
    if __package__:
        from .test_sdk_package_version import rewrite_manifest, relative_identity
    else:
        from test_sdk_package_version import rewrite_manifest, relative_identity
    return rewrite_manifest, relative_identity


class AlphaCLI(unittest.TestCase):
    def check_cli(self, expected_exit=1, **inputs):
        argv = [sys.executable, "-B", str(CLI)]
        for key, value in inputs.items():
            argv.extend(["--" + key.replace("_", "-"), str(value)])
        result = subprocess.run(argv, capture_output=True, cwd=ROOT, timeout=90)
        self.assertEqual(result.returncode, expected_exit, result.stderr or result.stdout)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "fail" if expected_exit else "pass")
        self.assertEqual(report["target_version"], TARGET)
        self.assertIs(report["preview_ready"], False)
        self.assertIs(report["release_ready"], False)
        return report


class AlphaInvocation(unittest.TestCase):
    """Ubuntu paths are producer data, even when the reader runs on Windows."""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(ROOT / "scripts"))
        try:
            import release_alpha
        finally:
            sys.path.pop(0)
        cls.reader = release_alpha
        cls.locked = release_alpha.input_lock.InputLock()

    checkout = "/home/runner/work/qaplet/qaplet"
    m3 = "out/m3-ci/supply/sdk"
    caller = "M0 Fast / Cross / Full (locked inputs)"

    def producer(self, target):
        root = self.checkout
        cache = root + "/.cache"
        run = "239ad098-c93a-4fde-944a-746f256ba42d"
        output = f"{root}/{target}/artifacts"
        evidence = f"{root}/{target}/evidence/{run}"
        entry = self.reader.identity(ROOT / "scripts/sdk.py")
        invocation = dict(argv=["scripts/sdk.py", "build", "--output-dir", target + "/artifacts",
                                "--report", target + "/build.json"], cwd=root,
                          entrypoint=dict(original=dict(entry, path=root + "/scripts/sdk.py"),
                                          retained=dict(entry, path=evidence + "/consumer-entrypoint.py")))
        engine = self.locked.component("quickjs")
        source = self.reader.quickjs_source.cache_path(
            argparse.Namespace(cache=PurePosixPath(cache) / "quickjs"), engine)
        helper = cache + "/sources/ape-loader/" + self.locked.component("ape_helpers")["commit"]
        ci = dict(run_id="49638892736", run_attempt="1", workflow=self.caller, commit="ab" * 20,
                  runner_name="GitHub Actions 1000146811", runner_os="Linux", runner_arch="X64",
                  image_os="ubuntu24", image_version="20261129.29.1")
        member = dict(file="sdk/application.c", path=output + "/sdk/application.c")
        return dict(ci=ci, sdk_recipe=dict(git_commit=ci["commit"]), report_id=run,
                    build_input_snapshot=dict(invocation=invocation), evidence_directory=evidence,
                    input_reports={"before-source": dict(path=evidence + "/before-quickjs-source.json")},
                    build_directory=cache + "/build/sdk/" + run, source=dict(path=str(source)),
                    native_toolchain=dict(original_tree=cache + "/toolchains/cosmocc/hash/tree"),
                    portable_helpers=dict(source=dict(files=[dict(path=helper + "/LICENSE")])),
                    artifacts=[dict(path=output + "/qaplet-host.com")],
                    distribution=[member], sdk=dict(components=[member.copy()]))

    def check(self, producer):
        return self.reader.check_invocation(producer, self.checkout, self.locked)

    def test_direct_sdk_layouts(self):
        # The same caller dispatches both portable-build and the reusable M3 workflow.
        for target, workflow in (("out/sdk", None), ("out/sdk", self.caller),
                                 ("out/sdk", "Qaplet CI"), (self.m3, "Qaplet CI"),
                                 (self.m3, "Runtime verification and manual endurance"),
                                 (self.m3, self.caller), (self.m3, "M3 acceptance evidence")):
            with self.subTest(target=target, workflow=workflow):
                producer = self.producer(target)
                if workflow is None:
                    producer["ci"] = None
                else:
                    producer["ci"]["workflow"] = workflow
                self.assertEqual(str(self.check(producer)), producer["evidence_directory"])

    def test_standalone_m3_cannot_claim_default_sdk_layout(self):
        producer = self.producer("out/sdk")
        producer["ci"]["workflow"] = "M3 acceptance evidence"
        with self.assertRaisesRegex(ValueError, "invocation"):
            self.check(producer)

    def test_m3_requires_complete_ci_identity(self):
        producer = self.producer(self.m3)
        ci = producer["ci"]
        for field, other in dict(run_id="0", run_attempt="01", workflow="Fast", commit="cd" * 20,
                                 runner_os="Windows", runner_arch="ARM64", image_os="windows22",
                                 runner_name=" ", image_version=" ").items():
            missing = ci.copy()
            del missing[field]
            for changed in (missing, dict(ci, **{field: other}), dict(ci, **{field: True})):
                with self.subTest(field=field, changed=changed), self.assertRaisesRegex(ValueError, "invocation"):
                    self.check(dict(producer, ci=changed))
        for changed in (None, {}, dict(ci, workflow="M3 acceptance"), dict(ci, extra="unbound")):
            with self.subTest(ci=changed), self.assertRaisesRegex(ValueError, "invocation"):
                self.check(dict(producer, ci=changed))

    def test_m3_paths_are_not_interchangeable(self):
        for target in ("out/other", self.m3 + "-copy", "out/m3-ci/supply/./sdk"):
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, "invocation"):
                self.check(self.producer(target))
        local = self.producer("out/sdk")
        for field in ("evidence_directory", "input_reports", "artifacts", "distribution", "sdk"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.check(dict(self.producer(self.m3), **{field: local[field]}))
        for index, replacement in ((3, "out/sdk/artifacts"), (5, "out/sdk/build.json"), (6, "--controlled-probe")):
            producer = self.producer(self.m3)
            argv = producer["build_input_snapshot"]["invocation"]["argv"]
            argv[index:index + 1] = [replacement]
            with self.subTest(argument=replacement), self.assertRaisesRegex(ValueError, "invocation"):
                self.check(producer)


class AlphaContract(AlphaCLI):
    def test_checkout_alone_cannot_substitute_for_originals(self):
        matrix = (ROOT / "compat/matrix.json").read_bytes()
        report = self.check_cli(source_commit="ab" * 20, build_report="missing-build.json",
                                build_sha256="cd" * 32, artifact_dir="artifacts",
                                toolchain_archive="missing.zip")
        self.assertEqual(report["version"], json.loads(matrix)["identity"]["version"])
        self.assertEqual(report["matrix_sha256"], hashlib.sha256(matrix).hexdigest())
        self.assertEqual(report["supply_status"], "fail")
        self.assertIn("missing-build.json", report["reason"])

    def test_invalid_originals_fail_before_consuming_supply(self):
        with tempfile.TemporaryDirectory() as directory:
            build = Path(directory) / "build.json"
            for raw, pin, message in [
                (b'{"status":"pass"}', "cd" * 32, "SHA-256"),
                (b'{"status":"fail","status":"pass"}', None, "Duplicate JSON key"),
                (b'{"status":"pass","preview_ready":true}', None, "producer"),
            ]:
                with self.subTest(message=message):
                    report = self.check_cli(source_commit="ab" * 20, **write_fixture(build, raw, pin),
                                            artifact_dir=directory, toolchain_archive=build)
                    self.assertEqual(report["supply_status"], "fail")
                    self.assertIn(message, report["reason"])


@unittest.skipUnless(os.environ.get("QAPLET_ALPHA_BUILD_SHA256"),
                     "Select an independent build digest and retained Ubuntu supply")
class SuppliedAlphaContract(AlphaCLI):
    def setUp(self):
        self.inputs = dict(source_commit=os.environ["QAPLET_ALPHA_SOURCE_COMMIT"],
                           build_report=Path(os.environ["QAPLET_SDK_BUILD_REPORT"]),
                           build_sha256=os.environ["QAPLET_ALPHA_BUILD_SHA256"],
                           artifact_dir=Path(os.environ["QAPLET_SDK_ARTIFACT_DIR"]),
                           toolchain_archive=Path(os.environ["QAPLET_ALPHA_TOOLCHAIN_ARCHIVE"]))
        self.producer = json.loads(self.inputs["build_report"].read_bytes())

    def rejected(self, message, **changes):
        report = self.check_cli(**{**self.inputs, **changes})
        self.assertEqual(report["supply_status"], "fail")
        self.assertIn(message, report["reason"])

    def test_real_originals_and_target_version_are_independent(self):
        version = json.loads((ROOT / "compat/matrix.json").read_bytes())["identity"]["version"]
        report = self.check_cli(int(version != TARGET), **self.inputs)
        self.assertEqual(report["supply_status"], "pass", report["reason"])
        self.assertEqual(report["version"], version)
        if version != TARGET:
            self.assertIn("version", report["reason"])
        self.assertEqual(report["source_commit"], self.inputs["source_commit"])
        self.assertEqual(report["input_lock"], self.producer["input_lock"])
        self.assertEqual(report["recipe_sha256"], self.producer["sdk_recipe"]["sha256"])
        self.assertEqual(report["sdk_abi"], 1)
        self.assertEqual(report["cli_version_contract"], f"qaplet {version} (Embed SDK ABI 1)\n")
        self.assertEqual(report["member_count"], len(self.producer["package"]["members"]))
        self.assertEqual(report["command_count"], len(self.producer["commands"]))
        required = report["required_helper_inputs"]
        self.assertEqual(required["count"], 58)
        self.assertEqual(required["basis"], "locked-recipe-depfiles")
        self.assertEqual(report["producer_depfiles"], "unproven")
        for directory in os.environ.get("QAPLET_ALPHA_HELPER_DEPFILES", "").split(os.pathsep):
            if directory:
                with self.subTest(reference=directory):
                    reference = reference_dependencies(Path(directory))
                    self.assertEqual(len(reference), required["count"])
                    self.assertEqual(digest(dict(input_id=report["input_lock"]["input_id"], dependencies=reference)),
                                     required["sha256"])
        self.assertEqual(set(report["executables"]), {"qaplet", "qaplet-host", "qaplet-example", "qaplet-m2-example"})
        for name, observed in report["executables"].items():
            raw = (self.inputs["artifact_dir"] / (name + ".com")).read_bytes()
            self.assertEqual(observed, {"sha256": hashlib.sha256(raw).hexdigest(), "size_bytes": len(raw)})
        self.assertIs(report["signed_attestation"], False)
        self.assertEqual(report["libc_source"], "unproven")
        for key, name in [("sdk_archive", "qaplet-sdk.zip"), ("cli", "qaplet.com"),
                          ("loader", "ape-aarch64.elf")]:
            data = (self.inputs["artifact_dir"] / name).read_bytes()
            self.assertEqual(report[key]["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(report["toolchain_archive"]["sha256"], self.producer["toolchain"]["archive"]["sha256"])

    def test_wrong_selection_and_missing_toolchain_original(self):
        self.rejected("commit", source_commit="ab" * 20)
        self.rejected("SHA-256", build_sha256="cd" * 32)
        self.rejected("SHA-256", build_report=self.inputs["artifact_dir"] / "sdk/manifest.json")
        self.rejected("missing.zip", toolchain_archive=self.inputs["artifact_dir"] / "missing.zip")
        self.rejected("size", toolchain_archive=self.inputs["artifact_dir"] / "qaplet-sdk.zip")

    def test_boolean_cli_exit_is_not_an_integer(self):
        snapshot = copy.deepcopy(self.producer["build_input_snapshot"])
        version, = [case for case in snapshot["contract"]["cli_cases"] if case[0] == "version"]
        self.assertEqual(version[2], 0)
        version[2] = False
        self.reject_mutation("CLI", build_input_snapshot=snapshot)

    def test_contradictions_rejected_even_with_a_fresh_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            build = Path(directory) / "build.json"
            for key, value, message in [
                ("schema_version", True, "producer"),
                ("status", "fail", "producer"),
                ("build", {**self.producer["build"], "recipe_files": []}, "recipe"),
                ("build_input_snapshot", {"contract": {"cli_cases": []}}, "CLI"),
                ("controlled_probe", True, "producer"),
                ("commands", [{**self.producer["commands"][0], "timed_out": True}], "command"),
                ("package", {**self.producer["package"], "manifest": {
                    **self.producer["package"]["manifest"], "file": "other.json"}}, "manifest"),
                ("sdk_recipe", {**self.producer["sdk_recipe"], "working_tree_dirty": True}, "recipe"),
                ("source", {**self.producer["source"], "commit": "ab" * 20}, "QuickJS"),
                ("distribution", self.producer["distribution"] * 2, "distribution"),
            ]:
                with self.subTest(key=key):
                    raw = json.dumps({**self.producer, key: value}).encode()
                    self.rejected(message, **write_fixture(build, raw))

    def reject_mutation(self, message, supplied=None, **changes):
        with tempfile.TemporaryDirectory() as directory:
            raw = json.dumps({**self.producer, **changes}).encode()
            selection = write_fixture(Path(directory) / "build.json", raw)
            self.rejected(message, **selection, artifact_dir=supplied or self.inputs["artifact_dir"])

    def test_invocation_must_match_producer_entrypoint_and_layout(self):
        for case in ("missing", "cflag", "cwd", "entrypoint", "retained", "argument", "evidence"):
            with self.subTest(case=case):
                snapshot = copy.deepcopy(self.producer["build_input_snapshot"])
                call = snapshot["invocation"]
                changes = {}
                if case == "missing":
                    del snapshot["invocation"]
                elif case == "cflag":
                    call["argv"].append("--cflag=-O0")
                elif case == "cwd":
                    call["cwd"] += "/different"
                elif case == "entrypoint":
                    for ref in call["entrypoint"].values():
                        ref["sha256"] = "ab" * 32
                elif case == "retained":
                    call["entrypoint"]["retained"]["path"] = call["entrypoint"]["original"]["path"]
                elif case == "argument":
                    call["argv"][-1] = "out/other.json"
                else:
                    changes["evidence_directory"] = call["cwd"] + "/wrong/evidence/" + self.producer["report_id"]
                self.reject_mutation("invocation", build_input_snapshot=snapshot, **changes)

    def test_rehashed_build_must_match_production_inputs(self):
        build = self.producer["build"]
        for key, replacement in [
            ("flags", [*build["flags"], "-O0"]),
            ("quickjs_sources", build["quickjs_sources"][::-1]),
            ("portable_helpers_sha256", "ad" * 32),
            ("native_helpers_sha256", "ad" * 32),
            ("source_date_epoch", False),
        ]:
            for remove in (False, True):
                with self.subTest(field=key, removed=remove):
                    changed = {**build, key: replacement}
                    if remove:
                        del changed[key]
                    self.rejected_build(changed)

    def rejected_build(self, build, message="recipe", **changes):
        body = {k: v for k, v in build.items() if k != "sha256"}
        self.reject_mutation(message, build={**body, "sha256": digest(body)}, **changes)

    def reject_portable_mutation(self, portable):
        portable["sha256"] = digest({k: v for k, v in portable.items() if k != "sha256"})
        self.rejected_build({**self.producer["build"], "portable_helpers_sha256": portable["sha256"]},
                            "helper", portable_helpers=portable)

    def test_helper_identity_and_source_inventories_cannot_be_self_certified(self):
        build = self.producer["build"]
        for case in ("portable sources", "empty dependencies", "changed header", "loader segments"):
            with self.subTest(check=case):
                portable = copy.deepcopy(self.producer["portable_helpers"])
                if case == "portable sources":
                    portable["source"]["files"].pop()
                elif case == "empty dependencies":
                    portable["effective_headers"] = []
                elif case == "changed header":
                    header = next(r for r in portable["effective_headers"] if "/include/" in r["path"])
                    header["sha256"] = "ab" * 32
                else:
                    portable["loader_loads"] = []
                self.reject_portable_mutation(portable)
        native = copy.deepcopy(self.producer["native_toolchain"])
        native["helpers"][0]["derived_sha256"] = "ab" * 32
        native["helper_set_sha256"] = hashlib.sha256(json.dumps(native["helpers"], sort_keys=True).encode()).hexdigest()
        with self.subTest(check="derived native helper"):
            self.rejected_build({**build, "native_helpers_sha256": native["helper_set_sha256"]},
                                "helper", native_toolchain=native)
        with self.subTest(check="engine inputs"):
            self.reject_mutation("QuickJS", engine_input_snapshot=self.producer["engine_input_snapshot"][:-1])
        with self.subTest(check="cache claim"):
            native = self.producer["native_toolchain"]
            self.reject_mutation("command", native_toolchain={**native, "cache_reused": not native["cache_reused"]})

    def test_helper_dependencies_must_cover_the_locked_recipe(self):
        for case in ("omitted source header", "omitted toolchain header", "substituted input"):
            with self.subTest(case=case):
                portable = copy.deepcopy(self.producer["portable_helpers"])
                deps = portable["effective_headers"]
                suffix = "/libc/macros.h" if case == "omitted source header" else "/libc/assert.h"
                row = next(r for r in deps if r["path"].endswith(suffix))
                if case == "substituted input":
                    # Same count, unique paths and genuine locked bytes, but a different set.
                    license_file = next(r for r in portable["source"]["files"] if r["path"].endswith("/LICENSE"))
                    row.update({k: license_file[k] for k in ("path", "sha256", "size_bytes")})
                else:
                    deps.remove(row)
                self.reject_portable_mutation(portable)

    def test_nested_commands_require_integer_exit_codes(self):
        native = copy.deepcopy(self.producer["native_toolchain"])
        packing = copy.deepcopy(self.producer["packing"])
        artifacts = copy.deepcopy(self.producer["artifacts"])
        for section, body, commands in (
            ("native_toolchain", native, native["conversion_commands"]),
            ("packing", packing, packing[0]["commands"]),
            ("artifacts", artifacts, artifacts[0]["audit"]["commands"]),
        ):
            with self.subTest(section=section):
                if section == "native_toolchain" and native["cache_reused"]:
                    self.skipTest("A fresh native view is required for nested conversion commands")
                commands[0]["exit_code"] = False
                self.reject_mutation("command", **{section: body})

    def test_conversion_logs_require_locked_layout_indices(self):
        native = copy.deepcopy(self.producer["native_toolchain"])
        if native["cache_reused"]:
            self.skipTest("A fresh native toolchain view is required for the conversion log regression")
        commands = copy.deepcopy(self.producer["commands"])
        last = native["conversion_commands"][-1]
        position = commands.index(last)
        for channel in ("stdout", "stderr"):
            key = channel + "_log"
            last[key] = last[key].rsplit("/", 1)[0] + "/assimilate-999999." + channel + ".log"
        commands[position] = last
        self.reject_mutation("command", commands=commands, native_toolchain=native)

    def test_successful_commands_must_cover_the_ordered_build(self):
        commands = self.producer["commands"]
        index = next(i for i, c in enumerate(commands) if c["stdout_log"].endswith("/sdk-compile-0.stdout.log"))
        for case, records in [
            ("one success", commands[:1]),
            ("missing final verification", commands[:-1]),
            ("duplicate instead of compile", commands[:index] + [commands[index + 1]] + commands[index + 1:]),
            ("reordered inputs", [commands[1], commands[0], *commands[2:]]),
            ("extra", commands + commands[:1]),
        ]:
            with self.subTest(case=case):
                self.reject_mutation("command", commands=records)
        for step in ("helper-loader", "sdk-compile-0", "sdk-archive", "qaplet-host-link",
                     "qaplet-example-repack", "qaplet-m2-example-pe-imports"):
            with self.subTest(step=step):
                altered = copy.deepcopy(commands)
                record = next(c for c in altered if c["stdout_log"].endswith("/" + step + ".stdout.log"))
                record["argv"] = commands[0]["argv"]
                self.reject_mutation("command", commands=altered)

    def test_executable_paths_sidecars_and_build_inputs_cannot_be_detached(self):
        snapshot = self.producer["build_input_snapshot"]
        with self.subTest(case="missing compiler inputs"):
            self.reject_mutation("input", build_input_snapshot={**snapshot, "inputs": []})
        for case in ("wrong path", "missing maps", "other build log"):
            with self.subTest(case=case):
                rows = copy.deepcopy(self.producer["artifacts"])
                if case == "wrong path":
                    rows[-1]["path"] = rows[1]["path"]
                elif case == "missing maps":
                    rows[-1]["audit"]["maps"] = []
                else:
                    rows[-1]["build_commands"] = rows[-1]["audit"]["maps"][0]
                self.reject_mutation("artifact", artifacts=rows)

    def test_each_executable_requires_a_passing_audit(self):
        for i, artifact in enumerate(self.producer["artifacts"]):
            with self.subTest(artifact=artifact["name"]):
                rows = copy.deepcopy(self.producer["artifacts"])
                rows[i]["audit"]["status"] = "fail"
                self.reject_mutation(artifact["name"], artifacts=rows)

    def test_production_paths_must_match_the_invocation_output(self):
        for member, scope in (("sdk/application.c", "both"), ("sdk/host-cli.c", "distribution"),
                              ("sdk/process-child.c", "components"), ("qaplet-sdk.zip", "distribution")):
            with self.subTest(member=member, scope=scope):
                distribution = copy.deepcopy(self.producer["distribution"])
                sdk = copy.deepcopy(self.producer["sdk"])
                for label, rows in (("distribution", distribution), ("components", sdk["components"])):
                    if scope in ("both", label):
                        row = next(item for item in rows if item["file"] == member)
                        row["path"] = "/other-build/artifacts/" + member
                self.reject_mutation(member, distribution=distribution, sdk=sdk)

    def test_compiled_distribution_sources_must_match_verified_inputs(self):
        rewrite_manifest, relative_identity = package_tools()
        # Update the public inventory, manifest, ZIP and all digests together.
        with tempfile.TemporaryDirectory() as directory:
            supplied = Path(directory) / "artifacts"
            shutil.copytree(self.inputs["artifact_dir"], supplied)
            for name in ("application.c", "application-m2.c", "application-node.c", "embed.c",
                         "modules/node-minimal.mjs", "node-tty/tty-sdk.mjs", "m2-example-input.bin",
                         "node-writable/default-hard-limits.mjs", "node-abort/event-target.mjs",
                         "types/node-module.d.ts", "host-cli.c", "sdk_temp.h", "process-child.c"):
                with self.subTest(source=name):
                    producer = copy.deepcopy(self.producer)
                    member = "sdk/" + name
                    path = supplied / member
                    original = path.read_bytes()
                    path.write_bytes(original + b"\n/* changed */\n")
                    try:
                        manifest = json.loads((supplied / "sdk/manifest.json").read_bytes())
                        for items in (manifest["components"], producer["package"]["members"],
                                      producer["distribution"], producer["sdk"]["components"]):
                            row = next(item for item in items if item["file"] == member)
                            row.update(relative_identity(path, supplied))
                        changed = rewrite_manifest(producer, supplied, "components", manifest["components"])
                        self.reject_mutation(member, supplied, **changed)
                    finally:
                        path.write_bytes(original)
                        shutil.copyfile(self.inputs["artifact_dir"] / "sdk/manifest.json", supplied / "sdk/manifest.json")

    def test_coherent_manifest_cannot_mask_a_false_identity_or_missing_executable(self):
        rewrite_manifest, _ = package_tools()
        # Reuse the package contract's ZIP rewrite so both outer and inner hashes agree.
        with tempfile.TemporaryDirectory() as directory:
            supplied = Path(directory) / "artifacts"
            shutil.copytree(self.inputs["artifact_dir"], supplied)
            for case in ("false digest", "missing example"):
                with self.subTest(case=case):
                    producer = copy.deepcopy(self.producer)
                    rows = producer["artifacts"]
                    if case == "false digest":
                        next(x for x in rows if x["name"] == "qaplet-host")["sha256"] = "cd" * 32
                    else:
                        rows[:] = [x for x in rows if x["name"] != "qaplet-example"]
                    claims = [dict(name=r["name"], file=r["name"] + ".com", sha256=r["sha256"],
                                   size_bytes=r["size_bytes"]) for r in rows]
                    changed = rewrite_manifest(producer, supplied, "artifacts", claims)
                    self.reject_mutation("artifact", supplied, **changed)

    def test_physical_copies_require_the_zip_and_its_actual_members(self):
        with tempfile.TemporaryDirectory() as directory:
            artifacts = Path(directory) / "artifacts"
            shutil.copytree(self.inputs["artifact_dir"], artifacts)
            for name in ("qaplet-sdk.zip", "qaplet.com", "ape-aarch64.elf", "sdk/manifest.json",
                         "sdk/compat/matrix.json", "sdk/lib/.aarch64/libqaplet.a"):
                with self.subTest(missing=name):
                    original = artifacts / name
                    saved = original.rename(Path(directory) / "saved")
                    try:
                        self.rejected(Path(name).name, artifact_dir=artifacts)
                    finally:
                        saved.rename(original)
            extra = artifacts / "extra.txt"
            extra.write_bytes(b"unlisted")
            self.rejected("extra.txt", artifact_dir=artifacts)
            extra.rename(Path(directory) / "extra.txt")
            path = artifacts / "qaplet.com"
            with path.open("r+b") as stream:
                byte = stream.read(1)
                stream.seek(0)
                stream.write(bytes([byte[0] ^ 1]))
            self.rejected("qaplet.com", artifact_dir=artifacts)


if __name__ == "__main__":
    unittest.main()
