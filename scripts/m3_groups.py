#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compatibility view of native contract groups backed by the catalog.

The old lane lists remain in ``m3_ci.py`` for historical replay.  New matrix
selection calls this module and receives only contracts applicable to a target.
"""

from __future__ import annotations

from verification_catalog import load_contracts, load_policies, load_targets


def target_lanes(target: str, intent: str = "integration") -> list[str]:
    contracts = load_contracts()
    selected = []
    for contract in contracts.values():
        if contract.applicability(target) is None:
            continue
        if intent in {"developer_feedback", "integration"} and contract.test_family in {"compatibility_contracts", "release_contracts"}:
            continue
        selected.append(contract.id)
    return selected


def native_matrix(intent: str = "integration") -> list[dict[str, str]]:
    policies = load_policies()
    target_ids = {"developer_feedback": policies["ordinary_push_targets"],
                  "integration": policies["integration_targets"],
                  "qualification": policies["qualification_targets"]}.get(intent)
    if target_ids is None:
        raise ValueError("unknown delivery intent: " + intent)
    targets = load_targets()
    runners = {"linux-x64": "ubuntu-24.04", "win-x64": "windows-2022", "darwin-x64": "macos-15-intel",
               "darwin-arm64": "macos-15", "linux-arm64": "ubuntu-24.04-arm"}
    return [{"target": target, "runner": runners[target], "contracts": ",".join(target_lanes(target, intent))}
            for target in target_ids if target in targets]


__all__ = ["target_lanes", "native_matrix"]
