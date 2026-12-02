# SPDX-License-Identifier: MIT
"""Replay selected actual ARM64 64 KiB SDK terminal and paired POSIX app originals."""

import base64
from pathlib import Path
import subprocess
from types import SimpleNamespace

from core_gate import digest, interval, require, same, unique
from evidence import read_json
from evidence_m3_actual64k import LaneOriginals, hosted_supplier, original_path, read_lanes, transport_originals
from evidence_m3_actual64k_public import original_root
from evidence_m3_native_provider import checked_identity, selected_file
from evidence_store import physical
from foundation import ROOT
import m3_guest_node as guest_node
import m3_guest_node_platform as platform
import node_oracle
import npm_inputs
from workflow_support import normalized_evidence_path


LANES = {"tty": "sdk", "platform-product": "product", "platform-oracle": "oracle"}
REPORTS = ("python_report", "npm_report", "oracle_libraries")
CACHES = ("oracle_cache", "npm_cache", "python_cache", "oracle_library_cache", "guest_input_cache")
ORACLE_RECEIPT = "out/m3-ci/oracle/acquisition.json"
R52_SOURCE = "e0791fc69dedf1f173ed6804a6756c9c09a79b09"
# R52 reran the paired guests with only these guest-observer changes after the first
# captures failed to import the hosted observer. The SDK/CLI and locked inputs did not change.
R52_OBSERVER = {
    "test-tools/commander_acceptance.py": ("aba1cd8544afb7c76925703f84affd14e428ff423697ab601f1521897b8c6f66", 22251),
    "test-tools/node_oracle.py": ("d9e52eb7c84ade5bef424fc92ff4c9747378955350d00be761a8b439e6743110", 55377),
    "test-tools/m3-guest-node-platform.py": ("1968b1fa5899122a111bc89bf9ea072d09b1d9f8efac9aaed2fdebdb3751fbd1", 4077),
}


def selected_directory(value, base):
    if isinstance(value, Path):
        value = value.as_posix()
    normalized = normalized_evidence_path(value)
    require(value.replace("\\", "/") == normalized and not normalized.startswith("//"),
            "Expected a physical local evidence directory")
    raw = Path(normalized)
    require((not raw.drive or raw.is_absolute()) and
            all(":" not in part and not part.endswith((".", " ")) for part in raw.parts if part != raw.anchor),
            "Expected a physical local evidence directory")
    requested = base / raw
    path = physical(requested)
    require(path.parts == requested.absolute().parts and path.is_dir(), "Expected a physical selected evidence directory")
    return path


def bind_file(evidence, reference, path, expected):
    evidence.bind(reference, path, expected)
    evidence.read(reference)
    return evidence.resolve(reference["path"])


def frozen_file(product_source, current):
    return selected_file((product_source / current.relative_to(ROOT)).as_posix(), product_source)


def verify_signed_node(args, evidence, product_source, oracle_root, acquisition_ref, provider, lock):
    acquisition = checked_identity(args.oracle_acquisition, acquisition_ref)
    evidence.bind_selected(args.oracle_acquisition, acquisition)
    acquired = evidence.json(acquisition)
    original_oracle = original_root(acquisition_ref, ORACLE_RECEIPT)
    signed = acquired["signature"]
    ci = acquired["ci"]
    require((acquired["schema"], acquired["action"], acquired["status"], ci["commit"], ci["run_id"], ci["run_attempt"]) ==
            ("qaplet.node-oracle.v1", "acquire", "pass", provider["source_commit"], str(provider["run_id"]), str(provider["attempt"])),
            "Signed Node acquisition belongs to a different provider run")
    frozen_lock = frozen_file(product_source, node_oracle.LOCK)
    evidence.bind_selected(frozen_lock)
    evidence.bind(acquired["lock"], frozen_lock,
                  original_oracle / node_oracle.LOCK.relative_to(ROOT).as_posix())
    evidence.read(acquired["lock"])
    cache = original_oracle / ".cache/node-oracle" / lock["version"]
    sums = bind_file(evidence, acquired["checksums"], args.oracle_cache / "SHASUMS256.txt", cache / "SHASUMS256.txt")
    signature = bind_file(evidence, signed["original"], args.oracle_cache / "SHASUMS256.txt.sig", cache / "SHASUMS256.txt.sig")
    key = signed["keyring"]
    key_path = (Path(ORACLE_RECEIPT).parent / "release-key.gpg").as_posix()
    keyring = bind_file(evidence, key, oracle_root / key_path, original_oracle / key_path)
    command = signed["command"]
    interval(command)
    require(signed["obtained"] is True and signed["verification"] == "verified" and
            command["timed_out"] is False and command["exit_code"] == 0 and
            command["argv"] == ["gpgv", "--status-fd=1", "--keyring", key["path"], signed["original"]["path"],
                                acquired["checksums"]["path"]] and
            set(command["logs"]) == {"stdout", "stderr"}, "Original Node signature command did not complete")
    for stream, record in command["logs"].items():
        name = (Path(ORACLE_RECEIPT).parent / "acquisition-raw" / ("signature." + stream + ".log")).as_posix()
        require(command[stream + "_log"] == record["path"], "Node signature log path differs")
        bind_file(evidence, record, oracle_root / name, original_oracle / name)
    actual = subprocess.run(["gpgv", "--status-fd=1", "--keyring", str(keyring), str(signature), str(sums)],
                            capture_output=True, text=True, encoding="utf-8", timeout=30)
    recorded = evidence.read(command["logs"]["stdout"]).decode("utf-8")
    signers = node_oracle.signing_fingerprints(actual.stdout)
    require(actual.returncode == 0 and signers and signers == node_oracle.signing_fingerprints(recorded) ==
            signed["signing_fingerprints"] and set(signers) <= set(lock["signature_primary_fingerprints"]),
            "Original Node checksums must verify under a locked signing identity")
    entry = lock["targets"][guest_node.ORACLE_TARGET]
    require(acquired["checksums"]["source"] == lock["checksums_source"] and
            signed["source"] == lock["source"] + "SHASUMS256.txt.sig" and
            node_oracle.checksum_records(sums).get(entry["archive"]) == entry["sha256"],
            "Signed checksums do not bind the locked ARM64 Node archive")
    for path in (args.oracle_cache / entry["archive"], args.oracle_cache / "executables" /
                 guest_node.ORACLE_TARGET / Path(entry["binary"]).name):
        evidence.bind_selected(selected_file(path.as_posix(), args.oracle_cache))


def bind_locked_inputs(args, evidence, product_source, source):
    for path in (guest_node.ORACLE_LIBRARY_LOCK, platform.PYTHON_LOCK, npm_inputs.LOCK, ROOT / "guests/arm64.lock.json"):
        evidence.bind_selected(frozen_file(product_source, path))
    python = evidence.json(evidence.reference(args.python_report))
    libs = evidence.json(evidence.reference(args.oracle_libraries))
    for reference in (*[row["archive"] for row in libs["packages"].values()], *libs["members"]):
        path = original_path(reference)
        cache = args.guest_input_cache if path.parent.name == "inputs" else args.oracle_library_cache
        evidence.bind(reference, cache / path.name)
    for metadata in (libs["metadata"], *python["metadata"]):
        for name in ("release", "index"):
            reference = metadata[name]
            evidence.bind(reference, args.guest_input_cache / original_path(reference).name)
    for reference in (*python["packages"], python["bundle"]):
        evidence.bind(reference, args.python_cache / original_path(reference).name)
    python_source = python["source"]
    evidence.bind(python_source, args.python_report.parent / original_path(python_source).name)
    args.ubuntu_keyring = selected_file(platform.UBUNTU_KEYRING.as_posix(), product_source)
    evidence.bind_selected(args.ubuntu_keyring)
    npm = evidence.json(evidence.reference(args.npm_report))
    require(npm["source_commit"] == source, "npm materialization belongs to a different product source")
    npm_recipe = frozen_file(product_source, ROOT / "scripts/npm_inputs.py")
    require(guest_node.checked(npm_recipe)["sha256"] == npm["recipe"]["sha256"],
            "npm materialization used a different recipe")
    invocation = npm["invocation"]
    materialized = selected_directory("materialized", args.npm_report.parent)
    require(npm["materialized"] == str(materialized) and
            npm["recipe"]["path"] == invocation["cwd"] + "/scripts/npm_inputs.py" and
            invocation["argv"] == ["scripts/npm_inputs.py", "materialize", "--cache", str(args.npm_cache),
                                   "--output", str(materialized), "--report", str(args.npm_report)],
            "Select npm originals from the retained offline materialization")


def bind_transport_inputs(evidence, lane, original_lane, originals, files, expected_selection,
                          product_source, supply_root, source):
    _, _, manifest, guest = originals
    expected = unique(files, "guest_path")
    declared = unique(manifest["files"], "guest_path")
    require(declared == unique(guest["files"], "guest_path") and declared.keys() == expected.keys(),
            "Manifest and guest platform payload originals differ")
    original_supply = original_root(manifest["supplier"], "sdk/build.json")
    local = Path(originals[0]["path"]).parent
    side = LANES[lane]
    overlays = R52_OBSERVER if source == R52_SOURCE and side != "sdk" else {}
    for name, reference in expected.items():
        path = Path(reference["path"])
        destination = name.removeprefix("/payload/")
        if name == platform.APPS:
            evidence.bind(declared[name], local / "apps.tar.gz", original_lane / "apps.tar.gz")
        elif path.is_relative_to(supply_root):
            evidence.bind(declared[name], path, original_supply / path.relative_to(supply_root).as_posix())
        elif name == "/payload/oracle-node":
            evidence.bind(declared[name], path, original_path(reference))
        elif path.is_relative_to(product_source / "tests/fixtures") or path.is_relative_to(product_source / "scripts"):
            retained = local / "inputs" / destination
            if destination in overlays:
                digest, size = overlays[destination]
                reference.update(sha256=digest, size_bytes=size)
            require(same(declared[name], reference), "Guest observer or fixture differs from its frozen source: " + name)
            evidence.bind(declared[name], retained, original_lane / "inputs" / destination)
        else:
            candidate = evidence.resolve(declared[name]["path"])
            locked = evidence.resolve(reference["path"]) if reference["path"] in evidence.allowed else path
            require(candidate == locked,
                    "Guest platform input differs from its locked original: " + name)
    for name, reference in expected_selection.items():
        if isinstance(reference, dict):
            path = Path(reference["path"])
            original = (original_supply / path.relative_to(supply_root).as_posix() if path.is_relative_to(supply_root)
                        else original_path(manifest[name]))
            evidence.bind(manifest[name], path, original)
    return files


def verify_terminal_capture(terminal, evidence, flags):
    catalog = unique(platform.commands(flags, "sdk"))
    guest = terminal["product_guest"]
    for name, reference in terminal["cases"].items():
        capture = evidence.json(reference)
        body = capture["observation"]
        case_id = "m3-sdk-terminal-" + name
        require((capture["domain"], capture["case"], capture["side"], body["argv"]) ==
                ("terminal-host", name, "product", catalog[case_id]["argv"][4:]),
                "SDK TTY observer ran a different Host invocation")
        host, cleanup = body["host"], body["cleanup"]
        require((host["os"], host["execution_arch"], host["page_size"], host["kernel"]) ==
                ("Linux", "aarch64", 65536, guest["kernel"]) and body["exit_code"] == 0 and
                cleanup["supervisor_killed"] is False and cleanup["terminal_restored"] is True and
                cleanup["borrower_usable"] is True, "SDK TTY Host did not finish and restore the actual guest terminal")
        transcript = base64.b64decode(body["raw"]["terminal.log"], validate=True)
        require(transcript and same(body["transcript"], {"sha256": digest(transcript), "size_bytes": len(transcript)}),
                "SDK TTY transcript differs from its raw bytes")


def verify_platform(selection, base, *, supply_root, product_source, supply_refs, handoff, provider, toolchain_archive,
                    oracle_root, selected_reports=None):
    """Replay the three lane pairs and explicit sidecars entirely offline.

    The caller supplies a frozen Git checkout and already-authenticated provider
    stages. `supply_refs` binds the handoff and original signed Node acquisition.
    Each lane selects a manifest and guest report. Inputs select receipts by
    SHA-256 and size and name the original cache directories.
    """
    require(isinstance(selection, dict) and set(selection) == {"lanes", "inputs"},
            "Select actual ARM64 platform lanes and locked inputs")
    originals = read_lanes(selection["lanes"], base, LANES, "SDK TTY, platform product, and platform Oracle",
                          selected_reports=selected_reports)
    inputs = selection["inputs"]
    require(isinstance(inputs, dict) and set(inputs) == {*REPORTS, *CACHES}, "Select all locked platform inputs explicitly")
    args, bindings = hosted_supplier(supply_root, product_source, supply_refs, handoff, provider, toolchain_archive)
    supply_root = args.hosted_lineage.parent
    oracle_root = selected_directory(oracle_root, base)
    args.oracle_acquisition = selected_file(ORACLE_RECEIPT, oracle_root)
    args.tty_host = selected_file("tty-c/build.json", supply_root)
    evidence = LaneOriginals(base)
    for name in REPORTS:
        path = selected_file(inputs[name]["path"], base)
        bindings[name] = checked_identity(path, inputs[name])
        evidence.bind_selected(path, bindings[name])
        setattr(args, name, path)
    for name in CACHES:
        setattr(args, name, selected_directory(inputs[name], base))
    source = handoff["source"]
    evidence.bind_selected(args.supplier)
    bind_locked_inputs(args, evidence, product_source, source)
    lock = read_json(frozen_file(product_source, node_oracle.LOCK))
    verify_signed_node(args, evidence, product_source, oracle_root, supply_refs["oracle_acquisition"], provider, lock)

    paths, lanes, original_lanes = {}, {}, set()
    for lane, pair in originals.items():
        manifest_ref, guest_ref, _, guest = pair
        catalog = platform.commands(lock["flags"], LANES[lane])
        manifest_path = Path(manifest_ref["path"])
        _, original_lane = transport_originals(product_source, pair, set(unique(catalog)), evidence=evidence)
        require(original_lane not in original_lanes, "Duplicate original guest lane")
        original_lanes.add(original_lane)
        bundle = selected_file("apps.tar.gz", manifest_path.parent)
        paths[manifest_path] = (lane, original_lane, bundle)
        lanes[lane] = {"manifest": manifest_ref, "guest_report": guest_ref, "report_id": guest["report_id"],
                       "cleanup": guest["cleanup"], "qemu": guest["qemu"]}

    def bind(manifest, files, expected):
        lane, original_lane, _ = paths[manifest]
        return bind_transport_inputs(evidence, lane, original_lane, originals[lane], files, expected,
                                     product_source, supply_root, source)

    terminal, paired = {}, {}
    for lane, side, result in (("tty", "sdk", terminal), ("platform-product", "product", paired)):
        capture = lanes[lane]
        manifest = Path(capture["manifest"]["path"])
        lane_args = SimpleNamespace(**vars(args))
        lane_args.manifest, lane_args.guest_report, lane_args.side = manifest, Path(capture["guest_report"]["path"]), side
        if side == "product":
            lane_args.hosted_lineage = None
            oracle = lanes["platform-oracle"]
            lane_args.oracle_manifest = Path(oracle["manifest"]["path"])
            lane_args.oracle_guest_report = Path(oracle["guest_report"]["path"])
        platform.replay(lane_args, paths[manifest][2], evidence, result, bind_transport=bind)
    verify_terminal_capture(terminal, evidence, lock["flags"])
    return {"scope": "actual-arm64-64k-terminal-platform", "status": "pass", "evidence_verified": True,
            "execution_mode": "emulated-system", "native_arm64_slot": False,
            "source": source, "recipe": handoff["recipe"], "sdk": handoff["sdk"], "provider": provider, "supply": bindings,
            "terminal": terminal, "platform": paired, "lanes": lanes,
            "paired_observer_overlays": R52_OBSERVER if source == R52_SOURCE else {},
            "evidence_index": list(evidence.index.values())}
