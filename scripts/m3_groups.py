#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compatibility view of native contract groups backed by the catalog.

The old lane lists remain in ``m3_ci.py`` for historical replay.  New matrix
selection calls this module and receives only contracts applicable to a target.
"""

from __future__ import annotations

from verification_catalog import load_contracts, load_policies, load_targets
from verification_plan import RUNNERS, _selected_contracts


def target_lanes(target: str, intent: str = "integration") -> list[str]:
    contracts = load_contracts()
    level = {"developer_feedback": "smoke", "integration": "targeted", "qualification": "qualification"}[intent]
    return [item.id for item in _selected_contracts([], intent, level)
            if contracts[item.id].applicability(target) is not None]


def native_matrix(intent: str = "integration") -> list[dict[str, str]]:
    policies = load_policies()
    target_ids = {"developer_feedback": policies["ordinary_push_targets"],
                  "integration": policies["integration_targets"],
                  "qualification": policies["qualification_targets"]}.get(intent)
    if target_ids is None:
        raise ValueError("unknown delivery intent: " + intent)
    targets = load_targets()
    return [{"target": target, "runner": RUNNERS[target], "contracts": ",".join(target_lanes(target, intent))}
            for target in target_ids if target in targets]


__all__ = ["target_lanes", "native_matrix"]
