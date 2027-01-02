# SPDX-License-Identifier: MIT
"""Documentation inputs shared by the Git planner and Markdown contracts."""
import re

ROADMAP = "docs/plans/qaplet-release-roadmap.md"
SKILL_REFERENCES = {
    "design-principles": ("AGENTS.md", "docs/architecture.md", "docs/adr/0014-embedded-builtins.md"),
    "project-goals": ("VERSION", ROADMAP, "scripts/catalog/contracts.json"),
    "empirical-research": ("AGENTS.md", "docs/development.md", "docs/agents/review.md"),
}
SKILLS = {f".agents/skills/{name}/SKILL.md": name for name in SKILL_REFERENCES}

# These paths have no independent exemption in a mixed product change.
STANDALONE_DOCS = {
    *SKILLS, "docs/architecture.md", "docs/development.md",
    "docs/development/ci.md", "docs/development/ci-history.md",
    "docs/development/ci-workflows.md", "docs/development/m44-matrix.md",
    "docs/development/tag-routing.md", "docs/plans/qaplet-release-history.md",
}


def documentation(path, *, mixed=False):
    """A path candidate only. Release policy needs a two-sided Git comparison."""
    if path in STANDALONE_DOCS:
        return not mixed
    if path.rsplit("/", 1)[-1].casefold() == "skill.md":
        return False
    if re.fullmatch(r"README\.(?:js|py|sh|rb|ts|rs|go|ps)\.md", path, re.I):
        return False
    if path == "docs/adr/0025-application-modes.md":  # scripts/app_mode_kit.py ships its bytes.
        return False
    if re.search(r"(?:^|[./_-])(?:licen[cs](?:es?|ing)|copyright|copying|notices?|third.party|sbom|security|sdk|"
                 r"contracts?|manifests?|releases?|recipes?|build|abi|attestations?|executable)(?:[./_-]|$)", path, re.I):
        return False
    return (path in {"README.md", "CHANGELOG.md", "docs/INDEX.md", "GLOSSARY.md", "AGENTS.md"} or
            re.fullmatch(r"README\.[a-z]{2}(?:-[A-Za-z0-9]{2,8})*\.md", path) is not None or
            re.fullmatch(r"\.scratch/[^/]+/(?:README|map)\.md", path) is not None or
            re.fullmatch(r"docs/(?:guides|notes|tutorials|adr)/(?:[\w-]+/)*[\w-]+\.md", path) is not None)


def complete_delta(base, deleted):
    """Path-only models, unresolved Git ranges and unsafe transitions cannot authorize Docs."""
    return bool(isinstance(base, str) and re.fullmatch("[0-9a-f]{40}", base)
                and base != "0" * 40 and deleted == [])


def sensitive_paths(paths, *, narrative, complete):
    """Exempt the additional paths only for a complete, wholly descriptive change."""
    candidates = [p for p in paths if not (p == ROADMAP and narrative)]
    if complete and all(documentation(p) for p in candidates):
        return []
    return [p for p in candidates if not documentation(p, mixed=True)]
