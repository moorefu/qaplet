#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Semantic verification model shared by planning, execution and evidence.

The model deliberately keeps historical milestone names out of the current
verification interface.  Compatibility adapters may still expose those names
at the CLI and archive seams, but new plans and receipts use the fields below.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Any, Mapping, Optional, Tuple


SCHEMA_VERSION = 2

CHANGE_SCOPES = frozenset({"docs", "network", "runtime", "platform", "toolchain", "packaging", "release", "unknown"})
DELIVERY_INTENTS = frozenset({"developer_feedback", "integration", "qualification", "release_candidate", "publish"})
VERIFICATION_LEVELS = frozenset({"smoke", "targeted", "standard", "qualification", "release"})
EXECUTION_MODES = frozenset({"build", "consume", "replay", "endurance", "assemble"})
EVIDENCE_POLICIES = frozenset({"feedback", "integration_gate", "qualification_gate", "release_gate"})
RESULT_STATUSES = frozenset({"pass", "fail", "not_applicable", "not_selected", "blocked", "not_run"})


def _strings(value: Any, field_name: str) -> Tuple[str, ...]:
    if value is None:
        return ()
    if isinstance(value, str) or not isinstance(value, (list, tuple)):
        raise ValueError(field_name + " must be an array of strings")
    result = tuple(value)
    if not all(isinstance(item, str) and item for item in result):
        raise ValueError(field_name + " must be an array of non-empty strings")
    return result


def _enum(value: Any, allowed: frozenset[str], field_name: str) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(field_name + " must be one of " + ", ".join(sorted(allowed)))
    return value


@dataclass(frozen=True)
class TargetSpec:
    id: str
    os_family: str
    architecture: str
    abi: str
    page_sizes: Tuple[int, ...] = ()
    execution_modes: Tuple[str, ...] = ()
    release_supported: bool = False

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "TargetSpec":
        target_id = value.get("id")
        if not isinstance(target_id, str) or not target_id:
            raise ValueError("target id is required")
        page_sizes = tuple(value.get("page_sizes", ()))
        if not page_sizes or not all(isinstance(item, int) and item > 0 for item in page_sizes):
            raise ValueError("target page_sizes must contain positive integers")
        return cls(target_id, str(value.get("os_family", "")), str(value.get("architecture", "")),
                   str(value.get("abi", "")), page_sizes, _strings(value.get("execution_modes"), "execution_modes"),
                   bool(value.get("release_supported", False)))

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "os_family": self.os_family, "architecture": self.architecture,
                "abi": self.abi, "page_sizes": list(self.page_sizes),
                "execution_modes": list(self.execution_modes), "release_supported": self.release_supported}


@dataclass(frozen=True)
class WorkloadSpec:
    id: str
    verification_level: str
    cases: int = 0
    execution_mode: str = "consume"
    excluded_from: Tuple[str, ...] = ()
    lifecycle_iterations: int = 0
    mixed_iterations: int = 0
    duration_seconds: int = 0

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "WorkloadSpec":
        workload_id = value.get("id")
        if not isinstance(workload_id, str) or not workload_id:
            raise ValueError("workload id is required")
        cases = value.get("cases", 0)
        if not isinstance(cases, int) or cases < 0:
            raise ValueError("workload cases must be a non-negative integer")
        limits = [value.get(name, 0) for name in ("lifecycle_iterations", "mixed_iterations", "duration_seconds")]
        if any(type(item) is not int or item < 0 for item in limits):
            raise ValueError("invalid continuous workload limits")
        execution_mode = _enum(value.get("execution_mode", "consume"), EXECUTION_MODES, "execution_mode")
        return cls(workload_id, _enum(value.get("verification_level"), VERIFICATION_LEVELS, "verification_level"),
                   cases, execution_mode, _strings(value.get("excluded_from"), "excluded_from"), *limits)

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "verification_level": self.verification_level, "cases": self.cases,
                "execution_mode": self.execution_mode, "excluded_from": list(self.excluded_from),
                "lifecycle_iterations": self.lifecycle_iterations, "mixed_iterations": self.mixed_iterations,
                "duration_seconds": self.duration_seconds}


@dataclass(frozen=True)
class ContractSpec:
    id: str
    kind: str
    capabilities: Tuple[str, ...]
    executor: str
    inputs: Tuple[str, ...]
    targets: Mapping[str, str]
    workloads: Mapping[str, str]
    evidence: Tuple[str, ...]
    historical_aliases: Tuple[str, ...] = ()
    test_family: str = "runtime_contracts"
    compatibility: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "ContractSpec":
        contract_id = value.get("id")
        if not isinstance(contract_id, str) or not contract_id or re.match(r"^m\d(?:$|[_-])", contract_id, re.IGNORECASE):
            raise ValueError("contract id must be a current semantic id")
        targets = value.get("targets", {})
        workloads = value.get("workloads", {})
        if not isinstance(targets, Mapping) or not targets:
            raise ValueError("contract targets are required")
        if not isinstance(workloads, Mapping) or not workloads:
            raise ValueError("contract workloads are required")
        return cls(contract_id, str(value.get("kind", "product_behavior")),
                   _strings(value.get("capabilities"), "capabilities"), str(value.get("executor", "")),
                   _strings(value.get("inputs"), "inputs"), dict(targets), dict(workloads),
                   _strings(value.get("evidence"), "evidence"), _strings(value.get("historical_aliases"), "historical_aliases"),
                   str(value.get("test_family", "runtime_contracts")),
                   dict(value.get("compatibility", {})))

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "capabilities": list(self.capabilities),
                "executor": self.executor, "inputs": list(self.inputs), "targets": dict(self.targets),
                "workloads": dict(self.workloads), "evidence": list(self.evidence),
                "historical_aliases": list(self.historical_aliases), "test_family": self.test_family,
                "compatibility": dict(self.compatibility)}

    def applicability(self, target_id: str) -> Optional[str]:
        return self.targets.get(target_id)


@dataclass(frozen=True)
class ContractSelection:
    id: str
    required: bool
    selection_reason: str
    suite_groups: Tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "required": self.required, "selection_reason": self.selection_reason,
                **({"suite_groups": list(self.suite_groups)} if self.suite_groups else {})}


@dataclass(frozen=True)
class VerificationPlan:
    schema_version: int
    plan_id: str
    source: Mapping[str, str]
    change_scope: Tuple[str, ...]
    delivery_intent: str
    verification_level: str
    execution_mode: str
    contracts: Tuple[ContractSelection, ...]
    targets: Tuple[str, ...]
    workloads: Tuple[str, ...]
    artifacts: Tuple[str, ...]
    pending_requirements: Tuple[str, ...]
    execution_status: str = "planned"
    release_ready: bool = False
    compatibility: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise ValueError("unsupported verification plan schema")
        if not self.plan_id:
            raise ValueError("plan_id is required")
        if not self.change_scope or any(item not in CHANGE_SCOPES for item in self.change_scope):
            raise ValueError("invalid change_scope")
        _enum(self.delivery_intent, DELIVERY_INTENTS, "delivery_intent")
        _enum(self.verification_level, VERIFICATION_LEVELS, "verification_level")
        _enum(self.execution_mode, EXECUTION_MODES, "execution_mode")
        if not self.contracts or not self.targets or not self.workloads:
            raise ValueError("semantic plan must select contracts, targets and workloads")

    def to_dict(self) -> dict[str, Any]:
        return {"schema_version": self.schema_version, "plan_id": self.plan_id, "source": dict(self.source),
                "change_scope": list(self.change_scope), "delivery_intent": self.delivery_intent,
                "verification_level": self.verification_level, "execution_mode": self.execution_mode,
                "contracts": [item.to_dict() for item in self.contracts], "targets": list(self.targets),
                "workloads": list(self.workloads), "artifacts": list(self.artifacts),
                "pending_requirements": list(self.pending_requirements), "execution_status": self.execution_status,
                "release_ready": self.release_ready, "compatibility": dict(self.compatibility)}

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> "VerificationPlan":
        selections = tuple(ContractSelection(str(item.get("id", "")), bool(item.get("required", True)),
                                             str(item.get("selection_reason", "")), tuple(item.get("suite_groups", ())))
                           for item in value.get("contracts", []))
        return cls(int(value.get("schema_version", 0)), str(value.get("plan_id", "")),
                   dict(value.get("source", {})), tuple(value.get("change_scope", ())),
                   str(value.get("delivery_intent", "")), str(value.get("verification_level", "")),
                   str(value.get("execution_mode", "")), selections, tuple(value.get("targets", ())),
                   tuple(value.get("workloads", ())), tuple(value.get("artifacts", ())),
                   tuple(value.get("pending_requirements", ())), str(value.get("execution_status", "planned")),
                   bool(value.get("release_ready", False)), dict(value.get("compatibility", {})))


@dataclass(frozen=True)
class EvidenceReceipt:
    contract_id: str
    delivery_intent: str
    target: str
    source_commit: str
    producer_manifest: str
    executor: str
    cases: Mapping[str, str]
    host: Mapping[str, Any]
    status: str
    conclusion: str = ""
    schema_version: int = SCHEMA_VERSION
    command: Tuple[str, ...] = ()
    input_digest: str = ""
    artifact_lineage: Mapping[str, Any] = field(default_factory=dict)
    workload_id: str = ""
    execution_mode: str = ""

    def __post_init__(self) -> None:
        if self.schema_version != SCHEMA_VERSION:
            raise ValueError("new receipts must use semantic schema version 2")
        _enum(self.delivery_intent, DELIVERY_INTENTS, "delivery_intent")
        _enum(self.status, RESULT_STATUSES, "status")
        if self.execution_mode and self.execution_mode not in EXECUTION_MODES:
            raise ValueError("invalid execution mode")
        if not self.contract_id or not self.target:
            raise ValueError("receipt contract_id and target are required")

    def to_dict(self) -> dict[str, Any]:
        return {"schema_version": self.schema_version, "contract_id": self.contract_id,
                "delivery_intent": self.delivery_intent, "target": self.target,
                "source_commit": self.source_commit, "producer_manifest": self.producer_manifest,
                "executor": self.executor, "cases": dict(self.cases), "host": dict(self.host),
                "status": self.status, "conclusion": self.conclusion, "command": list(self.command),
                "input_digest": self.input_digest, "artifact_lineage": dict(self.artifact_lineage),
                "workload_id": self.workload_id, "execution_mode": self.execution_mode}


def receipt_from_dict(value: Mapping[str, Any]) -> EvidenceReceipt:
    raw_command = value.get("command", ())
    command = ((str(raw_command),) if isinstance(raw_command, str) else
               tuple(str(item) for item in (raw_command or ())))
    raw_lineage = value.get("artifact_lineage", {})
    lineage = dict(raw_lineage) if isinstance(raw_lineage, Mapping) else {}
    raw_host = value.get("host", {})
    host = dict(raw_host) if isinstance(raw_host, Mapping) else {}
    return EvidenceReceipt(contract_id=str(value.get("contract_id", "")),
                           delivery_intent=str(value.get("delivery_intent", "")),
                           target=str(value.get("target", "")), source_commit=str(value.get("source_commit", "")),
                           producer_manifest=str(value.get("producer_manifest", "")),
                           executor=str(value.get("executor", "")), cases=dict(value.get("cases", {})),
                           host=host, status=str(value.get("status", "")),
                           conclusion=str(value.get("conclusion", "")),
                           schema_version=int(value.get("schema_version", 0)),
                           command=command,
                           input_digest=str(value.get("input_digest", "")),
                           artifact_lineage=lineage,
                           workload_id=str(value.get("workload_id", "")),
                           execution_mode=str(value.get("execution_mode", "")))
