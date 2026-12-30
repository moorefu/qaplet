#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check Runtime version declarations in a checkout. No build, execution or admission."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import capabilities
from version import check_tag, check_version
from workflow_support import git_read, parse_evidence_json

ROOT = Path(__file__).resolve().parents[1]


class ReleaseInput(argparse.Action):
    """Each declared identity must have a single value."""

    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            parser.error(f"Duplicate release input: {option_string}")
        setattr(namespace, self.dest, values)


def check_request(version, commit, tag=None, *, ref="", sha=""):
    """Validate the selected source before acquiring any provider archives."""
    check_version(version)
    if (git_read(ROOT, "rev-parse", "HEAD").decode().strip() != commit
            or git_read(ROOT, "show", "HEAD:VERSION") != (ROOT / "VERSION").read_bytes()):
        raise ValueError("VERSION or checkout differs from selected commit")
    if tag is not None:
        check_tag(tag)
    if ref.startswith("refs/tags/"):
        check_tag(ref.removeprefix("refs/tags/"))
        if sha != commit:
            raise ValueError("Tag ref differs from selected commit")


def check_source():
    raw = (ROOT / "compat/matrix.json").read_bytes()
    matrix = parse_evidence_json(raw)
    # The official check includes both the embedded JSON (with its matrix digest)
    # and the version header used by the CLI and node:process.
    capabilities.generate(check=True)
    version = check_version(matrix["identity"]["version"])

    import sdk
    abi = sdk.RUNTIME_METADATA["abi_version"]
    header = (ROOT / "include/qaplet.h").read_text(encoding="utf-8")
    if (type(abi) is not int or abi != 1 or sdk.M2_RUNTIME_METADATA["abi_version"] != abi
            or re.findall(r"^#define QAPLET_ABI_VERSION (\d+)u$", header, re.MULTILINE) != [str(abi)]):
        raise ValueError("Embed SDK ABI differs from the public header or ABI 1")
    if sdk.PACKAGE_VERSION != version:
        raise ValueError("SDK manifest version differs from the capability matrix")
    line = f"qaplet {version} (Embed SDK ABI {abi})\n"
    cases = [case for case in sdk.CLI_CASES if case[0] == "version" or case[1] == ["--version"]]
    if cases != [("version", ["--version"], 0, line, "")] or type(cases[0][2]) is not int:
        raise ValueError("CLI version contract differs from the capability matrix")
    return dict(version=version, sdk_manifest_version=sdk.PACKAGE_VERSION, sdk_abi=abi,
                cli_version_contract=line, matrix_sha256=hashlib.sha256(raw).hexdigest())


def check_sbom(directory, facts, refs):
    version, abi = facts["version"], facts["sdk_abi"]
    sbom = parse_evidence_json((directory / "SBOM.json").read_bytes())
    component = sbom["metadata"]["component"]
    if component["version"] != version:
        raise ValueError("SBOM version differs from the capability matrix")
    sources_raw = (directory / "SOURCES.json").read_bytes()
    for name, value in (("qaplet:sdk_abi", str(abi)), ("qaplet:matrix_sha256", facts["matrix_sha256"]),
                        ("qaplet:sources_sha256", hashlib.sha256(sources_raw).hexdigest())):
        if [p["value"] for p in component["properties"] if p["name"] == name] != [value]:
            raise ValueError("SBOM property differs from the release inputs: " + name)
    sources = parse_evidence_json(sources_raw)
    if (sources["version"] != version or type(sources["sdk_abi"]) is not int or sources["sdk_abi"] != abi
            or sources["files"]["compat/matrix.json"]["sha256"] != facts["matrix_sha256"]):
        raise ValueError("Source inventory differs from the capability matrix")
    for ref in refs:
        selected = [c for c in sbom["components"] if c["bom-ref"] == ref]
        if len(selected) != 1 or selected[0]["version"] != version:
            raise ValueError("Missing, duplicate or inconsistent SBOM component: " + ref)
        if ref == "sdk" and [p["value"] for p in selected[0]["properties"]
                             if p["name"] == "qaplet:sdk_abi"] != [str(abi)]:
            raise ValueError("SBOM SDK component ABI differs from the public header")
    return sbom, sources


def check_documents(directory, facts):
    check_sbom(directory, facts, ("cli", "sdk", "lib-x86_64", "lib-aarch64", "examples"))
    version, abi = facts["version"], facts["sdk_abi"]
    notes = (directory / "RELEASE-NOTES.md").read_text(encoding="utf-8")
    if (not notes.startswith(f"# Qaplet v{version} · Runtime Preview\n")
            or f"`{facts['cli_version_contract'].rstrip()}`" not in notes
            or re.findall(r"ABI ([0-9]+)", notes) != [str(abi), str(abi)]
            or sorted(re.findall(r"qaplet-[^\s`]+\.zip", notes)) !=
               [f"qaplet-examples-{version}.zip"] * 2 + [f"qaplet-sdk-{version}.zip"]):
        raise ValueError("Release notes differ from the selected version or ABI")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--alpha", action="store_true", help="Also require the R1-04 target version")
    parser.add_argument("--version", action=ReleaseInput, help="Exact bare VERSION for a release rehearsal")
    parser.add_argument("--commit", action=ReleaseInput, help="Exact commit checked out for the rehearsal")
    parser.add_argument("--tag", action=ReleaseInput, help="Optional proposed v-prefixed tag")
    args = parser.parse_args()
    report = dict(scope="runtime-version-source", status="fail", preview_ready=False, release_ready=False)
    try:
        if any(value is not None for value in (args.version, args.commit, args.tag)):
            import os
            check_request(args.version, args.commit, args.tag, ref=os.getenv("GITHUB_REF", ""),
                          sha=os.getenv("GITHUB_SHA", ""))
        report.update(check_source())
        if args.alpha:
            from release_alpha import TARGET
            if report["version"] != TARGET:
                raise ValueError(f"Expected Alpha version {TARGET}, got {report['version']}")
            check_documents(ROOT / "docs/releases" / ("v" + TARGET), report)
        report["status"] = "pass"
    except (OSError, ValueError, KeyError, TypeError) as error:
        report["reason"] = str(error)
    print(json.dumps(report, sort_keys=True))
    return int(report["status"] != "pass")


if __name__ == "__main__":
    raise SystemExit(main())
