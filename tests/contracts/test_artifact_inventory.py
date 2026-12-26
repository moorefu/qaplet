import json
import zipfile
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from verification_artifact_inventory import artifact_class, build_report
from verification_results_layout import normalize
from verification_producer import build


class ArtifactInventory(unittest.TestCase):
    def test_artifact_classes_keep_product_host_and_diagnostics_separate(self):
        self.assertEqual(artifact_class("core/artifacts/hello.com"), "portable_canonical")
        for name in ("qaplet-host.aarch64.elf", "qaplet-host.com", "qaplet-sdk.zip"):
            self.assertEqual(artifact_class("sdk/artifacts/" + name), "portable_canonical")
        self.assertEqual(artifact_class("loaders/ape-x86_64.elf"), "host_derived")
        self.assertEqual(artifact_class("core/artifacts/hello.build-commands.log"), "diagnostic_only")

    def test_darwin_transport_keeps_other_hosts_and_signed_inputs_in_place(self):
        from verification_public_c import ORACLE_LOCK, transport_paths
        from verification_plan import build_semantic_plan

        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
        root = Path("supply")
        paths = transport_paths(plan, root)
        lock = json.loads(ORACLE_LOCK.read_bytes())
        from verification_plan import matrix
        expected = {"supply/loader-evidence", "supply/loaders-acquisition.json"}
        expected.update("supply/loaders/ape-" + arch + ".macho" for arch in ("aarch64", "x86_64"))
        for row in matrix(plan)["include"]:
            target = row["target"]
            self.assertIn("tools-" + target, row["required_artifacts"])
            self.assertEqual("m3-ubuntu-c-supply" in row["required_artifacts"], target in ("linux-x64", "win-x64"))
            archive = "supply/oracle/cache/" + lock["targets"][target]["archive"]
            expected.add(archive)
            self.assertIn(archive, paths[target])
            self.assertEqual(len(paths[target]), 3 if target.startswith("darwin-") else 1)
        self.assertEqual(set(paths["exclude_tools"]), {"!" + path for path in expected})
        self.assertEqual(paths["shared"][2:], paths["exclude_tools"])
        self.assertFalse(paths["canonical"])
        ordinary = dict(plan, artifacts=["portable_supply"])
        regular = transport_paths(ordinary, root)
        self.assertFalse(any("oracle/" in p for p in regular["exclude_tools"]))
        linux = transport_paths(dict(ordinary, targets=["linux-x64", "linux-arm64", "win-x64"]), root)
        self.assertEqual(linux["exclude_tools"], [])
        self.assertFalse(any("/loaders/" in path for path in linux["shared"]))

    def test_inventory_reports_unknown_zero_and_blocks_portable_byte_difference(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            left, right = root / "left", root / "right"
            left.mkdir(); right.mkdir()
            (left / "core/artifacts").mkdir(parents=True)
            (right / "core/artifacts").mkdir(parents=True)
            (left / "core/artifacts/hello.com").write_bytes(b"left")
            (right / "core/artifacts/hello.com").write_bytes(b"right")
            entries = [{"name": "core/artifacts/hello.com", "sha256": "x", "size_bytes": 4}]
            for target, data in ((left, b"left"), (right, b"right")):
                digest = __import__("hashlib").sha256(data).hexdigest()
                (target / "manifest.json").write_text(json.dumps({"producer": [{"name": entries[0]["name"], "sha256": digest, "size_bytes": len(data)}]}), encoding="utf-8")
            report = build_report(left / "manifest.json", right / "manifest.json", left, right)
            self.assertEqual(report["unknown_files"], [])
            self.assertEqual(report["differing_common_files"], 1)
            self.assertEqual(report["status"], "fail")
            self.assertEqual(report["blocking_files"], ["core/artifacts/hello.com"])

            self.assertEqual(build_report(left / "manifest.json", left / "manifest.json", left, left)["status"], "pass")
            (left / entries[0]["name"]).write_bytes(b"fake")
            with self.assertRaisesRegex(ValueError, "differs from original"):
                build_report(left / "manifest.json", left / "manifest.json", left, left)

    def test_sdk_zip_metadata_alone_changes_the_portable_digest(self):
        with tempfile.TemporaryDirectory() as temp:
            manifests = []
            for comment in (b"one", b"two"):
                root = Path(temp) / comment.decode()
                root.mkdir()
                with zipfile.ZipFile(root / "qaplet-sdk.zip", "w") as archive:
                    archive.writestr(zipfile.ZipInfo("sdk/include/qaplet.h"), b"header")
                    archive.comment = comment
                manifests.append(build({"schema_version": 2}, root, scan=True)["digest_layers"])
            self.assertNotEqual(*(m["portable_artifact_digest"] for m in manifests))
            left, right = Path(temp) / "one", Path(temp) / "two"
            result = build_report(left / "manifest.json", right / "manifest.json", left, right)
            self.assertEqual(result["blocking_files"], ["qaplet-sdk.zip"])

    def test_malformed_and_one_sided_inventories_fail(self):
        entry = dict(name="sdk.bin", sha256="0" * 64, size_bytes=7)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            left, right = root / "left", root / "right"
            left.write_text(json.dumps(dict(producer=[entry])), encoding="utf-8")
            for rows in ([], [{}], [entry, entry], [dict(entry, name="other")], [dict(entry, name="../file")]):
                right.write_text(json.dumps(dict(producer=rows)), encoding="utf-8")
                with self.subTest(rows=rows), self.assertRaises((ValueError, KeyError)):
                    build_report(left, right, root, root)

    def test_double_sdk_build_scope(self):
        from verification_plan import needs_sdk_comparison
        for path, expected in (("scripts/sdk.py", True), ("scripts/sdk_link.py", True),
                               ("scripts/m2_process_pe.py", True),
                               ("toolchains/qaplet.lock.json", True), ("scripts/native_toolchain.py", True),
                               ("src/node_events.js", False), ("src/runtime.c", False), ("docs/development.md", False)):
            with self.subTest(path=path):
                change = {"changed_paths": [path]}
                self.assertEqual(needs_sdk_comparison(change, "smoke"), expected)
                self.assertTrue(needs_sdk_comparison(change, "release"))

    def test_recipe_change_requires_two_distinct_build_reports_at_the_gate(self):
        import hashlib
        from verification_plan import build_semantic_plan
        from verification_lineage import ProducerManifest
        plan = build_semantic_plan(dict(event="pull_request", changed_paths=["scripts/sdk.py"]))
        self.assertIn("sdk_comparison", plan["artifacts"])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "sdk/artifacts").mkdir(parents=True)
            (root / "sdk/artifacts/qaplet-sdk.zip").write_bytes(b"zip")
            (root / "sdk/build.json").write_bytes(b"first")
            commit = plan["source"]["commit"]
            plan["source"].update(run_id="21", attempt="1")
            proof = dict(sha256=hashlib.sha256(b"zip").hexdigest())
            build(plan, root, scan=True)
            supply = ProducerManifest(root / "manifest.json", commit, plan["plan_id"])
            supply.verify_selection(plan)
            with self.assertRaises(FileNotFoundError):
                supply.verify_plan(plan)

            from unittest.mock import patch
            pair = root / "sdk-repeat"
            for name in ("first", "second"):
                folder = pair / name
                (folder / "artifacts").mkdir(parents=True)
                names = ("qaplet-sdk.zip", "qaplet.com", "ape-aarch64.elf")
                for product in names:
                    (folder / "artifacts" / product).write_bytes(b"zip")
                item = dict(scope="build", status="pass", report_id=name, build_directory=name,
                            sdk_recipe=dict(working_tree_dirty=False, git_commit=commit),
                            input_lock=dict(sha256=plan["source"]["inputs"]),
                            ci=dict(commit=commit, run_id="21", run_attempt="1"),
                            package=dict(members=["file"], sha256=proof["sha256"]),
                            distribution=[dict(file=product, sha256=proof["sha256"], size_bytes=3) for product in names])
                (folder / "build.json").write_text(json.dumps(item), encoding="utf-8")
            from verification_artifact_inventory import compare_sdk
            with patch("sdk.check_package"):
                first, second = pair / "first", pair / "second"
                proof = compare_sdk(first / "build.json", second / "build.json", first / "artifacts",
                                    second / "artifacts", origin=item["ci"])
                import shutil
                hosted = root / "hosted"
                shutil.copytree(first, hosted / "sdk")
                (pair / "sdk-comparison.json").write_bytes((json.dumps(proof, indent=2, sort_keys=True) + "\n").encode())
                build(plan, hosted, scan=True)
                supply = ProducerManifest(hosted / "manifest.json", commit, plan["plan_id"])
                with self.assertRaises(FileNotFoundError):
                    supply.verify_plan(plan)
                with patch("verification_lineage.verify_worker") as verify:
                    supply.verify_plan(plan)
                    verify.assert_called_once_with(plan, pair / "isolation", second / "build.json", "sdk-repeat")
                (pair / "sdk-comparison.json").write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Inconsistent SDK comparison"):
                    supply.verify_plan(plan)
                (pair / "sdk-comparison.json").write_text(json.dumps(proof), encoding="utf-8")
                for key in ("sdk/build.json", "sdk/artifacts/qaplet-sdk.zip"):
                    original = supply.files.pop(key)
                    with self.assertRaises(ValueError):
                        supply.verify_plan(plan)
                    supply.files[key] = original
                item["input_lock"]["sha256"] = "0" * 64
                (second / "build.json").write_text(json.dumps(item), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "input lock"):
                    supply.verify_plan(plan)

    def test_layout_copies_only_known_target_directories(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            from verification_plan import build_semantic_plan
            commit = "a" * 40
            plan = build_semantic_plan(dict(event="push", changed_paths=["src/events.c"], commit=commit,
                                            run_context={"GITHUB_RUN_ATTEMPT": "2"}))
            (root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            incoming = root / "incoming" / f"verification-results-linux-x64-{commit}-2"
            (incoming / "linux-x64").mkdir(parents=True)
            (incoming / "linux-x64/receipt.json").write_text("{}", encoding="utf-8")
            (root / "unrelated").mkdir()
            for other in (incoming / "win-x64", root / "incoming" / f"verification-results-linux-x64-{commit}-1"):
                other.mkdir()
                with self.subTest(unexpected=other.name), self.assertRaises(ValueError):
                    normalize(root, root / "results")
                other.rmdir()
            report = normalize(root, root / "results")
            self.assertEqual(report["targets"], ["linux-x64"])
            self.assertTrue((root / "results/linux-x64/receipt.json").is_file())
            self.assertFalse((root / "results/unrelated").exists())


if __name__ == "__main__":
    unittest.main()
