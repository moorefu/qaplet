# SPDX-License-Identifier: MIT
"""Resolve reusable local product inputs without guessing a source archive's origin."""
import os
from pathlib import Path

from version import product_version
from workflow_support import workspace


def build_cache(root):
    root = root.resolve()
    if os.path.lexists(root / ".git"):
        return Path(workspace(root)["cache_root"])
    if os.environ.get("GITHUB_ACTIONS") == "true":
        raise ValueError("CI product builds require a checkout")
    product_version(root)
    cache = root / ".cache"
    if cache.is_symlink() or cache.resolve() != cache:
        raise ValueError("Source archive .cache must be a physical directory under the source root")
    return cache
