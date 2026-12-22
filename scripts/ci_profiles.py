#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Semantic workload profile adapter.

Historical profile strings are accepted at this edge only.  Internal callers
should use the workload ids returned from the catalog.
"""

from verification_catalog import load_workloads


ALIASES = {"fast": "feedback_short", "cross": "integration_standard", "full": "qualification_standard",
           "qualification": "qualification_standard", "functional-full": "qualification_standard"}


def workload_id(value: str) -> str:
    value = ALIASES.get(value, value)
    if value not in load_workloads():
        raise ValueError("unknown workload: " + value)
    return value


def workload(value: str):
    return load_workloads()[workload_id(value)]
