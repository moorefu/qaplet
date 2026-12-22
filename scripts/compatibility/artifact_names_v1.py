#!/usr/bin/env python3
"""Map historical artifact names to stage-free artifact kinds on read only."""

HISTORICAL_ARTIFACTS = {
    "m0-build": "portable_supply",
    "m1-sdk-build": "native_consumer",
    "m2-probes-build": "native_consumer",
    "m3-ubuntu-supply": "portable_supply",
    "m3-ubuntu-sdk": "native_consumer",
    "m3-ubuntu-c-supply": "native_consumer",
}


def artifact_kind(name: str) -> str | None:
    for prefix, kind in HISTORICAL_ARTIFACTS.items():
        if name == prefix or name.startswith(prefix + "-"):
            return kind
    return None
