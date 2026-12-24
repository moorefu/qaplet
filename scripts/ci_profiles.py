# SPDX-License-Identifier: MIT
"""CI v3 scopes. Counts exclude warmup. A plan is never execution evidence."""
VERSION = 3

MANUAL = ("fast", "cross", "full", "functional-full", "integration", "development-full", "qualification")


def workloads(profile):
    if profile == "full":
        return 10, 12  # Archived development profile, distinct from qualification.
    if profile not in ("fast", "integration", "qualification"):
        raise ValueError("Unknown CI workload profile")
    selected = workload(profile)
    return selected.lifecycle_iterations, selected.mixed_iterations


def describe(profile, selected):
    if profile in ("docs", "scoped"):
        return {"policy_version": VERSION, "validation_profile": profile, "scope": profile, "samples": {}}
    lifecycle, mixed = workloads(profile)
    return {"policy_version": VERSION, "validation_profile": profile,
            "scope": "qualification" if profile == "qualification" else "development",
            "samples": {"lifecycle": lifecycle, "mixed": mixed} if selected else {}}


ALIASES = {"integration": "integration_standard", "fast": "feedback_short", "cross": "integration_standard", "full": "qualification_standard",
           "qualification": "qualification_standard", "functional-full": "qualification_standard"}


def workload_id(value: str) -> str:
    value = ALIASES.get(value, value)
    from verification_catalog import load_workloads
    if value not in load_workloads():
        raise ValueError("unknown workload: " + value)
    return value


def workload(value: str):
    from verification_catalog import load_workloads
    return load_workloads()[workload_id(value)]
