"""Contracts for the semantic verification model and its fail-closed gate."""

import json
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from verification_catalog import load_contracts, load_policies, load_targets, validate_catalog  # noqa: E402
from verification_evidence import evaluate  # noqa: E402
from verification_model import EvidenceReceipt  # noqa: E402
from verification_plan import build_semantic_plan, matrix  # noqa: E402
from verification_producer import build  # noqa: E402
from verification_runner import _compat_context, run as run_contracts  # noqa: E402



class VerificationSemanticsContract(unittest.TestCase):
    linux_probes = {"runtime.startup", "sdk.public_abi", "packaging.sdk_external", "runtime.resource_failure",
                    "process.child_lifecycle", "host.stdio_borrowing", "host.socket_wake"}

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

    def test_standalone_observations_require_exactly_the_requested_originals(self):
        change = dict(event="workflow_dispatch", delivery_intent="integration")
        for mode, target in (("windows-only", "win-x64"), ("guest-only", "linux-arm64")):
            plan = build_semantic_plan(dict(change, environment_checks=mode))
            rows = matrix(plan)
            from verification_public_c import archive_keys
            self.assertEqual("npm" in archive_keys(plan), mode == "windows-only")
            self.assertEqual(rows["include"], [])
            row, = rows["variants"]
            self.assertEqual(row["target"], target)
            self.assertEqual([item["id"] for item in plan["contracts"]], row["contracts"])
            self.assertEqual(plan["pending_requirements"], ["qualification_gate"])
            with tempfile.TemporaryDirectory() as tmp:
                self.assertEqual(evaluate(plan, Path(tmp))["status"], "fail")
            with self.assertRaises(ValueError):
                build_semantic_plan(dict(change, delivery_intent="qualification", environment_checks=mode))
            with self.assertRaises(ValueError):
                matrix(dict(plan, targets=["darwin-x64"]))
        with self.assertRaises(ValueError):
            build_semantic_plan(dict(change, environment_checks="guest-only", page_size=4096))

    def test_supply_recipe_changes_require_sdk_comparison(self):
        for name in ("scripts/offline_integrity.py", "scripts/build_supply.sh"):
            with self.subTest(path=name):
                plan = build_semantic_plan(self.legacy("fast", [name]))
                self.assertTrue({"reproducibility", "sdk_comparison"} <= set(plan["artifacts"]))

    def test_development_full_does_not_grant_qualification(self):
        manual = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="development_full"))
        scheduled = build_semantic_plan(dict(event="schedule"))
        for key in ("targets", "contracts", "workloads", "artifacts", "pending_requirements"):
            self.assertEqual(manual[key], scheduled[key])
        self.assertNotIn("evidence_bundle", manual["artifacts"])
        full = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
        self.assertTrue({"reproducibility", "sdk_comparison", "offline_rebuild"} <= set(full["artifacts"]))

    def test_integration_environments_are_independent_of_full_qualification(self):
        from verification_public_c import archive_keys
        change = dict(self.legacy("cross", [], "workflow_dispatch"), delivery_intent="integration")
        for request, pages, windows in (("auto", False, False), ("page-size", True, False),
                                         ("windows-offline", False, True), ("both", True, True)):
            plan = build_semantic_plan(dict(change, environment_checks=request))
            self.assertEqual("page_variant" in plan["artifacts"], pages)
            self.assertEqual("windows_trial" in plan["artifacts"], windows)
            self.assertNotIn("guest_payload", plan["artifacts"])
            self.assertNotIn("libarchive", archive_keys(plan))
            rows = matrix(plan)
            arm, = [item for item in rows["include"] if item["target"] == "linux-arm64"]
            self.assertEqual(arm["contracts"].count("runtime.startup"), 1)
            expected = []
            if pages:
                expected.append(("linux-arm64", "emulated-system", 65536))
            else:
                self.assertNotIn("page_size", plan)
            if windows:
                expected.append(("win-x64", "network-isolated", None))
            self.assertCountEqual([(r["target"], r["execution_mode"], r.get("page_size"))
                                   for r in rows["variants"]], expected)
            missing = evaluate(plan, ROOT / "out/no-such-results", jobs={})
            self.assertEqual(any(d["contract_id"] == "pagesize.compatibility" for d in missing["failures"]), pages)
            self.assertEqual(any(d["contract_id"] == "qualification.windows_trial" for d in missing["failures"]), windows)
        for path, expected in (("src/node_events.js", set()), ("src/http_parser.c", set()),
                               ("scripts/pages64k.py", {"page_variant"}), ("scripts/m44/windows.ps1", {"windows_trial"}),
                               ("toolchains/cosmocc.lock.json", {"page_variant", "windows_trial"})):
            plan = build_semantic_plan(dict(self.legacy("cross", [path]), delivery_intent="integration"))
            self.assertEqual(set(plan["artifacts"]) & {"windows_trial", "page_variant"}, expected)

    def test_page_choice_changes_only_the_variant_and_binds_the_plan(self):
        request = dict(event="workflow_dispatch", delivery_intent="qualification")
        default = build_semantic_plan(request)
        alternate = build_semantic_plan(dict(request, page_size="4096"))
        self.assertEqual(default, build_semantic_plan(dict(request, page_size="65536")))
        self.assertNotEqual(default["plan_id"], alternate["plan_id"])
        self.assertEqual(matrix(default)["include"], matrix(alternate)["include"])
        for plan, size in ((default, 65536), (alternate, 4096)):
            rows = matrix(plan)["variants"]
            self.assertEqual(len(rows), 2)
            page, = [r for r in rows if r["execution_mode"] == "emulated-system"]
            self.assertEqual((plan["page_size"], page["page_size"]), (size, size))
        for value in ("16384", "64k"):
            with self.subTest(page_size=value), self.assertRaises(ValueError):
                build_semantic_plan(dict(request, page_size=value))

    def test_matrix_rejects_duplicate_selection_and_missing_native_prerequisites(self):
        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
        targets, selections = plan["targets"], plan["contracts"]
        for key, value in (("targets", targets + targets[:1]), ("contracts", selections + selections[:1]),
                           ("page_size", "65536"), ("page_size", 16384)):
            with self.subTest(field=key), self.assertRaises(ValueError):
                matrix({**plan, key: value})
        for target in ("linux-arm64", "win-x64"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                matrix(dict(plan, targets=[item for item in targets if item != target]))
        for cid in self.linux_probes:
            with self.subTest(contract=cid), self.assertRaises(ValueError):
                matrix(dict(plan, contracts=[item for item in selections if item["id"] != cid]))

    def test_high_legacy_risk_push_stays_in_core_scope(self):
        plan = build_semantic_plan(self.legacy("full", [".github/workflows/ci.yml"]))
        self.assertEqual(plan["gate_scope"], "core")
        self.assertEqual(plan["targets"], ["linux-x64"])
        self.assertEqual(plan["verification_level"], "smoke")
        self.assertIn("qualification_gate", plan["pending_requirements"])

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

    def test_abandoned_matrix_only_isolates_unallocated_optional_targets(self):
        plan = build_semantic_plan(dict(self.legacy("cross", ["src/main.c"]), delivery_intent="integration"))
        cid = "runtime.startup"
        plan.update(contracts=[{"id": cid}], targets=["linux-x64", "darwin-arm64"])
        jobs = {k: {"result": "success"} for k in ("plan", "checks", "producer")}
        jobs.update({k: {"result": "skipped"} for k in ("variant-consumers", "offline-rebuild")})
        jobs["consumers"] = {"result": "abandoned"}
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertEqual(evaluate(plan, root, jobs=jobs)["status"], "fail")
            receipt = EvidenceReceipt(cid, plan["delivery_intent"], "linux-x64", plan["source"]["commit"],
                                      "manifest", load_contracts()[cid].executor, {"case": "pass"},
                                      {"target": "linux-x64"}, "pass", "verified", command=("executor",),
                                      input_digest="a" * 64, workload_id=plan["workloads"][0],
                                      artifact_lineage={"source_commit": plan["source"]["commit"],
                                                        "consumed_inputs": [{}]}).to_dict()
            misplaced = root / "fixture.json"
            misplaced.write_text(json.dumps(receipt), encoding="utf-8")
            self.assertEqual(evaluate(plan, root, jobs=jobs)["status"], "fail")
            (root / "linux-x64").mkdir()
            misplaced.rename(root / "linux-x64/linux-x64-runtime_startup.json")
            scope = evaluate(plan, root, jobs=jobs)
            self.assertEqual(scope["required_pass"], 1)
            self.assertEqual(scope["required_failures"], [])
            self.assertEqual({row["status"] for row in scope["optional_failures"]}, {"abandoned", "not_run"})
            jobs["consumers"]["result"] = "failure"
            self.assertEqual(evaluate(plan, root, jobs=jobs)["status"], "fail")
            jobs["consumers"]["result"] = "abandoned"
            plan["targets"].append("win-x64")
            self.assertEqual(evaluate(plan, root, jobs=jobs)["status"], "fail")

    def documentation_plan(self, path, event):
        from types import SimpleNamespace
        from ci_tiers import decision
        # Model raw Git plumbing here. test_ci_docs_routing exercises real temporary repositories.
        pull = event == "pull_request"
        ref = "refs/pull/1/merge" if pull else "refs/heads/main"
        args = SimpleNamespace(event_name=event, ref=ref, changed_paths=None, semantic=True)
        base, head = "a" * 40, "b" * 40
        payload = dict(before=base, after=head, repository={"default_branch": "main"},
                       pull_request={"base": {"sha": base}, "head": {"sha": head}})
        raw = f":100644 100644 {'1' * 40} {'2' * 40} M\0{path}\0".encode()
        with patch("ci_tiers.git_read", side_effect=[base.encode(), raw] if pull else [raw]):
            change = decision(args, payload, head)
        return build_semantic_plan(change)

    def test_documentation_only_plan_does_not_claim_product_execution(self):
        path = "docs/development.md"
        for event in ("pull_request", "push"):
            unproven = build_semantic_plan(self.legacy("fast", [path], event=event))
            self.assertNotEqual(unproven["change_scope"], ["docs"])
            self.assertTrue(unproven["artifacts"])
        plan = self.documentation_plan(path, "push")
        self.assertEqual(matrix(plan)["include"], [])
        self.assertEqual(matrix(plan)["variants"], [])
        with tempfile.TemporaryDirectory() as temp:
            result = evaluate(plan, Path(temp))
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["conclusion"], "no_product_execution_selected")

    def test_rehearsal_requires_the_complete_single_attempt(self):
        from verification_qualification import supplements
        from verification_release import check_qualification
        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification",
                                   run_context=dict(GITHUB_REPOSITORY="moorefu/qaplet", GITHUB_RUN_ID="42",
                                                    GITHUB_RUN_ATTEMPT="2", tree="b"*40), commit="a"*40))
        pairs = [(cid, row["target"]) for row in matrix(plan)["include"] for cid in row["contracts"]]
        pairs.extend((cid, target) for cid, target, *_ in supplements())
        decisions = [dict(contract_id=cid, target=t, status="pass", required=not cid.startswith("application."))
                     for cid, t in pairs]
        required = [r for r in decisions if r["required"]]
        gate = dict(status="pass", gate_scope="qualification", plan_id=plan["plan_id"], source=plan["source"],
                    required=required, required_pass=len(required), decisions=decisions, failures=[],
                    required_failures=[], release_failures=[], optional_failures=[], qualification_failures=[],
                    unknown=[], not_implemented=[], workflow_orchestration_failure=[], classification_counts={},
                    release_ready=False, conclusion="verification_gate", verification_level="qualification")
        gate.update(schema_version=plan["schema_version"], platform_scope="all", not_selected=[])
        check_qualification(plan, gate, "a"*40, "42", "2")
        for invalid in (dict(schema_version=0), dict(platform_scope="product"),
                        dict(not_selected=["darwin-x64"]), dict(pending_requirements=["qualification_gate"])):
            with self.assertRaisesRegex(ValueError, "gate version or platform"):
                check_qualification(plan, dict(gate, **invalid), "a"*40, "42", "2")
        for field in ("failures", "optional_failures", "qualification_failures", "release_failures"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                check_qualification(plan, {**gate, field: [{"blocking": True}]}, "a"*40, "42", "2")
        with self.assertRaises(ValueError):
            extra = dict(contract_id="packaging.release_manifest", required=True, status="pass")
            check_qualification(plan, dict(gate, decisions=decisions + [extra]), "a"*40, "42", "2")
        for attempt, rows in (("1", decisions), ("2", decisions[:-1]), ("2", decisions[:-1] + decisions[:1])):
            with self.subTest(attempt=attempt, last=rows[-1]), self.assertRaises(ValueError):
                check_qualification(plan, dict(gate, decisions=rows), "a"*40, "42", attempt)

    def test_qualification_plan_expands_only_by_catalog(self):
        plan = build_semantic_plan(self.legacy("full", ["include/qaplet.h"], event="schedule", ref="refs/heads/main"))
        self.assertEqual(plan["delivery_intent"], "qualification")
        self.assertEqual(plan["targets"], ["linux-x64", "win-x64", "linux-arm64"])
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

    def test_qualification_rejects_preview_even_for_an_application_observation(self):
        plan = build_semantic_plan(self.legacy("full", ["include/qaplet.h"], event="pull_request"))
        cid = "application.commander"
        self.assertFalse(next(r["required"] for r in plan["contracts"] if r["id"] == cid))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            receipt = EvidenceReceipt(cid, plan["delivery_intent"], "win-x64", plan["source"]["commit"],
                                      "manifest", load_contracts()[cid].executor, {}, {}, "not_selected", "preview")
            (root / "app.json").write_text(json.dumps(receipt.to_dict()), encoding="utf-8")
            gate = evaluate(plan, root)
            self.assertTrue(any(r["contract_id"] == cid and r["target"] == "win-x64"
                                and r["status"] == "not_selected" and r["gate_scope"] == "application"
                                for r in gate["required_failures"]))

            other = replace(receipt, source_commit="f" * 40)
            (root / "app.json").write_text(json.dumps(other.to_dict()), encoding="utf-8")
            rejected = evaluate(plan, root)["required_failures"]
            self.assertTrue(any(r["contract_id"] == cid and r["target"] == "win-x64"
                                and r["status"] == "fail" and r["gate_scope"] == "application" for r in rejected))

    def test_only_selected_prebuilt_cli_can_omit_the_sdk_worker(self):
        from verification_lineage import verify_sdk_consumer
        contracts = load_contracts()
        full = {"artifacts": ["evidence_bundle"]}
        inputs = {"cli-contract/build.json": "report", "cli-contract/artifacts": "binaries"}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sdk.json"
            for cid in ("packaging.sdk_external", "runtime.resource_failure", "sdk.cli_consumer"):
                contract = contracts[cid]
                command = ["python", "scripts/sdk.py", contract.executor.split(":")[1]]
                reused = command + ["--from-build", "supply/cli-contract/build.json"]
                with self.subTest(contract=cid):
                    with self.assertRaises(FileNotFoundError):
                        verify_sdk_consumer({"artifacts": []}, contract, command, inputs, path)
                    with self.assertRaises(ValueError):
                        verify_sdk_consumer({"artifacts": []}, contract, reused, inputs, path)
                    if cid == "sdk.cli_consumer":
                        verify_sdk_consumer(full, contract, reused, inputs, path)
                        with self.assertRaises(ValueError):
                            verify_sdk_consumer(full, contract, reused, {}, path)
                    else:
                        with self.assertRaises(ValueError):
                            verify_sdk_consumer(full, contract, reused, inputs, path)

    def test_sdk_worker_must_match_the_namespace_consumer(self):
        from verification_lineage import verify_worker
        plan = {"source": {"commit": "a", "run_id": "1", "attempt": "1"}, "plan_id": "plan"}
        parent = {"argv": ["unshare", "--net", "setpriv", "--phase", "external-sdk", "--consumer", "fault-consume"]}
        worker = {"argv": ["python", "scripts/sdk.py", "package-consume"]}
        proof = {"status": "pass", "plan_id": "plan", "report_id": "parent",
                 "ci": {"commit": "a", "run_id": "1", "run_attempt": "1"},
                 "network": {"parent_namespace": "net:[1]", "child_namespace": "net:[2]", "uid": 1, "gid": 1,
                             "interfaces": ["lo"], "ipv4_routes": "", "blocked_connect": {
                                 "address": "203.0.113.1", "port": 443, "errno": 101}},
                 "producer": {"sha256": "product"}, "recipe_inputs": [], "recipe_inputs_after": [],
                 "commands": [parent, worker], "namespace_command": parent}
        with tempfile.TemporaryDirectory() as temp, patch("verification_lineage._sha256", return_value="product"):
            root = Path(temp)
            child = root / "evidence/parent/isolated.json"
            child.parent.mkdir(parents=True)
            child.write_text(json.dumps({"commands": [worker]}), encoding="utf-8")
            (root / "producer.json").write_text(json.dumps(proof), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "namespace command differs"):
                verify_worker(plan, root, root / "sdk.json", "external-sdk", ["package-consume"])

    def test_producer_manifest_uses_stage_free_artifact_kind(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "portable_supply"
            manifest = build(plan, output)
            self.assertEqual(manifest["artifact_kind"], "portable_supply")
            self.assertNotIn("m0", json.dumps(manifest).lower())
            self.assertNotIn("m3", json.dumps(manifest).lower())
            self.assertTrue((output / "manifest.json").is_file())

    def test_scan_seals_nested_manifests_consumed_by_the_cycle_fixture(self):
        from verification_lineage import ProducerManifest
        from verification_runner import _file_identity
        plan = build_semantic_plan(self.legacy("fast", ["src/events.c"]))
        with tempfile.TemporaryDirectory() as temp:
            supply = Path(temp)
            fixture = supply / "fixture"
            sdk = fixture / "sdk"
            sdk.mkdir(parents=True)
            for directory in (supply, sdk):
                for name in ("manifest.json", "producer.json"):
                    (directory / name).write_text("{}", encoding="utf-8")
            manifest = build(plan, supply, scan=True)
            self.assertEqual([row["name"] for row in manifest["producer"]],
                             ["fixture/sdk/manifest.json", "fixture/sdk/producer.json"])
            producer = ProducerManifest(supply / "manifest.json", plan["source"]["commit"], plan["plan_id"])
            self.assertEqual(producer.signature, manifest["manifest_sha256"])
            def check():
                producer.verify_inputs([dict(_file_identity(fixture), path="fixture")])
            check()
            (sdk / "manifest.json").write_text('{"changed":true}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "directory differs"):
                check()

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

    def test_runner_blocks_a_real_lane_when_supply_is_missing(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        plan["contracts"] = [{"id": "runtime.startup", "required": True,
                              "selection_reason": "runner test"}]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "manifest.json"
            build(plan, root)
            receipt = run_contracts(plan, "linux-x64", ["runtime.startup"], root / "results",
                                    producer_manifest=str(manifest), execute=True)[0]
        self.assertEqual(receipt["status"], "blocked")
        self.assertIn("required producer input is missing", receipt["conclusion"])

    def test_public_c_contracts_use_one_semantic_adapter(self):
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

    def test_differential_plan_uses_unique_public_cases_and_honors_workload(self):
        from verification_public_c import CLIENTS, planned_cases, recipe
        from m3_ci import PUBLIC_C
        request = dict(event="push", ref="refs/heads/work", changed_paths=["scripts/sdk.py"])
        self.assertEqual(build_semantic_plan(request)["targets"], ["linux-x64"])
        plan = build_semantic_plan(dict(request, delivery_intent="integration"))
        rows = matrix(plan)["include"]
        self.assertEqual(set(map(id, CLIENTS.values())), set(map(id, PUBLIC_C.values())))
        self.assertEqual(len(CLIENTS), len(PUBLIC_C))
        self.assertIn("sdk.cli_consumer", next(r["contracts"] for r in rows if r["target"] == "linux-x64"))
        for row in rows:
            selected = set(row["contracts"]) & CLIENTS.keys()
            if row["target"] != "linux-x64":
                self.assertLessEqual(len(selected), 6)
                if row["target"] == "win-x64":
                    self.assertIn("filesystem.sync_limits", selected)
            for cid in selected:
                self.assertTrue(planned_cases(cid, row["target"], plan["workloads"][0]))
                self.assertEqual(recipe(CLIENTS[cid]).receipt, load_contracts()[cid].compatibility["build_report"])
        short = planned_cases("runtime.execution_limits", "linux-x64", "feedback_short")
        long = planned_cases("runtime.execution_limits", "linux-x64", "qualification_standard")
        self.assertEqual(len(long - short), 3)
        self.assertLess(short, long)

    def test_windows_format_replay_requires_every_applicable_case_and_exact_posix_markers(self):
        from verification_public_c import CLIENTS, replay_statuses
        client = CLIENTS["sdk.public_c_module_format"]
        applicable = client.applicable_cases("win-x64")
        replay = {key: dict(status="pass") if key in applicable else
                  dict(kind=client.PIPE_FIXTURE, status="not_run", reason=client.POSIX_PIPE_REASON) for key in client.CASES}
        raw = dict(scope="format-c", target="win-x64", workload_id="qualification_standard",
                   cases=dict.fromkeys(applicable), replay=replay)
        self.assertEqual(len(applicable), 19)
        self.assertEqual(len(replay), 22)
        self.assertEqual(replay_statuses(raw, client), dict.fromkeys(applicable, "pass"))
        for key in replay:
            short = {k: v for k, v in replay.items() if k != key}
            self.assertFalse(replay_statuses(dict(raw, replay=short), client))
            other = dict(replay, **{key: dict(status="not_run")})
            result = replay_statuses(dict(raw, replay=other), client)
            self.assertTrue(not result or result[key] == "not_run")
        self.assertFalse(replay_statuses(dict(raw, target="linux-x64"), client))

    def test_complete_native_supply_requires_the_package_external_cases(self):
        from verification_public_c import CLIENTS, planned_cases, replay_statuses
        child = "process.child_host_isolation"
        for cid, count, special in (("runtime.event_listener_lifecycle", 11, "warning-handles"),
                                    ("runtime.module_format_failures", 6, "12-c-close-canonical")):
            client = CLIENTS[cid]
            original = set(client.applicable("win-x64") if hasattr(client, "applicable") else client.CASES)
            self.assertEqual(len(original), count)
            for work in ("qualification_standard", "integration_standard", "release_smoke"):
                canonical = planned_cases(cid, "linux-x64", work)
                windows = planned_cases(cid, "win-x64", work)
                self.assertEqual(windows, {special})
                self.assertFalse(windows & canonical)
                self.assertEqual(canonical | windows, original)
        contracts = {child: (4, {"37-execfile-sdk-held"}),
                     "process.warning_diagnostics": (5, {"07-native-status", "07-native-status-no-memory"})}
        for cid, (count, delta) in contracts.items():
            full = planned_cases(cid, "win-x64", "qualification_standard")
            self.assertEqual(len(full), count)
            self.assertTrue(delta < full)
            self.assertEqual(planned_cases(cid, "win-x64", "release_smoke"), full)
            self.assertEqual(planned_cases(cid, "win-x64", "integration_standard"), delta)
            self.assertEqual(planned_cases(cid, "win-x64", "qualification_standard", full_native=False), delta)
        for intent in ("developer_feedback", "integration", "qualification", "release_candidate"):
            plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent=intent))
            linux, = [row for row in matrix(plan)["include"] if row["target"] == "linux-x64"]
            self.assertEqual(child in linux["contracts"], intent in {"qualification", "release_candidate"})
        client = CLIENTS[child]
        self.assertEqual(planned_cases(child, "linux-x64", "qualification_standard"), set(client.CASES))
        self.assertNotEqual(client.applicable_cases("linux-x64")[client.HELD],
                            client.applicable_cases("win-x64")[client.HELD])
        raw = dict(target="win-x64", scope=client.SCOPE, workload_id="qualification_standard",
                   cases={client.HELD: {}}, replay={"controlled": {client.HELD: {"status": "pass"}}})
        self.assertEqual(replay_statuses(raw, client, full_native=False), {client.HELD: "pass"})
        self.assertFalse(replay_statuses(raw, client))

    def test_native_oracle_delta_is_covered_by_the_canonical_cases(self):
        from m3_native_matrix import CANONICAL_SUITES, catalog, current_ci_suites
        inventory = catalog()
        primary = set(current_ci_suites("linux-x64", inventory))
        for target in ("win-x64", "darwin-arm64", "darwin-x64", "linux-arm64"):
            full = set(current_ci_suites(target, inventory))
            delta = set(current_ci_suites(target, inventory, delta=True))
            self.assertEqual(full - delta, CANONICAL_SUITES)
            self.assertLessEqual(full - delta, primary)
            for case in inventory["cases"].values():
                if case["route"] and case["route"]["suite"] in full - delta and target in case["applicable"]:
                    self.assertIn("linux-x64", case["applicable"])
        with self.assertRaises(ValueError):
            current_ci_suites("linux-x64", inventory, delta=True)

    def test_windows_filemap_is_a_checked_projection_of_one_native_command(self):
        from verification_public_c import CLIENTS, replay_statuses
        client = CLIENTS["filesystem.sync_limits"]
        fixtures = {client.fixture_name(mode): mode for mode in client.MODES if mode.startswith("windows-")}
        main = {"status": "pass", "graph": {"files": ["growth-quota.tmp"]}}
        mapped = dict(main, fixtures=fixtures)
        outcomes = {client.CASE: main, client.WINDOWS_FILEMAP: mapped}
        raw = {"target": "win-x64", "scope": client.SCOPE, "cases": {client.CASE: {"fixtures": fixtures}},
               "replay": {"ordinary": outcomes}}
        self.assertEqual(replay_statuses(raw, client), {client.CASE: "pass"})
        for field in (dict(status="fail"), dict(graph={}), dict(fixtures={})):
            outcomes[client.WINDOWS_FILEMAP] = dict(mapped, **field)
            self.assertFalse(replay_statuses(raw, client))
        del outcomes[client.WINDOWS_FILEMAP]
        self.assertFalse(replay_statuses(raw, client))

    def test_native_consumer_loader_follows_actual_host_and_page_measurement(self):
        from verification_evidence import _native_loader
        from verification_runner import _expected_host
        inputs = {"loaders/helpers.json": "bundle", "loaders/ape-aarch64.elf": "portable",
                  "official-arm64/ape-aarch64.elf": "official", "loaders/ape-aarch64.macho": "arm",
                  "loaders/ape-x86_64.macho": "intel", "loaders/ape-x86_64.elf": "linux"}
        for target, size, expected in (("linux-arm64", 4096, "official"), ("linux-arm64", 65536, "portable"),
                                       ("darwin-arm64", 16384, "arm"), ("darwin-x64", 4096, "intel"),
                                       ("linux-x64", 4096, "linux"), ("linux-arm64", 0, None)):
            system, arch = _expected_host(target)
            for digest in inputs.values():
                raw = dict(host=dict(os=system, execution_arch=arch, page_size=size), loader=dict(sha256=digest),
                           loader_manifest=dict(sha256="bundle"))
                self.assertEqual(_native_loader(target, raw, inputs), digest == expected)
        full = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
        self.assertIn("sdk_comparison", load_policies()["artifact_kinds"])
        self.assertLessEqual(set(full["artifacts"]), set(load_policies()["artifact_kinds"]))

    def test_clients_and_transport_match_the_planned_platforms(self):
        from verification_public_c import CLIENTS, SDK_CLIENTS, planned_cases, recipe, transport_paths
        plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="integration"))
        catalog = load_contracts()
        paths = transport_paths(plan, Path("supply"))
        self.assertEqual({"!" + path for path in paths["canonical"]} | set(paths["exclude_tools"]),
                         set(paths["shared"][2:]))
        rows = {row["target"]: set(row["contracts"]) for row in matrix(plan)["include"]}
        for cid, client in CLIENTS.items():
            self.assertEqual("supply/" + recipe(client).scope in paths["canonical"],
                             {t for t in rows if cid in rows[t]} == {"linux-x64"})
        full = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="qualification"))
        windows, = [row for row in matrix(full)["include"] if row["target"] == "win-x64"]
        additional = {"host.terminal", "host.readline_terminal", "process.terminal_signals"}
        self.assertTrue(additional <= set(windows["contracts"]))
        self.assertFalse(additional & rows["win-x64"])
        with tempfile.TemporaryDirectory() as empty:
            for selection in (plan, full):
                missing = {(row["contract_id"], row["target"]) for row in evaluate(selection, Path(empty))["failures"]
                           if row["contract_id"] in CLIENTS and row["reason"].endswith("receipt missing")}
                expected = {(cid, row["target"]) for row in matrix(selection)["include"]
                            for cid in row["contracts"] if cid in CLIENTS}
                self.assertEqual(missing, expected)
        for cid in additional:
            self.assertTrue(planned_cases(cid, "win-x64", "qualification_standard"))
        for cid in SDK_CLIENTS:
            self.assertNotIn(cid, rows["win-x64"])
            self.assertTrue(planned_cases(cid, "linux-x64", "integration_standard"))
        self.assertFalse(set(CLIENTS) & set(SDK_CLIENTS))

    def test_terminal_signal_replay_preserves_only_the_windows_oracle_exception(self):
        from verification_public_c import SDK_CLIENTS, replay_statuses
        client = SDK_CLIENTS["process.terminal_signals"]
        difference = "observed_oracle_restoration_difference"
        for target, cases, default in (("win-x64", client.WINDOWS, "default-raw"),
                                       ("linux-x64", client.LINUX, "signal-default-raw")):
            modes = {case: {side: dict(status="pass") for side in client.SIDES} for case in cases}
            backend = client.BACKENDS[target][0]
            raw = dict(target=target, scope=client.SCOPE, workload_id="qualification_standard", cases=cases,
                       replay=dict(ordinary={backend: dict(status="pass", modes=modes)}))

            def accepted():
                return replay_statuses(raw, client) == dict.fromkeys(cases, "pass")

            self.assertTrue(accepted())
            for case in cases:
                for side in client.SIDES:
                    modes[case][side]["status"] = difference
                    self.assertEqual(accepted(), (target, case, side) == ("win-x64", default, "oracle"))
                    modes[case][side]["status"] = "fail"
                    self.assertFalse(accepted())
                    modes[case][side]["status"] = "pass"

    def test_shared_builds_require_identical_inputs_and_selected_owner(self):
        from verification_public_c import CLIENTS, client_targets, recipe, shared_builds
        for intent in ("integration", "qualification"):
            plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent=intent))
            selected = client_targets(plan)
            owners = shared_builds(selected)
            by_scope = {recipe(CLIENTS[cid]).scope: targets for cid, targets in selected.items()}
            for cid, hosts in owners.items():
                for name, (owner, original) in hosts.items():
                    self.assertLessEqual(selected[cid], by_scope[owner.scope], (intent, cid, owner.scope))
                    self.assertNotEqual(owner.scope, recipe(CLIENTS[cid]).scope)
                    self.assertEqual(owner.link_inputs(original), recipe(CLIENTS[cid]).link_inputs(name))
        self.assertEqual(sum(map(len, owners.values())), 8)
        self.assertNotIn("host.stdio_close", owners)
        self.assertNotIn("host.stdio_close", shared_builds({cid: selected[cid] for cid in ("runtime.util_console", "host.stdio_close")}))
        for cid in owners:
            self.assertFalse(shared_builds({cid: selected[cid]}))
        self.assertNotIn("runtime.package_resolution_failures", owners)
        self.assertNotIn("process.child_host_isolation", owners)

    def test_raw_case_loss_and_duplicates_fail_even_on_zero_exit(self):
        from verification_runner import report_status
        for cases in (None, "bad", [], [{"case_id": "a", "status": "pass"}] * 2, {"a": "fail"}, {"b": "pass"},
                      [{"case_id": "a", "status": "blocked"}]):
            with self.subTest(cases=cases):
                report = dict(status="pass", required_cases=["a"], cases=cases)
                self.assertEqual(report_status(report, 0, "")[0], "fail")
        self.assertEqual(report_status(dict(status="pass", cases={"a": "pass"}), 0, "sdk.public_c_json")[0], "fail")

    def test_public_subprocesses_keep_order_and_reject_a_second_execution(self):
        ids = ["runtime.abort_engine_cleanup", "sdk.public_c_json", "runtime.job_checkpoints"]
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        with tempfile.TemporaryDirectory() as temp, patch("verification_runner._execute") as execute:
            execute.return_value = ("blocked", "missing", (), "", {}, {})
            results = run_contracts(plan, "linux-x64", ids, Path(temp), execute=True)
            self.assertEqual([item["contract_id"] for item in results], ids)
            self.assertEqual([item["status"] for item in results], ["blocked"] * len(ids))
            with self.assertRaisesRegex(ValueError, "receipt already exists"):
                run_contracts(plan, "linux-x64", ids, Path(temp), execute=True)
            self.assertCountEqual([call.args[0] for call in execute.call_args_list], ids)

    def test_one_native_consumer_per_target_executes_each_applicable_contract_once(self):
        catalog = load_contracts()
        for event in ("push", "pull_request", "schedule"):
            plan = build_semantic_plan(dict(self.legacy("full", ["src/main.c"]), event=event))
            selection = matrix(plan)
            native = selection["include"]
            self.assertCountEqual([r["target"] for r in native], plan["targets"])
            linux, = [r for r in native if r["target"] == "linux-x64"]
            self.assertLessEqual(self.linux_probes, set(linux["contracts"]))
            self.assertEqual("sdk.cli_consumer" in linux["contracts"], event != "push")
            rows = native + selection["variants"]
            self.assertEqual(len({r["consumer_id"] for r in rows}), len(rows))
            for row in rows:
                self.assertTrue(row["consumer_id"] and row["runner"] and row["required_artifacts"] and row["contracts"])
                self.assertEqual(row["workloads"], plan["workloads"])
            for row in native:
                self.assertEqual(row["execution_mode"], "native")
                expected = []
                for item in plan["contracts"]:
                    scope = catalog[item["id"]].applicability(row["target"])
                    if scope and (scope != "qualification" or "evidence_bundle" in plan["artifacts"]):
                        expected.append(item["id"])
                self.assertCountEqual(row["contracts"], expected)

    def failure_decision(self, cid, status, reason, target="linux-x64", scope="core"):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        plan.update(contracts=[{"id": cid, "required": True}], targets=[target], gate_scope=scope)
        receipt = EvidenceReceipt(cid, plan["delivery_intent"], target, plan["source"]["commit"],
                                  "manifest", load_contracts()[cid].executor, {}, {}, status, reason).to_dict()
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
            gate = evaluate(plan, Path(temp))
        self.assertEqual(gate["required_pass"], 0)
        failure, = gate["failures"]
        self.assertEqual(failure["status"], status)
        self.assertEqual(gate["status"] == "fail", failure["blocking"])
        return failure

    def test_loader_failure_is_expected_only_on_optional_platform(self):
        target = "linux-arm64"
        reason = load_policies()["optional_loader_failures"][target]
        optional = self.failure_decision("runtime.startup", "fail", reason, target)
        self.assertFalse(optional["blocking"])
        self.assertEqual(optional["classification"], "platform_expected")
        self.assertTrue(self.failure_decision("runtime.startup", "fail", reason)["blocking"])
        targets = load_targets()
        targets[target] = replace(targets[target], release_supported=True)
        with patch("verification_evidence.load_targets", return_value=targets):
            required = self.failure_decision("runtime.startup", "fail", reason, target, "release")
        self.assertTrue(required["blocking"])
        self.assertNotEqual(required["classification"], "platform_expected")

    def test_undeclared_capability_and_release_failure_preserve_raw_status(self):
        cid = "network.loopback"
        reason = "contract has no migrated real executor"
        self.assertTrue(self.failure_decision(cid, "blocked", reason)["blocking"])
        with patch("verification_evidence.load_policies", return_value=dict(load_policies(), not_implemented_contracts=[cid])):
            diagnostic = self.failure_decision(cid, "blocked", reason)
        self.assertEqual(diagnostic["classification"], "not_implemented")
        self.assertFalse(diagnostic["blocking"])
        with patch("verification_evidence.load_policies", return_value=dict(load_policies(), release_required_contracts=[cid])):
            self.assertTrue(self.failure_decision(cid, "blocked", reason)["blocking"])
        for scope in ("core", "qualification", "release"):
            row = self.failure_decision("packaging.release_manifest", "blocked", reason, scope=scope)
            self.assertEqual(row["classification"], "release_scope")
            self.assertEqual(row["blocking"], scope == "release")

    def test_application_and_qualification_failures_do_not_override_core(self):
        for scope, family in (("application", "application_validation"), ("qualification", "guest_contracts")):
            contracts = load_contracts()
            cid = "runtime.startup"
            contracts[cid] = replace(contracts[cid], test_family=family)
            with patch("verification_evidence.load_contracts", return_value=contracts):
                self.assertFalse(self.failure_decision(cid, "fail", "raw failure")["blocking"])
                self.assertTrue(self.failure_decision(cid, "fail", "raw failure", scope=scope)["blocking"])

    def test_public_replay_requires_all_cases_and_no_duplicate_group(self):
        from verification_public_c import CLIENTS
        from verification_public_c import replay_statuses
        client = CLIENTS["sdk.public_c_json"]
        ordinary = {name: {"status": "pass"} for name in client.CASES}
        raw = dict(scope=client.SCOPE, target="linux-x64", cases=dict(ordinary), replay={"ordinary": ordinary})
        self.assertEqual(set(replay_statuses(raw, client)), set(client.CASES))
        key = next(iter(ordinary))
        raw["replay"]["controlled"] = {key: ordinary[key]}
        self.assertEqual(replay_statuses(raw, client), {})
        raw["replay"].pop("controlled")
        ordinary.pop(key)
        self.assertEqual(replay_statuses(raw, client), {})

    def test_normalization_rejects_duplicate_receipt_across_artifacts(self):
        from verification_results_layout import normalize
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan = build_semantic_plan(dict(self.legacy("fast", ["src/main.c"]),
                                            run_context={"GITHUB_RUN_ATTEMPT": "2"}))
            (root / "plan.json").write_text(json.dumps(plan), encoding="utf-8")
            incoming = root / "incoming"
            name = f'verification-results-linux-x64-{plan["source"]["commit"]}-2'
            receipt = "linux-x64-runtime_startup.json"
            for source in (incoming / name, root / "results"):
                target = source / "linux-x64"
                target.mkdir(parents=True)
                (target / receipt).write_text(source.name, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate evidence"):
                normalize(root, root / "results")
            self.assertEqual((root / "results/linux-x64" / receipt).read_text(encoding="utf-8"), "results")

    def test_explicit_intent_and_tag_cannot_be_overridden_by_legacy_risk_or_docs(self):
        request = self.legacy("full", ["docs/development.md"], event="workflow_dispatch")
        integration = build_semantic_plan(dict(request, delivery_intent="integration"))
        self.assertEqual(integration["gate_scope"], "core")
        self.assertEqual(integration["targets"], ["linux-x64", "win-x64", "linux-arm64"])
        explicit = build_semantic_plan(dict(request, delivery_intent="qualification"))
        self.assertEqual(set(explicit["targets"]), set(load_targets()))
        release = build_semantic_plan(dict(request, event="push", ref="refs/tags/v1.0.0-rc1"))
        self.assertEqual(release["gate_scope"], "release")
        self.assertEqual(set(release["targets"]), set(load_targets()))
        rows = matrix(release)["include"]
        linux, = [row for row in rows if row["target"] == "linux-x64"]
        self.assertLessEqual(self.linux_probes | {"sdk.cli_consumer"}, set(linux["contracts"]))
        self.assertTrue(any("packaging.release_manifest" in row["contracts"] for row in rows))

    def test_linux_distribution_cannot_replace_a_full_or_darwin_bundle(self):
        from startup import check_native_loaders, linux_loader_entries
        from input_lock import InputLock, check_loader_bundle, loader_inputs
        locked = InputLock()
        launcher = loader_inputs(locked.component("cosmocc"))["bin/ape-x86_64.elf"]
        with self.assertRaises(ValueError):
            linux_loader_entries(dict(launcher, sha256="0" * 64), {}, locked)
        bundle = dict(operation="distribute", helpers=[dict(os="Linux", arch=arch)
                                                      for arch in ("x86_64", "aarch64")])
        with self.assertRaises(ValueError):
            check_native_loaders(bundle, locked, "Darwin")
        with self.assertRaises(ValueError):
            check_loader_bundle(bundle, locked)
        with self.assertRaises(ValueError):
            check_native_loaders(dict(bundle, helpers=bundle["helpers"][:1]), locked, "Linux")

    def test_portable_handoff_binds_loader_before_replay(self):
        from m3_native_matrix import validate_loader, PORTABLE_SUPPLY, CI_SUPPLY
        from unittest.mock import Mock
        from input_lock import InputLock, loader_inputs
        loader = loader_inputs(InputLock().component("cosmocc"))["bin/ape-x86_64.elf"]
        source = Mock()
        source.read.return_value = {"schema_version": 1, "report_kind": "ape-loaders", "operation": "distribute",
                                    "host": {"os": "Linux"}, "status": "pass", "input_lock": InputLock().identity()}
        ref = {"sha256": "1"*64, "size_bytes": 100}
        supply = dict(schema=PORTABLE_SUPPLY, loaders=ref, replay={})
        with patch("startup.check_native_loaders") as check:
            validate_loader(source, "linux-x64", {}, supply, loader, ref)
            check.assert_called_once()
            with self.assertRaisesRegex(ValueError, "manifest differs"):
                validate_loader(source, "linux-x64", {}, supply, loader, dict(ref, size_bytes=90))
            with self.assertRaises(ValueError):
                validate_loader(source, "linux-x64", {}, dict(supply, schema=CI_SUPPLY), loader, ref)

    def test_gate_binds_manifest_raw_report_and_receipt_digest(self):
        plan = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "plan.json"
            path.write_text(json.dumps(plan), encoding="utf-8")
            build(plan, root)
            manifest = root / "manifest.json"
            results = root / "results"
            target = results / "linux-x64"
            reads = []
            original_read = Path.read_bytes
            def observe(file):
                reads.append(file)
                return original_read(file)
            with patch.object(Path, "read_bytes", observe):
                receipt, = run_contracts(plan, "linux-x64", ["planner.plan_generation"], target,
                                         producer_manifest=str(manifest), execute=True, plan_path=path)
            self.assertEqual(reads.count(manifest), 1)
            self.assertEqual(reads.count(target / "_executions/planner_plan_generation.json"), 1)
            self.assertTrue(receipt["command"])
            self.assertEqual(receipt["artifact_lineage"]["manifest_sha256"], json.loads(manifest.read_bytes())["manifest_sha256"])
            self.assertEqual(json.loads((target / "_executions/planner_plan_generation.json").read_bytes()), matrix(plan))
            # Run the complete planner, then isolate its single receipt for the lineage mutations.
            plan = dict(plan, contracts=[row for row in plan["contracts"] if row["id"] == "planner.plan_generation"])
            self.assertEqual(evaluate(plan, results, manifest)["status"], "pass")
            stored = target / "linux-x64-planner_plan_generation.json"
            stored.write_text('{"status":"fail",' + json.dumps(receipt)[1:], encoding="utf-8")
            self.assertEqual(evaluate(plan, results, manifest)["status"], "fail")
            for change in (dict(input_digest="0" * 64), dict(target="win-x64"),
                           dict(workload_id="integration_standard"),
                           dict(artifact_lineage=dict(receipt["artifact_lineage"], manifest_sha256="0" * 64))):
                with self.subTest(field=next(iter(change))):
                    stored.write_text(json.dumps(dict(receipt, **change)), encoding="utf-8")
                    self.assertEqual(evaluate(plan, results, manifest)["status"], "fail")
            stored.write_text(json.dumps(receipt), encoding="utf-8")
            original = manifest.read_bytes()
            for data in (b"{}", b"null", original + b" "):
                with self.subTest(manifest=data[:12]):
                    manifest.write_bytes(data)
                    self.assertEqual(evaluate(plan, results, manifest)["status"], "fail")
            import verification_lineage
            failed = root / "lineage.json"
            manifest.write_bytes(b"{}")
            with patch.object(sys, "argv", ["lineage", "--plan", str(path), "--producer-manifest", str(manifest),
                                            "--results", str(target), "--report", str(failed)]):
                self.assertEqual(verification_lineage.main(), 1)
            diagnostic = json.loads(failed.read_bytes())
            self.assertFalse(diagnostic["required_checks_pass"])
            self.assertTrue(diagnostic["failures"])
            manifest.write_bytes(original)
            self.assertEqual(evaluate(plan, results, manifest)["status"], "pass")
            (target / "_executions/planner_plan_generation.json").write_text("{}", encoding="utf-8")
            self.assertEqual(evaluate(plan, results, manifest)["status"], "fail")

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

    def test_loopback_is_targeted_and_replayed_from_the_bound_image(self):
        from ci_network import HOST_CASES, PROTOCOLS, replay_profile
        normal = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        network = build_semantic_plan(self.legacy("fast", ["src/network_http.js"], event="pull_request"))
        self.assertNotIn("network_profile", normal["artifacts"])
        self.assertIn("network_profile", network["artifacts"])
        for path in ("scripts/m4_ws_test.py", "tests/contracts/test_m41_ws.py", "scripts/m44/isolation/run.py",
                     "toolchains/m4-tls-candidate.lock.json", "scripts/network_observations.py"):
            with self.subTest(path=path):
                self.assertIn("network_profile", build_semantic_plan(self.legacy("fast", [path]))["artifacts"])
        unrelated = build_semantic_plan(self.legacy("fast", ["scripts/m4_unrelated.py"]))
        self.assertNotIn("network_profile", unrelated["artifacts"])
        abort = build_semantic_plan(self.legacy("fast", ["tests/contracts/test_m3_abort_c.py"]))
        self.assertTrue({"runtime.abort_signal", "runtime.abort_engine_cleanup", "packaging.sdk_external"}
                        <= {item["id"] for item in abort["contracts"]})
        self.assertEqual(len(PROTOCOLS), len(set(PROTOCOLS.values())))
        common = set(HOST_CASES["linux-x64"])
        self.assertLess(set(HOST_CASES["linux-arm64"]), common)
        self.assertLess(set(HOST_CASES["win-x64"]) - {"wait_boundary"}, common)
        self.assertEqual(set(HOST_CASES["win-x64"]) - common, {"wait_boundary"})
        from ci_network import profile_commands, profile_image, check_profile_case
        commands = profile_commands(Path("network"), "win-x64", Path("results"))
        self.assertEqual(commands["wait_boundary"], [*commands["tcp_transport"], "--wait-boundary"])
        self.assertEqual(profile_image("wait_boundary"), profile_image("tcp_transport"))
        with self.assertRaises(ValueError):
            check_profile_case("wait_boundary", {"exit": 0, "output": "M4 TCP loopback: pass"})
        boundary = build_semantic_plan(self.legacy("fast", ["src/net_wait.h"], event="pull_request"))
        self.assertIn("win-x64", boundary["targets"])
        self.assertIn("network_profile", boundary["artifacts"])
        with self.assertRaisesRegex(ValueError, "selection mismatch"):
            replay_profile(dict(target="linux-x64", observations={}), "linux-x64", {})
        raw = dict(target="linux-arm64", observations=dict.fromkeys(HOST_CASES["linux-arm64"], dict(image="other")))
        with self.assertRaisesRegex(ValueError, "executable mismatch"):
            replay_profile(raw, "linux-arm64", {})

    def test_console_clack_requires_sigint_and_excludes_only_posix_sigterm(self):
        from node_clack import CASES
        from verification_public_c import replay_cases
        cid = "application.interactive_cli"
        raw = dict(scope="clack", status="pass", target="win-x64", workload_id="qualification_standard")
        windows = dict.fromkeys(set(CASES) - {"sigterm"}, "pass")
        posix = dict.fromkeys(CASES, "pass")
        self.assertEqual(replay_cases(cid, dict(raw, verified_cases=windows)), windows)
        self.assertEqual(replay_cases(cid, dict(raw, verified_cases=posix)), {})
        self.assertEqual(replay_cases(cid, dict(raw, verified_cases=dict(windows, sigint="fail"))), {})
        raw["target"] = "linux-x64"
        self.assertEqual(replay_cases(cid, dict(raw, verified_cases=windows)), {})
        self.assertEqual(replay_cases(cid, dict(raw, verified_cases=posix)), posix)

    def test_short_replay_cannot_qualify_and_extended_requires_dispatch(self):
        from verification_public_c import replay_cases
        default = build_semantic_plan(self.legacy("fast", ["src/runtime.c"]))
        scheduled = build_semantic_plan(dict(event="schedule"))
        extended = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent="extended_endurance"))
        self.assertEqual(default["workloads"], ["feedback_short"])
        self.assertEqual(scheduled["workloads"], ["qualification_standard"])
        self.assertEqual(extended["workloads"], ["release_endurance"])
        self.assertFalse(extended["release_ready"])
        self.assertEqual(extended["targets"], ["linux-x64", "win-x64"])
        self.assertNotIn("qualification.soak", {item["id"] for item in scheduled["contracts"]})
        self.assertFalse(any(c["id"].startswith("application.") for c in default["contracts"]))
        self.assertIn("application.commander", {c["id"] for c in scheduled["contracts"]})
        for plan in (default, scheduled, extended):
            self.assertEqual([row["target"] for row in matrix(plan)["include"]], plan["targets"])
        sample = dict(scope="mixed", status="pass", workload_id="feedback_short", result={"sha256": "a"*64},
                      workload=dict(scope="development", validation_profile="fast", mode="mixed", count=3,
                                    warmup_count=3, measured_workloads=dict(load=1, cancel=1, error=1)))
        self.assertEqual(replay_cases("runtime.mixed", sample), {"mixed": "pass"})
        for workload in ("qualification_standard", "release_endurance"):
            self.assertEqual(replay_cases("runtime.mixed", dict(sample, workload_id=workload)), {})

    def test_late_pr_must_cover_the_same_push_before_suppressing_a_build(self):
        from verification_plan import feedback_owner
        request = self.legacy("fast", ["scripts/ci_network.py"])
        sha = request["commit"]
        request.update(stage="development", deleted_paths=[], event_inputs={
            "after": sha, "repository": {"default_branch": "main"}})
        repo = {"full_name": "owner/repo", "id": 11}
        pr = {"head": {"ref": "topic", "sha": sha, "repo": repo},
              "base": {"ref": "main", "sha": "a" * 40, "repo": repo}}
        run = dict(id=73, event="pull_request", path=".github/workflows/ci.yml", head_sha=sha,
                   head_branch="topic", status="queued", conclusion=None, repository=repo,
                   head_repository=repo, pull_requests=[pr])
        empty = json.dumps({"workflow_runs": []})
        plan = build_semantic_plan(request)
        env = dict(GITHUB_ACTIONS="true", GITHUB_EVENT_NAME="push", GITHUB_REPOSITORY=repo["full_name"],
                   GITHUB_SHA=sha, GITHUB_REF=request["ref"])
        with patch("os.environ", env), patch("ci_tiers.time.sleep") as sleep, patch(
                "ci_tiers.decision", return_value=dict(request, event="pull_request")):
            for candidate, owner in ((run, "73"), (dict(run, head_sha="b" * 40), ""),
                                     (dict(run, conclusion="failure"), "")):
                with patch("ci_evidence.actions_metadata", side_effect=[
                        empty, json.dumps({"workflow_runs": [candidate]})]) as fetch:
                    self.assertEqual(feedback_owner(request, plan), owner)
                    self.assertEqual(fetch.call_count, 2)
            self.assertEqual(sleep.call_count, 3)
            with patch("ci_evidence.actions_metadata", side_effect=[empty, OSError()]):
                self.assertFalse(feedback_owner(request, plan))

    def test_matching_events_payload_only_narrows_branch_push(self):
        source, header = "src/node_events.js", "src/node_events_source.h"
        pair = self.legacy("fast", [source, header])
        push = build_semantic_plan(pair)
        self.assertEqual(push["contracts"], build_semantic_plan(self.legacy("fast", [source]))["contracts"])
        self.assertNotIn("compiler_cache", push["artifacts"])
        for delta in (dict(event="pull_request"), dict(changed_paths=[header]), dict(added_paths=[header]),
                      dict(deleted_paths=[header]), dict(diff_complete=False), dict(delivery_intent="integration")):
            with self.subTest(delta=delta):
                self.assertIn("compiler_cache", build_semantic_plan(dict(pair, **delta))["artifacts"])
        with patch("embed_node_events.generate", side_effect=ValueError("stale")), self.assertRaises(ValueError):
            build_semantic_plan(pair)

    def test_targeted_feedback_and_dispatch_ownership(self):
        from verification_plan import feedback_owner
        request = self.legacy("fast", ["src/events.c"])
        feedback = build_semantic_plan(request)
        self.assertNotIn("compiler_cache", feedback["artifacts"])
        self.assertNotIn("native_probes", feedback["artifacts"])
        row, = matrix(feedback)["include"]
        self.assertEqual(self.linux_probes.intersection(row["contracts"]), {"runtime.startup", "sdk.public_abi"})
        self.assertIn("runtime.event_listener_lifecycle", row["contracts"])
        main = build_semantic_plan(dict(request, ref="refs/heads/main",
            event_inputs={"repository": {"default_branch": "main"}}))
        self.assertEqual(main["delivery_intent"], "integration")
        self.assertIn("compiler_cache", main["artifacts"])
        linux, = [r for r in matrix(main)["include"] if r["target"] == "linux-x64"]
        self.assertLessEqual(self.linux_probes | {"sdk.cli_consumer"}, set(linux["contracts"]))
        for path, target in (("src/platform_win.c", "win-x64"), ("tests/native/page_size.c", "linux-arm64")):
            pr = build_semantic_plan(self.legacy("fast", [path], event="pull_request"))
            self.assertIn(target, pr["targets"])
            self.assertEqual(pr["gate_scope"], "qualification")
        def owner(selection, *, workflow, covers, retry_empty):
            self.assertTrue(retry_empty)
            self.assertEqual(workflow, "ci.yml")
            self.assertFalse(covers(dict(request, event="pull_request", changed_paths=["docs/a.md"])))
            return "42" if covers(dict(request, event="pull_request")) else ""
        with patch("ci_tiers.push_feedback_owner", side_effect=owner):
            self.assertEqual(feedback_owner(request, feedback), "42")
            self.assertFalse(feedback_owner(request, main))
        workflows = [json.loads((ROOT / ".github/workflows" / name).read_text(encoding="utf-8"))
                     for name in ("ci.yml", "m0.yml", "m3-acceptance.yml")]
        self.assertEqual(sum("schedule" in wf["on"] for wf in workflows), 1)
        self.assertEqual(sum("pull_request" in wf["on"] for wf in workflows), 1)
        self.assertNotIn("paths", workflows[0]["on"]["pull_request"])
        self.assertEqual(workflows[0]["on"]["push"]["tags"][1:],
                         ["!" + t for t in workflows[1]["on"]["push"]["tags"]])

    def test_qualification_cannot_be_demoted_by_feedback(self):
        for path in ("scripts/verification_evidence.py", "scripts/verification_plan.py", "scripts/catalog/contracts.json",
                     "include/qaplet.h", "src/runtime.c", "src/node_resources.c", "patches/quickjs.patch",
                     "toolchains/qaplet.lock.json", "scripts/ape_helpers.py", "third_party/cosmopolitan", "unknown", None):
            with self.subTest(path=path):
                change = self.legacy("fast", [path, "docs/a.md"] if path else [], event="pull_request")
                plan = build_semantic_plan(change)
                self.assertEqual(plan["targets"], load_policies()["qualification_targets"])
                self.assertTrue(plan["qualification_reasons"])
                self.assertEqual(plan["workloads"], ["qualification_standard"])
                self.assertTrue({"page_variant", "evidence_bundle", "compiler_cache", "offline_rebuild", "windows_trial"} <= set(plan["artifacts"]))
                self.assertNotIn("packaging.release_manifest", {c["id"] for c in plan["contracts"]})
                for row in matrix(plan)["include"]:
                    self.assertTrue({"runtime.lifecycle", "runtime.mixed", "compatibility.host_cycles"} <= set(row["contracts"]))
        request = self.legacy("fast", ["src/node_events.js"], event="pull_request")
        for delta in ({"deleted_paths": ["src/former.js"]}, {"diff_complete": False}):
            self.assertEqual(build_semantic_plan(dict(request, **delta))["gate_scope"], "qualification")

    def test_qualification_keeps_native_workloads_and_one_missing_page(self):
        workflow = json.loads((ROOT / ".github/workflows/ci.yml").read_bytes())
        jobs = workflow["jobs"]
        dependencies = {"plan", "checks", "producer", "consumers", "variant-consumers", "offline-rebuild"}
        self.assertEqual(set(jobs), dependencies | {"build"})
        self.assertCountEqual(jobs["build"]["needs"], dependencies)
        self.assertNotIn("hosted-plan.json", json.dumps(workflow))
        for job, output in (("consumers", "matrix"), ("variant-consumers", "variants")):
            self.assertEqual(set(jobs[job]["needs"]), {"plan", "producer"})
            self.assertIn("needs.plan.outputs." + output, jobs[job]["strategy"]["matrix"]["include"])
            self.assertFalse(jobs[job]["strategy"]["fail-fast"])
        # A single download is unpacked directly. Give it the same named root as multiple matches.
        single, multiple = [s for s in jobs["build"]["steps"] if "out/verification/incoming" in s.get("with", {}).get("path", "")]
        self.assertIn("outputs.targets)[1] == null", single["if"])
        self.assertIn("outputs.targets)[1] != null", multiple["if"])
        self.assertEqual(single["with"]["path"], multiple["with"]["path"] + "/" + single["with"]["name"])
        self.assertEqual(single["with"]["name"], multiple["with"]["pattern"].replace(
            "*", "$"+"{{ fromJSON(needs.plan.outputs.targets)[0] }}"))
        self.assertFalse(multiple["with"]["merge-multiple"])
        pages = jobs["variant-consumers"]["steps"]
        self.assertEqual(sum("qualification_guest.py --page-delta" in step.get("run", "") for step in pages), 1)
        self.assertEqual(sum("verify-page-delta" in step.get("run", "") for step in pages), 1)
        self.assertFalse(any("--sdk-64k" in step.get("run", "") for step in pages))
        self.assertEqual(sum("--page-variant-digest" in step.get("run", "") for step in
                             jobs["build"]["steps"]), 2)
        for profile in ("qualification", "release_candidate"):
            plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent=profile))
            self.assertNotIn("guest_payload", plan["artifacts"])
            self.assertTrue({"page_variant", "evidence_bundle", "offline_rebuild", "windows_trial"} <= set(plan["artifacts"]))
            self.assertEqual(len(plan["targets"]), 5)
            for row in matrix(plan)["include"]:
                selected = set(row["contracts"])
                self.assertTrue({"runtime.lifecycle", "runtime.mixed", "sdk.public_abi", "compatibility.node_api",
                                 "process.signal_delivery", "process.child_host_isolation", "host.terminal",
                                 "host.readline_terminal"} <= selected)
                if row["target"] in ("linux-x64", "win-x64"):
                    public = {cid for cid, contract in load_contracts().items() if "public_c" in contract.capabilities}
                    self.assertTrue(public and public <= selected)

    def test_full_admission_needs_independent_originals(self):
        plan = build_semantic_plan(self.legacy("fast", ["scripts/verification_evidence.py"], event="pull_request"))
        with tempfile.TemporaryDirectory() as folder:
            result = evaluate(plan, Path(folder))
            self.assertTrue(any(f["contract_id"] == "qualification" for f in result["required_failures"]))
            result = evaluate(plan, Path(folder), jobs={})
            self.assertEqual({f["contract_id"] for f in result["required_failures"]
                              if f["contract_id"].startswith("qualification.") and f["status"] == "fail"},
                             {"qualification.linux_fixtures", "qualification.page_coverage",
                              "qualification.offline_rebuild", "qualification.windows_trial"})

    def test_admission_rejects_skips_cancellation_and_wrong_plan(self):
        plan = self.documentation_plan("docs/guides/a.md", "pull_request")
        plan["source"]["run_id"] = "123"
        jobs = {key: {"result": "skipped"} for key in ("producer", "consumers", "variant-consumers", "offline-rebuild")}
        jobs.update(plan={"result": "success", "outputs": {"plan_id": plan["plan_id"]}}, checks={"result": "success"})
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(evaluate(plan, Path(folder), jobs=jobs)["status"], "pass")
            for job, row in jobs.items():
                for status in {"success", "cancelled", "skipped", "failure", None} - {row["result"]}:
                    rejected = dict(jobs)
                    if status is None:
                        del rejected[job]
                    else:
                        rejected[job] = dict(row, result=status)
                    with self.subTest(job=job, result=status):
                        self.assertEqual(evaluate(plan, Path(folder), jobs=rejected)["status"], "fail")
            jobs["plan"]["outputs"]["plan_id"] = "other"
            self.assertEqual(evaluate(plan, Path(folder), jobs=jobs)["status"], "fail")

    def test_product_pr_runs_superset_of_affected_node_comparison(self):
        from ci_tiers import node_groups
        from verification_model import VerificationPlan
        paths = ["src/node_package_resolver.c", "src/cjs.c"]
        request = self.legacy("fast", paths, event="pull_request")
        self.assertEqual(set.union(*(node_groups(p) for p in paths)), {"files", "modules", "applications"})
        plan = build_semantic_plan(request)
        self.assertEqual(VerificationPlan.from_dict(plan).to_dict()["contracts"], plan["contracts"])
        selected = {item["id"]: item for item in plan["contracts"]}
        self.assertEqual(plan["verification_level"], "qualification")
        self.assertNotIn("suite_groups", selected["compatibility.node_api"])
        self.assertFalse(selected["application.commander"]["required"])
        self.assertFalse(selected["application.interactive_cli"]["required"])
        self.assertNotIn("qualification.soak", selected)
        self.assertIn("compatibility.host_cycles", selected)

    def test_native_groups_follow_target_applicability(self):
        def native_matrix(intent):
            plan = build_semantic_plan(dict(event="workflow_dispatch", delivery_intent=intent))
            return matrix(plan)["include"]

        feedback = native_matrix("developer_feedback")
        self.assertEqual([row["target"] for row in feedback], ["linux-x64"])
        integration = native_matrix("integration")
        self.assertEqual([row["target"] for row in integration], ["linux-x64", "win-x64", "linux-arm64"])
        self.assertFalse(any(row["runner"].startswith("macos-") for row in feedback + integration))
        qualification = native_matrix("qualification")
        self.assertEqual(len(qualification), 5)
        self.assertIn("filesystem.async_ownership", next(row["contracts"] for row in qualification if row["target"] == "darwin-arm64"))


if __name__ == "__main__":
    unittest.main()
