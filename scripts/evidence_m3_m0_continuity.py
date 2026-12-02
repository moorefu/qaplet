#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Join a GitHub M0 Full Core original to its authenticated M3 product source."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import zipfile

import core_gate
from ci_evidence import members
from ci_identity import validate_ci_identity
from core_gate import require
from evidence_m3_native_provider import (
    ROOT, catalogue_rows, checked_identity, freeze_source, positive, selected_file, verify_native_provider,
)
from evidence_store import metadata
from workflow_support import identity, parse_evidence_json

SCOPE = "m3-m0-full-continuity"
MAX_ARCHIVE = 8 * 1024**3


def provider_creation(row):
    reason = "M0 Full provider creation timestamp must include a timezone"
    raw = row.get("created_at")
    require(isinstance(raw, str), reason)
    try:
        created = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        require(created.tzinfo is not None, reason)
        return created.astimezone(timezone.utc), row["id"]
    except (ValueError, OverflowError) as error:
        raise ValueError(reason) from error


def provider_artifact(row, number, name, run, repository):
    endpoint = f"https://api.github.com/repos/{repository}/actions/artifacts/{number}"
    require(row["id"] == number and row["name"] == name, "M0 provider artifact ID/name mismatch: " + name)
    actual = row["workflow_run"]
    require(all(type(actual.get(key)) is type(value) and actual[key] == value for key, value in run.items()),
            "M0 provider run/ref/source mismatch: " + name)
    require(row["expired"] is False and row["url"] == endpoint and row["archive_download_url"] == endpoint + "/zip",
            "Expired M0 provider original or wrong artifact endpoint: " + name)
    digest = row["digest"]
    require(isinstance(digest, str) and digest.startswith("sha256:") and positive(row["size_in_bytes"]),
            "Missing M0 provider archive digest/size: " + name)
    return {"sha256": digest.removeprefix("sha256:"), "size_bytes": row["size_in_bytes"]}


def transport_identities(manifest):
    return [{key: row[key] for key in ("id", "name")} |
            {key: row["archive"][key] for key in ("sha256", "size_bytes")}
            for row in manifest["transports"]]


def original_transports(bundle, selected, run, repository):
    entries = {entry.filename: entry for entry in members(bundle, MAX_ARCHIVE) if not entry.is_dir()}
    require({"manifest.json", "archives/provider-catalog.json"} <= entries.keys(),
            "M0 Full is missing the original manifest or provider catalogue")
    manifest_raw = bundle.read(entries["manifest.json"])
    original = parse_evidence_json(manifest_raw)
    location_fields = {"transports", "path_mappings"}
    fields = original.keys() - location_fields
    require(isinstance(selected, dict) and selected.get("profile") == "full"
            and selected.keys() - location_fields == fields and all(selected[key] == original[key] for key in fields),
            "Replay selection differs from original M0 Full manifest")
    transports = transport_identities(original)
    require(transports and transport_identities(selected) == transports,
            "Replay transport identities differ from original M0 Full manifest")
    core_gate.unique(transports, "name")

    # The full-core job retained its own GitHub artifact API response inside the
    # externally verified Full ZIP. Each inner ZIP must be present there as well.
    catalogue_raw = bundle.read(entries["archives/provider-catalog.json"])
    catalogue = parse_evidence_json(catalogue_raw)
    provider_rows = core_gate.unique(catalogue["artifacts"], "id")
    require(type(catalogue["total_count"]) is int and len(provider_rows) == catalogue["total_count"],
            "Incomplete original M0 provider catalogue")

    for transport in transports:
        number, name = transport["id"], transport["name"]
        require(positive(number) and name.endswith("-" + run["head_sha"]), "M0 transport lacks same product source")
        expected = provider_artifact(provider_rows[number], number, name, run, repository)
        require(core_gate.same(transport, expected), "M0 nested ZIP identity differs from provider catalogue: " + name)
        member = f"archives/{number}.zip"
        entry = entries.get(member)
        require(entry is not None, "M0 Full is missing original ZIP: " + member)
        require(entry.file_size == expected["size_bytes"], "M0 nested ZIP SHA-256/size mismatch: " + name)
        digest = hashlib.sha256()
        with bundle.open(entry) as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        require(digest.hexdigest() == expected["sha256"], "M0 nested ZIP SHA-256/size mismatch: " + name)
    return core_gate.unique(transports, "id"), {
        "manifest": {"member": "manifest.json", "sha256": core_gate.digest(manifest_raw), "size_bytes": len(manifest_raw)},
        "provider_catalog": {"member": "archives/provider-catalog.json", "sha256": core_gate.digest(catalogue_raw),
                             "size_bytes": len(catalogue_raw)},
    }


def replay_originals(input_manifest, selected, transports, run, *, product_source):
    result = core_gate.evaluate(input_manifest, product_source=product_source)
    core = result["core"]
    require(core["status"] == "pass", "M0 Full Core replay failed: " + "; ".join(core["errors"]))
    require(result["selected_inputs"] == selected, "M0 Full replay selection changed during verification")
    index = {}
    for entry in result["evidence_index"]:
        proof = entry["transport"]
        archive = transports.get(proof["artifact_id"]) if proof else None
        require(archive is not None and archive["name"] == proof["artifact_name"]
                and archive["sha256"] == proof["archive_sha256"], "Core evidence lacks an authenticated M0 transport")
        index[entry["original_path"]] = entry

    def execution(reference):
        entry = index[reference["path"] if isinstance(reference, dict) else reference]
        raw = Path(entry["resolved_path"]).read_bytes()
        require(core_gate.digest(raw) == entry["sha256"] and len(raw) == entry["size_bytes"],
                "M0 execution record changed during replay")
        report = parse_evidence_json(raw)
        identities = [report["ci"]]
        if report.get("validation_ci") is not None:
            identities.append(report["validation_ci"])
        for ci in identities:
            validate_ci_identity(ci)
            require(ci["commit"] == run["head_sha"] and str(ci["run_id"]) == str(run["id"]),
                    "M0 execution record differs from authenticated product source/run")
        return entry, report

    # Startup source.commit describes QuickJS. The deep probe source describes
    # the probe file. All three original CI producer records identify Qaplet.
    producers = {}
    for family, reference in selected["producers"].items():
        entry, report = execution(reference)
        require(entry["transport"]["artifact_name"] == "m0-build-" + run["head_sha"],
                "M0 producer does not belong to the authenticated portable build archive")
        if family == "io":
            require(report["source"]["git_commit"] == run["head_sha"],
                    "M0 I/O producer checkout differs from authenticated product source")
        producers[family] = {"artifact_id": entry["transport"]["artifact_id"], "member": entry["transport"]["member"],
                             "sha256": entry["sha256"], "report_id": report["report_id"], "ci": report["ci"]}
    for family in ("startup_reports", "io_reports", "pages64k_reports"):
        for reference in selected[family]:
            execution(reference)
    return {"status": "pass", "case_count": len(core["case_index"]), "targets": [row["target"] for row in core["coverage"]],
            "deep_probe": core["deep_probe"], "offline_status": core["offline"]["status"],
            "transported_evidence_count": len(result["evidence_index"]), "producers": producers}


def verify_m0_continuity(input_manifest, provider_catalog, full_archive, m3_provider, *, product_source):
    """Join M0 Full originals using the in-process result of verify_native_provider."""
    require(m3_provider.get("scope") == "m3-native-provider-originals" and m3_provider.get("status") == "verified",
            "Verified M3 native provider originals required")
    m3 = m3_provider["provider"]
    source, repository = m3["source_commit"], m3["repository"]
    full_name = "m0-full-core-" + source

    catalog_path = selected_file(str(provider_catalog), Path.cwd())
    external, catalogue_identity = catalogue_rows(identity(catalog_path), catalog_path.parent, allow_repeated_names=True)
    matching = [item for item in external.values() if item["name"] == full_name]
    require(matching, "M0 Full provider original must name the same product source as M3")
    row = matching[0] if len(matching) == 1 else max(matching, key=provider_creation)
    actual_run = row["workflow_run"]
    require(positive(actual_run["id"]) and isinstance(actual_run["head_branch"], str) and actual_run["head_branch"],
            "M0 Full provider run/ref required")
    run = {"id": actual_run["id"], "repository_id": m3["repository_id"], "head_repository_id": m3["repository_id"],
           "head_branch": actual_run["head_branch"], "head_sha": source}
    number = row["id"]
    expected = provider_artifact(row, number, full_name, run, repository)
    archive = selected_file(str(full_archive), Path.cwd(), basename=f"{number}-{full_name}.zip")
    before = metadata(archive)
    archive_identity = checked_identity(archive, expected)

    input_manifest = selected_file(str(input_manifest), Path.cwd())
    selected_raw = input_manifest.read_bytes()
    selected = parse_evidence_json(selected_raw)
    with zipfile.ZipFile(archive) as bundle:
        transports, retained = original_transports(bundle, selected, run, repository)
    require(metadata(archive) == before, "M0 Full provider archive changed during verification")

    core = replay_originals(input_manifest, selected, transports, run, product_source=product_source)
    require(input_manifest.read_bytes() == selected_raw, "M0 Full replay selection changed during verification")
    return {"schema_version": 1, "scope": SCOPE, "status": "pass", "product_source": source, "m3_run_id": m3["run_id"],
            "m0_provider": {"repository": repository, "run": run, "id": number, "name": full_name,
                            "archive": archive_identity, "provider_catalog": catalogue_identity,
                            "retained": retained, "nested_archives": list(transports.values())},
            "selection": {"path": str(input_manifest), "sha256": core_gate.digest(selected_raw), "size_bytes": len(selected_raw)},
            "core": core}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--m3-provider-manifest", type=Path, required=True)
    parser.add_argument("--m0-input-manifest", type=Path, required=True)
    parser.add_argument("--m0-provider-catalog", type=Path, required=True)
    parser.add_argument("--m0-full-archive", type=Path, required=True)
    args = parser.parse_args()
    try:
        provider = verify_native_provider(args.m3_provider_manifest, args.repo, args.source_commit)
        with TemporaryDirectory(prefix="qaplet-m0-product-") as output:
            source = freeze_source(args.repo, args.source_commit, Path(output))
            result = verify_m0_continuity(args.m0_input_manifest, args.m0_provider_catalog, args.m0_full_archive, provider,
                                          product_source=source)
    except (OSError, AttributeError, KeyError, TypeError, ValueError, RuntimeError, subprocess.TimeoutExpired,
            zipfile.BadZipFile) as error:
        print(json.dumps({"status": "fail", "scope": SCOPE, "reason": str(error)}))
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
