"""Contracts for the semantic verification model and its fail-closed gate."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from verification_catalog import load_contracts, validate_catalog  # noqa: E402
from verification_evidence import evaluate, read_legacy_receipt  # noqa: E402
from verification_model import EvidenceReceipt  # noqa: E402
from verification_plan import build_semantic_plan, matrix  # noqa: E402
from verification_producer import build  # noqa: E402
from verification_runner import _compat_context, run as run_contracts  # noqa: E402
from m3_groups import native_matrix, target_lanes  # noqa: E402


class VerificationSemanticsContract(unittest.TestCase):
    def legacy(self, tier, paths, event="push", ref="refs/heads/topic"):
        return {"tier": tier, "event": event, "ref": ref, "changed_paths": paths,
                "commit": "0123456789abcdef0123456789abcdef01234567"}

    def test_catalog_is_closed_and_stage_free(self):
        validate_catalog()
        for contract in load_contracts().values():
            self.assertFalse(contract.id.upper().startswith("M"))
            self.assertTrue(contract.executor)

    def test_push_plan_uses_one_linux_target_and_semantic_fields(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        self.assertEqual(plan["schema_version"], 2)
        self.assertEqual(plan["delivery_intent"], "developer_feedback")
        self.assertEqual(plan["verification_level"], "smoke")
        self.assertEqual(plan["targets"], ["linux-x64"])
        self.assertEqual(plan["workloads"], ["feedback_short"])
        selected_ids = json.dumps([item["id"] for item in plan["contracts"]]).lower()
        self.assertNotIn("legacy", selected_ids)
        self.assertNotIn("c9", selected_ids)
        self.assertNotIn("run_full", plan)
        self.assertNotIn("run_cross", plan)
        self.assertNotIn("m3_mode", plan)

    def test_high_legacy_risk_push_stays_in_core_scope(self):
        plan = build_semantic_plan(self.legacy("full", [".github/workflows/ci.yml"]))
        self.assertEqual(plan["gate_scope"], "core")
        self.assertEqual(plan["targets"], ["linux-x64"])
        self.assertEqual(plan["verification_level"], "smoke")
        self.assertNotIn("qualification_gate", plan["pending_requirements"])

    def test_qualification_failures_remain_visible_without_optional_blocking(self):
        plan = build_semantic_plan(self.legacy("full", ["include/qaplet.h"], event="schedule", ref="refs/heads/main"))
        with tempfile.TemporaryDirectory() as temp:
            results = Path(temp)
            for selection in plan["contracts"]:
                contract = load_contracts()[selection["id"]]
                for target in plan["targets"]:
                    if contract.applicability(target) is None:
                        continue
                    receipt = EvidenceReceipt(selection["id"], plan["delivery_intent"], target,
                                              plan["source"]["commit"], "manifest", contract.executor, {},
                                              {"target": target}, "blocked", "not migrated",
                                              command=("executor",), input_digest="a" * 64,
                                              artifact_lineage={"consumed_inputs": [{}]}, workload_id="qualification_standard").to_dict()
                    (results / (selection["id"].replace(".", "_") + "-" + target + ".json")).write_text(
                        json.dumps(receipt), encoding="utf-8")
            result = evaluate(plan, results)
        self.assertEqual(result["status"], "fail")
        self.assertTrue(result["optional_failures"])
        self.assertTrue(result["release_failures"] or result["not_implemented"] or result["qualification_failures"])

    def test_documentation_only_plan_does_not_claim_product_execution(self):
        plan = build_semantic_plan(self.legacy("fast", ["docs/development.md"]))
        with tempfile.TemporaryDirectory() as temp:
            result = evaluate(plan, Path(temp))
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["conclusion"], "no_product_execution_selected")

    def test_qualification_plan_expands_only_by_catalog(self):
        plan = build_semantic_plan(self.legacy("full", ["include/qaplet.h"], event="schedule", ref="refs/heads/main"))
        self.assertEqual(plan["delivery_intent"], "qualification")
        self.assertEqual(len(plan["targets"]), 5)
        self.assertEqual(plan["workloads"], ["qualification_standard"])
        self.assertIn("sdk.public_abi", {item["id"] for item in plan["contracts"]})
        rows = matrix(plan)["include"]
        self.assertEqual({row["target"] for row in rows}, set(plan["targets"]))
        self.assertTrue(all(row["contracts"] for row in rows))

    def test_gate_rejects_missing_required_receipt(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        with tempfile.TemporaryDirectory() as temp:
            result = evaluate(plan, Path(temp))
        self.assertEqual(result["status"], "fail")
        self.assertTrue(result["failures"])
        self.assertTrue(all(item["status"] == "not_run" for item in result["failures"]))

    def test_gate_rejects_receipt_from_another_commit(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        with tempfile.TemporaryDirectory() as temp:
            results = Path(temp)
            selection = plan["contracts"][0]
            receipt = EvidenceReceipt(selection["id"], plan["delivery_intent"], "linux-x64", "f" * 40,
                                      "manifest", load_contracts()[selection["id"]].executor, {}, {}, "pass", "ok").to_dict()
            (results / "wrong.json").write_text(json.dumps(receipt), encoding="utf-8")
            result = evaluate(plan, results)
        self.assertEqual(result["status"], "fail")
        self.assertTrue(any("source commit" in item["reason"] for item in result["failures"]))

    def test_historical_receipts_are_read_only_and_mapped_by_alias(self):
        converted = read_legacy_receipt({"schema_version": 1, "report_kind": "qaplet-m3-ci-lane.v1",
                                         "scope": "path-url-c", "target": "linux-x64", "status": "pass"})
        self.assertTrue(converted["legacy"])
        self.assertEqual(converted["contract_id"], "filesystem.path_resolution")
        self.assertTrue(converted["read_only"])

    def test_gate_never_treats_not_selected_as_pass(self):
        for tier in ("fast", "full"):
            plan = build_semantic_plan(self.legacy(tier, ["src/runtime.c"], event="schedule" if tier == "full" else "push"))
            with tempfile.TemporaryDirectory() as temp:
                results = Path(temp)
                for selection in plan["contracts"]:
                    contract = load_contracts()[selection["id"]]
                    for target in plan["targets"]:
                        if contract.applicability(target) is None:
                            continue
                        receipt = EvidenceReceipt(selection["id"], plan["delivery_intent"], target,
                                                  plan["source"]["commit"], "manifest", contract.executor, {}, {},
                                                  "not_selected", "preview").to_dict()
                        path = results / (selection["id"].replace(".", "_") + "-" + target + ".json")
                        path.write_text(json.dumps(receipt), encoding="utf-8")
                result = evaluate(plan, results)
            self.assertEqual(result["status"], "fail")

    def test_producer_manifest_uses_stage_free_artifact_kind(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "portable_supply"
            manifest = build(plan, output)
            self.assertEqual(manifest["artifact_kind"], "portable_supply")
            self.assertNotIn("m0", json.dumps(manifest).lower())
            self.assertNotIn("m3", json.dumps(manifest).lower())
            self.assertTrue((output / "manifest.json").is_file())

    def test_producer_manifest_records_logical_input_digests(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        with tempfile.TemporaryDirectory() as temp:
            manifest = build(plan, Path(temp) / "portable_supply")
        summary = manifest["input_summary"]
        for field in (
            "source_tree_digest", "submodule_state_digest", "toolchain_lock_digest",
            "toolchain_archive_digest", "toolchain_expanded_tree_digest", "quickjs_tree_digest",
            "patchset_digest", "ape_helper_digest", "loader_input_digest", "build_script_digest",
            "recipe_digest", "compiler_identity_digest", "linker_identity_digest",
            "normalized_environment_digest",
        ):
            self.assertIn(field, summary)
            self.assertRegex(summary[field], r"^[0-9a-f]{64}$|^$")
        self.assertIsInstance(summary["normalized_environment"], dict)
        layers = manifest["digest_layers"]
        for field in ("canonical_input_digest", "portable_artifact_digest",
                      "host_derived_semantic_digest", "diagnostic_lineage_digest"):
            self.assertRegex(layers[field], r"^[0-9a-f]{64}$")

    def test_runner_executes_migrated_adapter_and_records_lineage(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        plan["contracts"] = [{"id": "planner.plan_generation", "required": True,
                              "selection_reason": "runner test"}]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan_path = root / "plan.json"
            manifest = root / "manifest.json"
            plan_path.write_text(json.dumps(plan), encoding="utf-8")
            manifest.write_text(json.dumps({"artifact_kind": "portable_supply", "manifest_sha256": "a" * 64}), encoding="utf-8")
            receipts = run_contracts(plan, "linux-x64", ["planner.plan_generation"], root / "results",
                                     producer_manifest=str(manifest), execute=True, plan_path=plan_path)
            gate = evaluate(plan, root / "results")
        receipt = receipts[0]
        self.assertEqual(receipt["status"], "pass")
        self.assertTrue(receipt["command"])
        self.assertEqual(len(receipt["input_digest"]), 64)
        self.assertEqual(receipt["artifact_lineage"]["manifest_sha256"], "a" * 64)
        self.assertEqual(gate["status"], "pass")

    def test_runner_blocks_a_real_lane_when_supply_is_missing(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        plan["contracts"] = [{"id": "runtime.startup", "required": True,
                              "selection_reason": "runner test"}]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"artifact_kind": "portable_supply"}), encoding="utf-8")
            receipt = run_contracts(plan, "linux-x64", ["runtime.startup"], root / "results",
                                    producer_manifest=str(manifest), execute=True)[0]
        self.assertEqual(receipt["status"], "blocked")
        self.assertIn("required producer input is missing", receipt["conclusion"])

    def test_p2_public_c_contracts_use_one_semantic_adapter(self):
        plan = build_semantic_plan(self.legacy("fast", ["scripts/verification_runner.py"]))
        ids = {item["id"] for item in plan["contracts"]}
        self.assertTrue({"sdk.public_c_module_format", "sdk.public_c_json", "runtime.public_c_exit_finish"} <= ids)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"artifact_kind": "portable_supply", "manifest_sha256": "a" * 64}), encoding="utf-8")
            command, report, required, metadata = _compat_context(
                "sdk.public_c_module_format", load_contracts()["sdk.public_c_module_format"].compatibility,
                "linux-x64", str(manifest), root / "results", {"runner_label": "ubuntu-24.04", "source_commit": "0" * 40})
        self.assertIn("verification_public_c.py", " ".join(command))
        self.assertNotIn("--lane", command)
        self.assertEqual(command[command.index("--contract") + 1], "sdk.public_c_module_format")
        self.assertIn(root / "format-c/build.json", required)
        self.assertIn(root / "sdk/artifacts/qaplet-sdk.zip", required)
        self.assertTrue(any(path.suffix == ".com" for path in required))

    def test_hosted_and_consumer_contracts_are_disjoint(self):
        from verification_plan import partition
        for event in ("push", "pull_request", "schedule"):
            plan = build_semantic_plan(dict(self.legacy("full", ["src/main.c"]), event=event))
            rows, hosted = partition(plan)
            canonical = next(row for row in rows if row["target"] == "linux-x64")
            reserved = {item["id"] for item in hosted["contracts"]}
            self.assertEqual(len(reserved), 7)
            self.assertFalse(reserved.intersection(canonical["contracts"]))
            self.assertEqual(len(rows), 5 if event == "schedule" else 1)
            self.assertEqual(set(canonical["contracts"]) | reserved, set(matrix(plan)["include"][0]["contracts"]))

    def test_semantic_workflow_does_not_select_by_legacy_flags(self):
        workflow = json.loads((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
        text = json.dumps(workflow)
        for name in ("m3_mode", "run_full", "run_cross", "validation_profile"):
            self.assertNotIn(name, text)
        self.assertIn("verification_plan.py plan", text)
        self.assertIn("verification_evidence.py gate", text)
        release = json.loads((ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8"))
        release_text = json.dumps(release)
        self.assertIn("verification_release.py assemble", release_text)
        self.assertNotIn("build-ape", release_text)

    def test_native_groups_follow_target_applicability(self):
        feedback = native_matrix("developer_feedback")
        self.assertEqual([row["target"] for row in feedback], ["linux-x64"])
        qualification = native_matrix("qualification")
        self.assertEqual(len(qualification), 5)
        self.assertNotIn("legacy", target_lanes("darwin-arm64", "integration"))


if __name__ == "__main__":
    unittest.main()
