#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Emit or check SHA256SUMS for three originals from a pinned local Alpha supply."""
import argparse
import json
from pathlib import Path, PureWindowsPath
import sys

from evidence_m3_native_provider import checked_identity, positive, require, selected_file
import input_lock
from release_alpha import TARGET
import sdk
from workflow_support import parse_evidence_json

ORIGINALS = (("cli", "qaplet.com"), ("sdk_archive", "qaplet-sdk.zip"), ("loader", "ape-aarch64.elf"))


def verify_rehearsal(directory, supplier, gate, selected, supply_sha):
    """Read back the on-disk inventory against the three original files and public ABI."""
    record = parse_evidence_json((directory / "manifest.json").read_bytes())
    if record["manifest_sha256"] != input_lock.sha(json.dumps(
            {key: value for key, value in record.items() if key != "manifest_sha256"},
            sort_keys=True, separators=(",", ":")).encode()):
        raise ValueError("Rehearsal inventory digest differs")
    package = parse_evidence_json((supplier / "artifacts/sdk/manifest.json").read_bytes())
    require(record["artifact_kind"] == "rehearsal" and record["release_ready"] is False
            and record["source"] == gate["source"] and record["originals"] == selected
            and record["plan_id"] == gate["plan_id"] and record["supply_sha256"] == supply_sha
            and record["gate_sha256"] == input_lock.sha(json.dumps(gate, sort_keys=True, separators=(",", ":")).encode())
            and record["version"] == package["version"] == sdk.PACKAGE_VERSION
            and type(record["sdk_abi"]) is int and record["sdk_abi"] == package["abi_version"] == sdk.RUNTIME_METADATA["abi_version"]
            and set(record["files"]) == {name for _, name in ORIGINALS}, "Wrong rehearsal identity or ABI")
    lines = []
    for _, name in ORIGINALS:
        actual = checked_identity(supplier / "artifacts" / name, record["files"][name])
        lines.append(f"{actual['sha256']}  {name}\n")
    require((directory / "SHA256SUMS").read_bytes() == "".join(lines).encode("ascii"),
            "Rehearsal checksums differ from originals")


def read_supply(report, digest, source_commit):
    input_lock.exact_hash(source_commit, 40)
    input_lock.exact_hash(digest)
    raw = selected_file(report, Path.cwd()).read_bytes()
    require(input_lock.sha(raw) == digest, "Alpha supply report SHA-256 differs from selection")
    supply = parse_evidence_json(raw)
    require(isinstance(supply, dict) and supply["scope"] == "alpha-sdk-supply"
            and supply["status"] == supply["supply_status"] == "pass"
            and supply["preview_ready"] is False and supply["release_ready"] is False
            and supply["signed_attestation"] is False, "Expected a successful internal Alpha supply check")
    ci = supply["producer_ci"]
    require(supply["source_commit"] == source_commit and (ci is None or ci["commit"] == source_commit),
            "Alpha supply commit differs from selection")

    # The report pin binds the original producer and evaluator, which may predate this checkout.
    for key in ("build_sha256", "recipe_sha256", "build_recipe_sha256"):
        input_lock.exact_hash(supply[key])
    evaluator = supply["evaluator"]
    input_lock.exact_hash(evaluator["sha256"])
    require(positive(evaluator["size_bytes"]) and PureWindowsPath(evaluator["path"]).name == "release_alpha.py",
            "Unexpected Alpha supply evaluator")
    locked = input_lock.consume_identity(supply, {})
    require(not locked.validation, "Expected pinned Alpha inputs")
    require(supply["libc_source"] == locked.component("cosmocc")["libc_source"]["status"],
            "Alpha libc source claim differs from the pinned toolchain")
    # The locked recipe establishes required inputs, not the producer's actual depfiles.
    require(supply["producer_depfiles"] == "unproven"
            and supply["required_helper_inputs"]["basis"] == "locked-recipe-depfiles",
            "Unexpected Alpha depfile evidence claim")
    runtime = sdk.runtime_identity()
    abi = sdk.RUNTIME_METADATA["abi_version"]
    require(supply["version"] == supply["target_version"] == runtime["version"] == TARGET
            and supply["matrix_sha256"] == runtime["matrix_sha256"]
            and type(supply["sdk_abi"]) is int and supply["sdk_abi"] == abi
            and supply["cli_version_contract"] == f"qaplet {TARGET} (Embed SDK ABI {abi})\n"
            and supply["cli"] == supply["executables"]["qaplet"], "Inconsistent Alpha Runtime or SDK identity")
    return supply


def checksums(args):
    supply = read_supply(args.supply_report, args.supply_sha256, args.source_commit)
    paths = {role: selected_file(getattr(args, role), Path.cwd(), basename=name) for role, name in ORIGINALS}
    require(len({path.parent for path in paths.values()}) == 1, "Select the three originals from one directory")
    lines = []
    for role, path in paths.items():
        expected = supply[role]
        require(isinstance(expected, dict) and set(expected) == {"sha256", "size_bytes"},
                "Invalid Alpha file identity: " + path.name)
        actual = checked_identity(path, expected)
        lines.append(f"{actual['sha256']}  {path.name}\n")
    return "".join(lines).encode("ascii")


class Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest) is not None:
            raise argparse.ArgumentError(self, "select exactly once")
        setattr(namespace, self.dest, values)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source-commit", action=Once, required=True, help="Full selected product commit")
    parser.add_argument("--supply-report", action=Once, required=True, help="Original successful release_alpha.py JSON")
    parser.add_argument("--supply-sha256", action=Once, required=True, help="Independently retained report SHA-256")
    for role, name in ORIGINALS:
        parser.add_argument(role, metavar=name)
    parser.add_argument("--check", action=Once, metavar="SHA256SUMS", help="Verify an existing manifest")
    args = parser.parse_args()
    try:
        expected = checksums(args)
        if args.check is None:
            sys.stdout.buffer.write(expected)
        else:
            # Never interpret names from the supplied manifest as paths.
            manifest = selected_file(args.check, Path.cwd(), basename="SHA256SUMS")
            with manifest.open("rb") as stream:
                require(stream.read(len(expected) + 1) == expected, "SHA256SUMS differs from selected originals")
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        print(f"Checksum verification failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
