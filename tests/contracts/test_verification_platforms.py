# SPDX-License-Identifier: MIT
"""Native scopes must agree at planning, supply, transport and readback."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from git_fixture import modified_file_change
from verification_catalog import native_qualification, validate_platforms
from verification_evidence import evaluate
from verification_plan import build_semantic_plan, matrix
from verification_public_c import archive_keys, host_tools

PRODUCT = ["linux-x64", "win-x64", "linux-arm64"]
ALL = ["linux-x64", "win-x64", "darwin-x64", "darwin-arm64", "linux-arm64"]


def request(scope="auto", intent="qualification", **options):
    return build_semantic_plan(dict(event="workflow_dispatch", delivery_intent=intent,
                                    platform_scope=scope, **options))


class PlatformContracts(unittest.TestCase):
    def test_ordinary_and_high_risk_pr_preserve_native_and_variant_coverage(self):
        full = request()
        self.assertEqual(full["targets"], ALL)
        rows = {r["target"]: r for r in matrix(full)["include"]}
        for path in ("src/node_buffer.js", "src/modules.c", "scripts/verification_plan.py",
                     ".github/workflows/ci.yml", "third_party/quickjs/patches.json"):
            with self.subTest(path=path):
                pr = build_semantic_plan(dict(event="pull_request", changed_paths=[path]))
                self.assertEqual(validate_platforms(pr), "product")
                self.assertEqual(pr["targets"], PRODUCT)
                self.assertEqual(matrix(pr)["include"], [rows[t] for t in PRODUCT])
                self.assertEqual(matrix(pr)["variants"], matrix(full)["variants"])
                self.assertEqual(pr["artifacts"], full["artifacts"])
                self.assertIn("zig", archive_keys(pr))
                self.assertEqual(set(host_tools(pr)), set(PRODUCT))
                self.assertEqual(set(full["targets"]) - set(pr["targets"]), {"darwin-arm64", "darwin-x64"})
                self.assertEqual({r["consumer_id"] for r in matrix(pr)["variants"]},
                                 {"linux-arm64-64k", "windows-x64-offline"})

    def test_manual_darwin_is_real_native_delta_only(self):
        full = request()
        native = {r["target"]: r for r in matrix(full)["include"]}
        for key in ("darwin-x64", "darwin-arm64", "darwin"):
            plan = request(key)
            self.assertEqual(validate_platforms(plan), key)
            self.assertTrue(native_qualification(plan))
            self.assertIn("qualification_gate", plan["pending_requirements"])
            self.assertNotIn("evidence_bundle", plan["artifacts"])
            self.assertEqual(matrix(plan)["variants"], [])
            self.assertEqual(plan["targets"], [t for t in ALL if t.startswith(key)])
            for row in matrix(plan)["include"]:
                target = row["target"]
                self.assertEqual(row["runner"], native[target]["runner"])
                self.assertEqual(row["contracts"], native[target]["contracts"])
                self.assertIn("tools-" + target, row["required_artifacts"])
                self.assertEqual(host_tools(plan)[target], host_tools(full)[target])
                self.assertEqual(row["execution_mode"], "native")

    def test_push_docs_schedule_and_release(self):
        for event in ("push", "schedule", "pull_request"):
            path = "docs/guides/guide.md"
            change = dict(event=event, changed_paths=[path]) if event == "schedule" else modified_file_change(path, event)
            p = build_semantic_plan(change)
            self.assertFalse(set(p["targets"]) - set(PRODUCT))
            if event != "schedule":
                self.assertEqual(matrix(p)["include"], [])
        push = build_semantic_plan(dict(event="push", changed_paths=["src/modules.c"]))
        self.assertEqual(push["targets"], ["linux-x64"])
        self.assertNotIn("evidence_bundle", push["artifacts"])
        for plan in (request("all"), request(intent="release_candidate"),
                     build_semantic_plan(dict(event="push", ref="refs/tags/v0.3.0"))):
            self.assertEqual(validate_platforms(plan), "all")
            self.assertEqual(plan["targets"], ALL)
            self.assertEqual(len(matrix(plan)["variants"]), 2)
        self.assertIn("packaging.release_manifest", [c["id"] for c in plan["contracts"]])
        self.assertFalse(plan["release_ready"])

    def test_no_downgrade_or_missing_platform(self):
        for intent in ("integration", "release_candidate", "development_full", "extended_endurance"):
            with self.assertRaises(ValueError):
                request("product", intent=intent)
        with self.assertRaises(ValueError):
            request("other")
        with self.assertRaises(ValueError):
            request("darwin", environment_checks="windows-only")
        original = request("product")
        for field, missing in (("targets", "linux-arm64"), ("artifacts", "windows_trial"),
                               ("artifacts", "page_variant"), ("artifacts", "sdk_comparison"),
                               ("artifacts", "offline_rebuild"), ("artifacts", "evidence_bundle")):
            mutated = copy.deepcopy(original)
            mutated[field].remove(missing)
            with self.assertRaises(ValueError):
                matrix(mutated)
        for bad in (dict(targets=ALL), dict(targets=PRODUCT + ["win-x64"]), dict(targets=["linux-x64"]),
                    dict(delivery_intent="release_candidate"), dict(gate_scope="release"),
                    dict(source={"event": "push", "ref": "refs/tags/v9"})):
            with self.assertRaises(ValueError):
                validate_platforms(dict(original, **bad))
        legacy = request()
        del legacy["platform_scope"]
        self.assertEqual(validate_platforms(legacy), "all")
        with self.assertRaises(ValueError):
            validate_platforms(dict(legacy, targets=PRODUCT))

    def test_unselected_is_never_a_pass_and_selected_never_optional(self):
        with tempfile.TemporaryDirectory() as directory:
            for scope in ("product", "darwin", "darwin-arm64", "darwin-x64", "all"):
                plan = request(scope)
                result = evaluate(plan, Path(directory))
                self.assertEqual(result["status"], "fail")
                self.assertEqual(set(result["not_selected"]), set(ALL) - set(plan["targets"]))
                self.assertFalse(result["required_pass"])
                for target in plan["targets"]:
                    self.assertTrue(any(item["target"] == target and item["contract_id"] == "runtime.startup"
                                        and item["status"] == "not_run" for item in result["required_failures"]))

    def test_release_rejects_product_and_extension_even_with_matching_plan_id(self):
        from verification_release import check_qualification
        for scope in ("product", "darwin-arm64"):
            p = request(scope, run_context=dict(GITHUB_REPOSITORY="moorefu/qaplet",
                                                GITHUB_RUN_ID="300", GITHUB_RUN_ATTEMPT="1"))
            source = p["source"]
            with self.assertRaisesRegex(ValueError, "all five native platforms"):
                check_qualification(p, {"plan_id": p["plan_id"], "source": source}, source["commit"], "300", "1")

    def test_extension_reports_missing_hosts_and_does_not_confer_product_qualification(self):
        import io
        from verification_failure_inventory import write_summary

        gate = dict(platform_scope="darwin-x64", pending_requirements=["qualification_gate"],
                    not_selected=PRODUCT + ["darwin-arm64"], active_scopes=["qualification"],
                    decisions=[dict(gate_scope="qualification")], failures=[], required_failures=[],
                    optional_failures=[])
        summary = io.StringIO()
        write_summary(gate, summary)
        self.assertNotIn("qualification — pass", summary.getvalue())
        self.assertIn("qualification pending", summary.getvalue())
        for target in ALL:
            self.assertIn(target, summary.getvalue())

    def test_darwin_native_input_cannot_mix_attempts_or_architectures(self):
        from verification_evidence import _darwin_probe

        src = dict(run_id="42", attempt="2", commit="b" * 40)
        raw = dict(host=dict(os="Darwin", execution_arch="aarch64", cpu="aarch64", page_size=16384,
                             execution_mode="native", kernel="k",
                             translation={"sysctl.proc_translated": {"stdout": "0"}}),
                   ci=dict(run_id="42", run_attempt="2", commit=src["commit"], runner_os="macOS",
                           runner_arch="ARM64"), loader=dict(arch="aarch64", os="Darwin", sha256="l",
                           sha256_after="l", signature_verification=dict(exit_code=0)),
                   loader_manifest=dict(sha256="m"))
        inputs = {"loaders/ape-aarch64.macho": "l", "loaders/helpers.json": "m"}
        for startup in (True, False):
            raw["report_kind"] = "ape-startup" if startup else "native-io"
            for field, override in (("ci", dict(run_attempt="1")), ("ci", dict(commit="a" * 40)),
                                    ("host", dict(execution_arch="x86_64")), ("loader", dict(sha256="other"))):
                changed = copy.deepcopy(raw)
                changed[field].update(override)
                with self.assertRaisesRegex(ValueError, "Darwin probe origin"):
                    _darwin_probe(src, "darwin-arm64", changed, inputs, {}, ROOT, startup)

    def test_supplement_rejects_non_native_darwin_observations(self):
        from verification_evidence import _darwin_probe

        src = dict(run_id="1", attempt="1", commit="b" * 40)
        host = dict(os="Darwin", execution_arch="x86_64", cpu="x86_64", page_size=4096,
                    execution_mode="native", kernel="k", translation={"sysctl.proc_translated": {"stdout": "0"},
                                                                     "hw.optional.arm64": {"stdout": "1"}})
        raw = dict(host=host, report_kind="native-io", loader=dict(arch="x86_64", os="Darwin", sha256="l"),
                   ci=dict(run_id="1", run_attempt="1", commit=src["commit"], runner_os="macOS", runner_arch="X64"),
                   loader_manifest=dict(sha256="m"))
        inputs = {"loaders/ape-x86_64.macho": "l", "loaders/helpers.json": "m"}
        with self.assertRaisesRegex(ValueError, "Darwin probe origin"):
            _darwin_probe(src, "darwin-x64", raw, inputs, {}, ROOT, False)

    def test_dispatch_choices_and_readback_are_wired(self):
        wf = json.loads((ROOT / ".github/workflows/ci.yml").read_bytes())
        choices = wf["on"]["workflow_dispatch"]["inputs"]["platform_scope"]
        self.assertEqual(choices["default"], "auto")
        self.assertEqual(set(choices["options"]), {"auto", "product", "all", "darwin", "darwin-arm64", "darwin-x64"})
        steps = wf["jobs"]["build"]["steps"]
        core, = [s for s in steps if "core_gate.py evaluate" in s.get("run", "")]
        self.assertIn("--platform-plan out/verification/plan.json", core["run"])
        self.assertIn("evidence_bundle", core["if"])
        self.assertTrue(any("verification_evidence.py gate --workflow" in s.get("run", "") for s in steps))
