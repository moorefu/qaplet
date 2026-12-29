#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Load and query the semantic verification catalog."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Mapping, Optional

from verification_model import ContractSpec, TargetSpec, WorkloadSpec


ROOT = Path(__file__).resolve().parents[1]
CATALOG_DIR = Path(__file__).resolve().parent / "catalog"


def _read(name: str) -> Mapping:
    path = CATALOG_DIR / name
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def load_targets() -> dict[str, TargetSpec]:
    return {item.id: item for item in (TargetSpec.from_dict(value) for value in _read("targets.json")["targets"])}


def load_workloads() -> dict[str, WorkloadSpec]:
    return {item.id: item for item in (WorkloadSpec.from_dict(value) for value in _read("workloads.json")["workloads"])}


def load_contracts() -> dict[str, ContractSpec]:
    catalog = _read("contracts.json")
    rows = [ContractSpec.from_dict(value) for value in catalog["contracts"]]
    drivers = set()
    for item in catalog["public_c"] + catalog["sdk_clients"]:
        public = item in catalog["public_c"]
        name, driver = item["id"], item["driver"]
        if driver in drivers:
            raise ValueError("duplicate public consumer: " + driver)
        drivers.add(driver)
        script = "scripts/verification_public_c.py"
        kind = "public_c" if public else "sdk_client"
        inputs = ["portable_supply", "sdk_archive", "loader_bundle"]
        inputs.extend(["reviewed_public_c_source", "native_consumer"] if public else ["sdk_cli"])
        if item.get("dependency") == "typescript":
            inputs.append("oracle")
        if item.get("dependency"):
            inputs.append(item["dependency"])
        rows.append(ContractSpec.from_dict(dict(
            id=name, executor=script + ":" + name, capabilities=[name.split(".")[0], kind],
            inputs=inputs, targets=item.get("targets", {"linux-x64": "canonical", **dict.fromkeys(item.get("differences", []), "differential")}),
            workloads={"developer_feedback": "feedback_short", "integration": "integration_standard",
                       "qualification": "qualification_standard", "release_candidate": "release_smoke"},
            evidence=["case_receipt", "raw_report", "artifact_lineage"], test_family=item["family"],
            compatibility=dict(script=script, operation="run", driver=driver, build_report=driver + "/build.json" if public else "sdk/build.json"))))
    for item in catalog["replays"]:
        name, driver = item["id"], item["driver"]
        if driver in drivers:
            raise ValueError("duplicate replay driver: " + driver)
        drivers.add(driver)
        script = "scripts/verification_public_c.py"
        targets = item.get("targets", {"linux-x64": "canonical"})
        if name in ("runtime.lifecycle", "runtime.mixed", "compatibility.host_cycles"):
            targets.update(dict.fromkeys(("linux-arm64", "darwin-arm64", "darwin-x64"), "qualification"))
        if "endurance" in item["inputs"] or "cycle_fixture" in item["inputs"]:
            targets["win-x64"] = "differential"
        rows.append(ContractSpec.from_dict(dict(
            id=name, executor=script + ":" + name, capabilities=[name.split(".")[0], "sdk_replay"],
            inputs=["portable_supply", "sdk_archive", "loader_bundle", *item["inputs"]], targets=targets,
            workloads=({"qualification": "release_endurance"} if driver == "soak" else
                       {"qualification": "qualification_standard", "release_candidate": "release_smoke",
                        **({"developer_feedback": "feedback_short", "integration": "integration_standard"}
                           if item["family"] == "runtime_contracts" else
                           {"developer_feedback": "feedback_short"} if "oracle" in item["inputs"] else {})}),
            evidence=["case_receipt", "raw_report", "artifact_lineage"], test_family=item["family"],
            compatibility=dict(script=script, operation="run", driver=driver,
                                                              build_report="sdk/build.json"))))
    contracts = {item.id: item for item in rows}
    if len(contracts) != len(rows):
        raise ValueError("duplicate contract id")
    return contracts


def load_policies() -> Mapping:
    return _read("policies.json")


def validate_catalog() -> None:
    targets = load_targets()
    workloads = load_workloads()
    contracts = load_contracts()
    policies = load_policies()
    for key in ("hosted_contracts", "native_contracts", "not_implemented_contracts", "release_required_contracts"):
        if len(set(policies[key])) != len(policies[key]) or set(policies[key]) - contracts.keys():
            raise ValueError("invalid policy selection: " + key)
    for contract in contracts.values():
        missing_targets = set(contract.targets) - set(targets)
        if missing_targets:
            raise ValueError(contract.id + " references unknown targets: " + ", ".join(sorted(missing_targets)))
        missing_workloads = set(contract.workloads.values()) - set(workloads)
        if missing_workloads:
            raise ValueError(contract.id + " references unknown workloads: " + ", ".join(sorted(missing_workloads)))
        if not contract.executor:
            raise ValueError(contract.id + " must declare an executor")
    for key in ("ordinary_push_targets", "integration_targets", "qualification_targets", "extended_targets"):
        unknown = set(policies[key]) - set(targets)
        if unknown:
            raise ValueError(key + " references unknown targets: " + ", ".join(sorted(unknown)))

    if (policies["qualification_targets"] != ["linux-x64", "win-x64", "linux-arm64"]
            or set(policies["extended_targets"]) != {"linux-x64", "win-x64", "linux-arm64", "darwin-x64", "darwin-arm64"}
            or len(policies["extended_targets"]) != len(targets)):
        raise ValueError("Incomplete product or release platform policy")


def native_qualification(plan):
    return bool({"evidence_bundle", "darwin_native"}.intersection(plan.get("artifacts", ())))


def qualification_hosts(scope):
    policies = load_policies()
    if scope == "product":
        return tuple(policies["qualification_targets"])
    if scope == "all":
        return tuple(policies["extended_targets"])
    darwin = tuple(t for t in policies["extended_targets"] if t.startswith("darwin-"))
    if scope == "darwin":
        return darwin
    if scope in darwin:
        return (scope,)
    raise ValueError("Unknown platform scope")


def validate_platforms(plan):
    """Unmarked historical qualifications selected all native hosts."""
    scope = plan.get("platform_scope", "all")
    event = plan["source"]["event"]
    extension = "darwin_native" in plan["artifacts"]
    if (list(qualification_hosts(scope)) != plan["targets"]
            or (extension and not {"portable_supply", "native_consumer", "native_probes",
                                   "host_probes"} <= set(plan["artifacts"]))
            or (scope == "product" and not {"page_variant", "offline_rebuild", "windows_trial",
                                             "reproducibility", "sdk_comparison"} <= set(plan["artifacts"]))
            or (scope != "all" and (plan["delivery_intent"] != "qualification"
                                    or plan["verification_level"] != "qualification"
                                    or plan["gate_scope"] != "qualification"
                                    or plan["workloads"] != ["qualification_standard"]
                                    or plan["source"].get("ref", "").startswith("refs/tags/")))
            or (event == "pull_request" and "platform_scope" in plan and scope != "product")
            or (scope != "all" and event not in ("workflow_dispatch", "pull_request"))
            or extension != scope.startswith("darwin")
            or extension == ("evidence_bundle" in plan["artifacts"])
            or (extension and (event != "workflow_dispatch"
                                or "qualification_gate" not in plan["pending_requirements"]))):
        raise ValueError("Inconsistent platform scope, source or target set")
    return scope


def applicable_contracts(contract_ids: Iterable[str], target_id: str, required_only: bool = False) -> list[ContractSpec]:
    contracts = load_contracts()
    result = []
    for contract_id in contract_ids:
        contract = contracts.get(contract_id)
        if contract is None:
            raise ValueError("unknown contract: " + contract_id)
        if contract.applicability(target_id) is not None:
            result.append(contract)
        elif required_only:
            raise ValueError(contract_id + " is required but not applicable to " + target_id)
    return result


def target_ids_for_level(level: str) -> tuple[str, ...]:
    policies = load_policies()
    key = {"smoke": "ordinary_push_targets", "targeted": "integration_targets", "standard": "integration_targets",
           "qualification": "qualification_targets", "release": "extended_targets"}.get(level)
    if key is None:
        raise ValueError("unknown verification level: " + level)
    return tuple(policies[key])
