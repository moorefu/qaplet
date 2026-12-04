# SPDX-License-Identifier: MIT
"""Replay selected actual ARM64 64 KiB public CLI/SDK and public C originals."""

from pathlib import Path
from types import SimpleNamespace

from core_gate import require, unique
from evidence_m3_actual64k import (GUEST_SOURCE, hosted_supplier, original_path, read_lanes,
                                   transport_originals)
import m3_guest_node as guest_node
import m3_guest_node_resources as resources


LANES = ("public", "checkpoint", "mixed-c")
HOST_RECEIPTS = {"checkpoint": "checkpoint-c/build.json", "mixed-c": "resource-termination-c/build.json"}


def original_root(reference, relative):
    path = original_path(reference)
    parts = Path(relative).parts
    require(path.parts[-len(parts):] == parts, "Guest original is outside its selected role: " + str(path))
    return path.parents[len(parts) - 1]


def bind_payloads(evidence, lane, original_lane, supply_root, product_source, manifest, guest, files, selections):
    original_supply = original_root(manifest["supplier"], "sdk/build.json")
    original_source = original_root(guest["source"]["lock"], GUEST_SOURCE["lock"])
    local = evidence.base
    expected = unique(files, "guest_path")
    declared = unique(manifest["files"], "guest_path")
    require(declared == unique(guest["files"], "guest_path") and declared.keys() == expected.keys(),
            "Manifest and guest payload originals differ")
    for name, ref in expected.items():
        path = Path(ref["path"])
        if path.is_relative_to(supply_root):
            original = original_supply / path.relative_to(supply_root).as_posix()
        elif name == resources.SEED:
            path = local / "input.bin"
            original = original_lane / "input.bin"
        else:
            relative = path.relative_to(product_source)
            original = original_source / relative.as_posix()
        evidence.bind(declared[name], path, original)
    for name, ref in selections.items():
        if isinstance(ref, dict):
            path = Path(ref["path"])
            evidence.bind(manifest[name], path, original_supply / path.relative_to(supply_root).as_posix())
    if lane == "public":
        evidence.bind_selected(supply_root / "sdk/artifacts" / guest_node.MATRIX)


def verify_lane(args, lane, supply_root, product_source, originals):
    _, _, manifest, guest = originals
    seed = args.manifest.parent / "input.bin"
    if lane == "public":
        files, producer = guest_node.contract_inputs(args)
        commands = guest_node.contract_commands()
        selections = guest_node.contract_selection(args, producer)
    else:
        files, commands, producer, _ = (resources.checkpoint_inputs(args) if args.profile == "checkpoint"
                                       else resources.selected_inputs(args, seed))
        selections = resources.resource_selection(args, producer)
    evidence, original_lane = transport_originals(product_source, originals,
                                                   {command["case_id"] for command in commands})
    bind_payloads(evidence, lane, original_lane, supply_root, product_source, manifest, guest, files, selections)
    result = {}
    if lane == "public":
        guest_node.verify_contracts(args, evidence, result)
        case_count = 1 + len(result["example"]) + len(result["product_cli"])
    else:
        resources.replay(args, seed, result, evidence=evidence)
        case_count = len(result["cases"])
    require(case_count == len(commands), "Incomplete actual 64 KiB contract replay: " + lane)
    return original_lane, {**result, "status": "pass", "evidence_verified": True, "case_count": case_count,
                           "report_id": guest["report_id"], "cleanup": guest["cleanup"], "qemu": guest["qemu"],
                           "evidence_index": list(evidence.index.values())}


def verify_public_contracts(selection, base, *, supply_root, product_source, supply_refs, handoff, provider,
                            toolchain_archive, selected_reports=None):
    """Replay three selected lanes using a caller-authenticated provider stage and frozen source."""
    originals = read_lanes(selection, base, LANES, "public, checkpoint, and mixed-c", selected_reports=selected_reports)
    supply, bindings = hosted_supplier(supply_root, product_source, supply_refs, handoff, provider, toolchain_archive)
    supply_root = supply.hosted_lineage.parent
    lanes = {}
    original_lanes = set()
    for lane, pair in originals.items():
        manifest_ref, guest_ref, _, _ = pair
        args = SimpleNamespace(**vars(supply), manifest=Path(manifest_ref["path"]), guest_report=Path(guest_ref["path"]))
        if lane == "public":
            args.example_report = supply_root / "relocated/build.json"
            args.example_host = supply_root / "relocated/artifacts/qaplet-node-example.com"
        else:
            args.profile = lane.removesuffix("-c")
            args.host = supply_root / HOST_RECEIPTS[lane]
        original_lane, result = verify_lane(args, lane, supply_root, product_source, pair)
        require(original_lane not in original_lanes, "Duplicate original guest lane")
        original_lanes.add(original_lane)
        lanes[lane] = {**result, "manifest": manifest_ref, "guest_report": guest_ref}

    return {"scope": "actual-arm64-64k-public-contracts", "status": "pass", "evidence_verified": True,
            "execution_mode": "emulated-system", "native_arm64_slot": False,
            "source": handoff["source"], "recipe": handoff["recipe"], "sdk": handoff["sdk"],
            "provider": provider, "supply": bindings, "lanes": lanes}
