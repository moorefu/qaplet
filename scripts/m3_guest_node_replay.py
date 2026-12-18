# SPDX-License-Identifier: MIT
"""Independent development Full readback of the short 64 KiB lanes."""

from pathlib import Path
from types import SimpleNamespace

from core_gate import require, unique
import evidence_m3_actual64k as actual
import evidence_m3_actual64k_platform as paired
from evidence_m3_native_provider import checked_identity, selected_file
import m3_guest_node as node
import m3_guest_node_platform as platform
from workflow_support import read_json


def section(lanes, handoff, provider, **results):
    return dict(scope="development", validation_profile="full", status="pass", evidence_verified=True,
                execution_mode="emulated-system", native_arm64_slot=False, lanes=lanes, provider=provider,
                source=handoff["source"], recipe=handoff["recipe"], sdk=handoff["sdk"], **results)


def lane_result(pair):
    manifest, report, _, guest = pair
    return {"manifest": manifest, "guest_report": report, "report_id": guest["report_id"]}


def verify_endurance(selection, base, *, product_source, handoff, provider, **inputs):
    originals = actual.read_lanes(selection, base, actual.LANES, "development lifecycle and mixed")
    supply, bindings = actual.hosted_inputs(product_source=product_source, handoff=handoff, provider=provider, **inputs)
    lanes = {}
    for lane, pair in originals.items():
        args = SimpleNamespace(**vars(supply), lane=lane, development_profile="full",
                               manifest=Path(pair[0]["path"]), guest_report=Path(pair[1]["path"]))
        (case, _, _), = node.endurance_catalog(lane, args.development_profile)
        evidence, _ = actual.lane_originals(args, product_source, pair, case)
        result = lane_result(pair)
        node.verify_endurance(args, evidence, result)
        lanes[lane] = {**result, "evidence_index": list(evidence.index.values())}
    return section(lanes, handoff, provider, supply=bindings)


def verify_platform(selection, base, *, product_source, supply_root, supply_refs, handoff, provider,
                    toolchain_archive, oracle_root):
    # Only the paired case catalog varies. Reuse the qualification reader's
    # original bindings, signed acquisition and actual terminal checks.
    originals = actual.read_lanes(selection["lanes"], base, paired.LANES, "development terminal and POSIX pair")
    inputs = selection["inputs"]
    require(set(selection) == {"lanes", "inputs"} and set(inputs) == {*paired.REPORTS, *paired.CACHES},
            "Expected the locked platform inputs")
    args, bindings = actual.hosted_supplier(supply_root, product_source, supply_refs, handoff, provider, toolchain_archive)
    args.development_profile = "full"
    args.oracle_acquisition = selected_file(paired.ORACLE_RECEIPT, oracle_root)
    args.tty_host = selected_file("tty-c/build.json", supply_root)
    evidence = actual.LaneOriginals(base)
    for name in paired.REPORTS:
        path = selected_file(inputs[name]["path"], base)
        bindings[name] = checked_identity(path, inputs[name])
        evidence.bind_selected(path, bindings[name])
        setattr(args, name, path)
    for name in paired.CACHES:
        setattr(args, name, paired.selected_directory(inputs[name], base))
    evidence.bind_selected(args.supplier)
    paired.bind_locked_inputs(args, evidence, product_source, handoff["source"])
    lock = read_json(paired.frozen_file(product_source, node.ORACLE_LOCK))
    paired.verify_signed_node(args, evidence, product_source, oracle_root, supply_refs["oracle_acquisition"], provider, lock)

    paths, lanes = {}, {}
    for lane, pair in originals.items():
        commands = platform.commands(lock["flags"], paired.LANES[lane], args.development_profile)
        _, original = actual.transport_originals(product_source, pair, set(unique(commands)), evidence=evidence)
        manifest = Path(pair[0]["path"])
        require(original == manifest.parent, "Unexpected original platform lane path")
        paths[manifest] = lane
        lanes[lane] = lane_result(pair)

    def bind(manifest, files, expected):
        lane = paths[manifest]
        return paired.bind_transport_inputs(evidence, lane, manifest.parent, originals[lane], files, expected,
                                            product_source, supply_root, handoff["source"])

    def paths_for(lane):
        return Path(lanes[lane]["manifest"]["path"]), Path(lanes[lane]["guest_report"]["path"])

    terminal, product = {}, {}
    args.side = "sdk"
    args.manifest, args.guest_report = paths_for("tty")
    platform.replay(args, args.manifest.with_name("apps.tar.gz"), evidence, terminal, bind_transport=bind)
    paired.verify_terminal_capture(terminal, evidence, lock["flags"])
    args.side, args.hosted_lineage = "product", None
    args.manifest, args.guest_report = paths_for("platform-product")
    args.oracle_manifest, args.oracle_guest_report = paths_for("platform-oracle")
    platform.replay(args, args.manifest.with_name("apps.tar.gz"), evidence, product, bind_transport=bind)
    return section(lanes, handoff, provider, supply=bindings, terminal=terminal, platform=product,
                   evidence_index=list(evidence.index.values()))
