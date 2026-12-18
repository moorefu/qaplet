# SPDX-License-Identifier: MIT
"""CI v3 scopes. Counts exclude warmup. A plan is never execution evidence."""
VERSION = 3
SAMPLES = {"fast": (3, 3), "integration": (5, 6), "full": (10, 12), "qualification": (1000, 100)}
MANUAL = ("fast", "cross", "full", "functional-full", "integration", "development-full", "qualification")


def workloads(profile):
    if profile not in SAMPLES:
        raise ValueError("Unknown CI workload profile")
    return SAMPLES[profile]


def describe(profile, selected):
    if profile in ("docs", "scoped"):
        return {"policy_version": VERSION, "validation_profile": profile, "scope": profile, "samples": {}}
    lifecycle, mixed = workloads(profile)
    return {"policy_version": VERSION, "validation_profile": profile,
            "scope": "qualification" if profile == "qualification" else "development",
            "samples": {"lifecycle": lifecycle, "mixed": mixed} if selected else {}}
