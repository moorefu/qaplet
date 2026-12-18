# SPDX-License-Identifier: MIT
"""Development SDK evidence cannot stand in for the complete SDK catalog."""
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import arm64_guest
from build_ape import BuildError, identity
import ci_tiers
import sdk
import sdk_guest
import sdk_matrix


def request(profile="full", plan_id="a" * 64):
    return SimpleNamespace(validation_profile=profile, plan_id=plan_id)


class DevelopmentSDK(unittest.TestCase):
    def test_guest_commands_keep_public_invocations_and_buffer_cleanup_assertions(self):
        original = {row["case_id"]: row for row in sdk_guest.catalog(65536)}
        selected = sdk_guest.catalog(65536, development=True)
        names = {row["case_id"] for row in selected}
        self.assertEqual(len(names), len(selected))
        self.assertTrue({"qaplet-host.facts", "qaplet-host.abi", "qaplet-host.m2-runtime",
                         "qaplet-host.bytes", "qaplet-host.value-limits", "qaplet.eval-bytes",
                         "qaplet-example.application", "qaplet-m2-example.normal",
                         "qaplet-m2-example.cancel"} <= names)
        self.assertEqual(json.loads(selected[0]["expected_stdout"])["page_size"], 65536)
        self.assertEqual(selected, [original[row["case_id"]] for row in selected])
        self.assertTrue(all("timeout_seconds" not in row for row in selected))
        self.assertEqual(original["qaplet-host.m3-cjs"]["timeout_seconds"], 1800)
        self.assertEqual(original["qaplet-host.m2-process-js-cycles"]["timeout_seconds"], 300)
        self.assertIn("qaplet-host.lifetime", original)
        with self.assertRaisesRegex(ValueError, "64 KiB"):
            sdk_guest.catalog(4096, development=True)

    def test_native_development_preserves_all_platform_cases_except_fixed_loops(self):
        loops = {"qaplet-host." + name for name in ("lifetime", "m3-cjs", "m2-process-js-cycles")}
        for target, system, arch in sdk_matrix.TARGETS:
            with self.subTest(target=target):
                host = dict(os=system, execution_arch=arch, page_size=4096)
                original = sdk_matrix.catalog(host)
                self.assertTrue(loops <= {row[0] for row in original})
                selected = sdk_matrix.catalog(host, development=True)
                self.assertEqual(selected, [row for row in original if row[0] not in loops])
                self.assertIn("qaplet-host.m2-runtime", {row[0] for row in selected})

    def test_profile_is_paired_with_a_plan_and_cannot_be_promoted(self):
        for profile, plan in (("full", None), (None, "a" * 64), ("full", "A" * 64)):
            with self.assertRaises(BuildError):
                sdk.validation_identity(request(profile, plan))
        selected = sdk.validation_identity(request())
        self.assertEqual(selected["validation_scope"], "development")
        for expected in ({}, sdk.validation_identity(request("qualification")),
                         sdk.validation_identity(request(plan_id="b" * 64))):
            with self.assertRaises(BuildError):
                sdk_matrix.validate_native(None, selected, None, None, None, None, validation=expected)

    def test_plan_and_actual_ci_execution_must_agree(self):
        ci = dict(run_id="12", run_attempt="2", workflow="M0", commit="a" * 40,
                  runner_name="runner", runner_os="Linux", runner_arch="X64", image_os="ubuntu", image_version="1")
        producer = dict(ci=ci, sdk_recipe={"git_commit": ci["commit"]})
        validation = sdk.validation_identity(request())
        sdk.check_sdk_execution(producer, {"ci": dict(ci, runner_os="Windows")}, validation)
        for change in ({"run_attempt": "1"}, {"run_id": "123"}, {"commit": "b" * 40}):
            with self.assertRaises(BuildError):
                sdk.check_sdk_execution(producer, {"ci": dict(ci, **change)}, validation)

    def test_cross_matrix_rejects_a_different_plan_or_a_missing_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = request()
            args.profile = "cross"
            args.target_plan = Path(tmp) / "plan.json"
            plan = dict(report_kind="ci-tier-plan", status="pass", run_full=False, run_cross=True,
                        policy_version=3, validation_profile="full", scope="development", plan_id=args.plan_id)
            for targets, plan_id in ((ci_tiers.NATIVE[:-1], args.plan_id), (ci_tiers.NATIVE, "b" * 64)):
                args.target_plan.write_text(json.dumps(dict(plan, plan_id=plan_id, native_matrix={"include": targets})), encoding="utf-8")
                with self.assertRaises(ValueError):
                    sdk_matrix.matrix(args, {}, None)

    def test_export_and_replay_require_the_same_plan_watchdog_and_complete_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            args = request()
            args.page_size, args.distribution = 65536, root / "dist"
            args.expected_commit, args.controlled_probe = "a" * 40, False
            args.operation, args.command_timeout, args.timeout = "run", 30, 600
            args.build_report, args.report = root / "build.json", root / "export.json"
            args.manifest, args.selection = root / "payload.json", root / "selection.json"
            item = dict(input_lock={}, sdk={"components": [], "sha256": "sdk"},
                        sdk_recipe={"git_commit": args.expected_commit, "sha256": "recipe"},
                        package={}, distribution=[])
            for name in ("ape-aarch64.elf", "qaplet-host.com", "qaplet.com", "qaplet-example.com",
                         "qaplet-m2-example.com", "sdk/m2-example-input.bin"):
                path = args.distribution / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(name.encode())
                item["distribution"].append({"file": name, **identity(path)})
            args.build_report.write_text(json.dumps(item), encoding="utf-8")
            with patch.object(sdk_guest, "producer", return_value=item):
                sdk_guest.export(args, {})
            data = arm64_guest.manifest(args)
            init = arm64_guest.init_script(data, "token", 30, sdk_64k=True)
            sdk_guest.verify_64k_init(init, data, "token")
            self.assertIn(b"INIT_SHA256", init)
            self.assertIn(b"timeout -s KILL 30", init)
            with self.assertRaises(ValueError):
                sdk_guest.verify_64k_init(init, dict(data, sdk_development_plan_id="b" * 64), "token")
            for change in ({"timeout": 601}, {"command_timeout": 60}, {"sdk_64k": True}):
                with self.assertRaises(BuildError):
                    arm64_guest.manifest(SimpleNamespace(**{**vars(args), **change}))
            manifest = dict(schema_version=1, profile="sdk-guest", selection=str(args.selection),
                            guest_report=str(root / "missing.json"))
            with self.assertRaisesRegex(BuildError, "Development"):
                sdk_guest.consume(manifest, root, {})
            args.manifest.write_text(json.dumps(dict(data, commands=data["commands"][:-1])), encoding="utf-8")
            selected = json.loads(args.selection.read_text(encoding="utf-8"))
            args.selection.write_text(json.dumps(dict(selected, manifest=identity(args.manifest))), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "catalog mismatch"):
                sdk_guest.consume(manifest, root, {}, args.expected_commit, validation=sdk.validation_identity(args),
                                  verified_producer=(item, args.build_report, args.distribution))
