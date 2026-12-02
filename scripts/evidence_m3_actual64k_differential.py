# SPDX-License-Identifier: MIT
"""Replay the paired actual ARM64 64 KiB public CLI and signed Node originals."""

from pathlib import Path
from types import SimpleNamespace

from core_gate import require, same, unique
from evidence import read_json
from evidence_m3_actual64k import GUEST_SOURCE, LaneOriginals, hosted_supplier, original_path, read_lanes, transport_originals
from evidence_m3_actual64k_platform import ORACLE_RECEIPT, frozen_file, selected_directory, verify_signed_node
from evidence_m3_actual64k_public import bind_payloads, original_root
from evidence_m3_native_provider import checked_identity, selected_file
import m3_guest_node as guest_node


LANES = ("public", "signed-node")
INPUTS = {"oracle_cache", "oracle_libraries", "oracle_library_cache", "guest_input_cache"}


def bind_oracle_libraries(args, evidence, library_lock):
    receipt = evidence.json(guest_node.checked(args.oracle_libraries))
    guest_node.verify_oracle_library_inventory(receipt, library_lock)
    metadata = receipt["metadata"]
    for name, filename in (("release", "noble-updates-InRelease"), ("index", "noble-updates-main-arm64-Packages.xz")):
        reference = metadata[name]
        path = original_path(reference)
        require(path.name == filename and path.parent.name == "inputs", "Wrong signed Ubuntu Oracle metadata role")
        evidence.bind(reference, args.guest_input_cache / filename)
    for name, package in receipt["packages"].items():
        reference = package["archive"]
        path = original_path(reference)
        filename = Path(library_lock["packages"][name]["archive_path"]).name
        cache = args.guest_input_cache if name == "libc6" else args.oracle_library_cache
        require(path.name == filename, "Wrong signed Ubuntu Oracle package role: " + name)
        evidence.bind(reference, cache / filename)
    return {guest_node.oracle_library_name(member): member for member in receipt["members"]}


def bind_oracle_payloads(args, evidence, product_source, oracle_root, originals, target, libraries):
    _, _, manifest, guest = originals
    selection = guest_node.oracle_selection(args)
    for name, reference in selection.items():
        path = Path(reference["path"])
        if name == "oracle_lock":
            path = frozen_file(product_source, path)
            original = original_root(guest["source"]["lock"], GUEST_SOURCE["lock"]) / path.relative_to(product_source).as_posix()
        elif name == "oracle_acquisition":
            original = original_root(manifest[name], ORACLE_RECEIPT) / path.relative_to(oracle_root).as_posix()
        else:
            original = original_path(manifest[name])
        evidence.bind(manifest[name], path, original)

    source = original_root(guest["source"]["lock"], GUEST_SOURCE["lock"])
    wrapper = guest_node.payload(guest_node.CLI_CAPTURE, guest_node.checked(guest_node.FIXTURES / "sdk/m3-guest-node-cli.sh"))
    fixtures = unique([wrapper, *guest_node.fixture_inputs()], "guest_path")
    binary_name = "executables/" + guest_node.ORACLE_TARGET + "/" + Path(target["binary"]).name
    library_paths = {"/payload/oracle-libs/" + name: row for name, row in libraries.items()}
    declared = unique(manifest["files"], "guest_path")
    require(declared == unique(guest["files"], "guest_path") and
            declared.keys() == fixtures.keys() | library_paths.keys() | {"/payload/oracle-node"},
            "Manifest and signed Node guest payload originals differ")
    for name, reference in fixtures.items():
        path = Path(reference["path"]).relative_to(guest_node.ROOT)
        evidence.bind(declared[name], product_source / path, source / path.as_posix())
    binary = declared["/payload/oracle-node"]
    source_cache = original_root(binary, binary_name)
    evidence.bind(binary, args.oracle_cache / binary_name, source_cache / binary_name)
    for name, member in library_paths.items():
        path = original_path(member)
        evidence.bind(member, args.oracle_library_cache / path.name)
        evidence.bind(declared[name], args.oracle_library_cache / path.name, path)


def verify_differential(selection, base, *, supply_root, product_source, supply_refs, handoff, provider,
                        toolchain_archive, oracle_root):
    """Score the selected guest pair with already-authenticated provider stages and frozen Git bytes."""
    require(isinstance(selection, dict) and set(selection) == {"lanes", "inputs"},
            "Select actual ARM64 differential lanes and locked inputs")
    originals = read_lanes(selection["lanes"], base, LANES, "public and signed Node")
    inputs = selection["inputs"]
    require(isinstance(inputs, dict) and set(inputs) == INPUTS, "Select all locked differential inputs explicitly")

    oracle_lock = frozen_file(product_source, guest_node.ORACLE_LOCK)
    library_lock = frozen_file(product_source, guest_node.ORACLE_LIBRARY_LOCK)
    for frozen, reader in ((oracle_lock, guest_node.ORACLE_LOCK), (library_lock, guest_node.ORACLE_LIBRARY_LOCK)):
        checked_identity(frozen, guest_node.checked(reader))
    lock = read_json(oracle_lock)
    catalogs = {"public": guest_node.contract_commands(), "signed-node": guest_node.oracle_commands(lock)}
    evidence, lanes, original_lanes = LaneOriginals(base), {}, set()
    for lane, (manifest_ref, guest_ref, _, guest) in originals.items():
        lane_args = SimpleNamespace(manifest=Path(manifest_ref["path"]), guest_report=Path(guest_ref["path"]))
        transport, original_lane = transport_originals(lane_args, product_source, guest, set(unique(catalogs[lane])))
        require(original_lane not in original_lanes, "Duplicate original guest lane")
        original_lanes.add(original_lane)
        for original, path in transport.allowed.items():
            require(evidence.allowed.setdefault(original, path) == path, "Conflicting original differential path")
        evidence.index.update(transport.index)
        evidence.read(manifest_ref)
        evidence.read(guest_ref)
        lanes[lane] = {"manifest": manifest_ref, "guest_report": guest_ref, "report_id": guest["report_id"],
                       "cleanup": guest["cleanup"], "qemu": guest["qemu"]}

    args, bindings = hosted_supplier(supply_root, product_source, supply_refs, handoff, provider, toolchain_archive)
    supply_root = args.hosted_lineage.parent
    args.example_report = selected_file("relocated/build.json", supply_root)
    args.example_host = selected_file("relocated/artifacts/qaplet-node-example.com", supply_root)
    args.product_manifest, args.product_report = (Path(row["path"]) for row in originals["public"][:2])
    args.manifest, args.guest_report = (Path(row["path"]) for row in originals["signed-node"][:2])
    oracle_root = selected_directory(oracle_root, base)
    args.oracle_acquisition = selected_file(ORACLE_RECEIPT, oracle_root)
    args.oracle_libraries = selected_file(inputs["oracle_libraries"]["path"], base)
    bindings["oracle_libraries"] = checked_identity(args.oracle_libraries, inputs["oracle_libraries"])
    for name in INPUTS - {"oracle_libraries"}:
        setattr(args, name, selected_directory(inputs[name], base))
    for path in (args.oracle_libraries, guest_node.ORACLE_LIBRARY_LOCK):
        evidence.bind_selected(path)

    public_files, producer = guest_node.contract_inputs(args)
    _, _, product_manifest, product_guest = originals["public"]
    public_lane = original_path(product_guest["manifest"]).parent
    bind_payloads(evidence, "public", public_lane, supply_root, product_source, product_manifest, product_guest, public_files,
                  guest_node.contract_selection(args, producer))
    verify_signed_node(args, evidence, product_source, oracle_root, supply_refs["oracle_acquisition"], provider, lock)
    libraries = bind_oracle_libraries(args, evidence, read_json(library_lock))
    bind_oracle_payloads(args, evidence, product_source, oracle_root, originals["signed-node"],
                         lock["targets"][guest_node.ORACLE_TARGET], libraries)
    result = {}
    guest_node.verify_differential(args, evidence, result)
    commands = dict(guest_node.public_cli_cases(lock["flags"]))
    require(set(result["oracle"]["cases"]) == set(result["product_cli"]) == commands.keys(),
            "Incomplete actual 64 KiB paired fixture replay")
    oracle_cases = unique(originals["signed-node"][3]["cases"])
    for fixture, command in commands.items():
        product_raw = result["product_cli"][fixture]["stderr_log"]
        oracle_raw = oracle_cases[command["case_id"]]["stderr_log"]
        require(evidence.read(product_raw) == evidence.read(oracle_raw) == b"",
                "Unexpected paired differential stderr: " + fixture)
    return {**result, "scope": "actual-arm64-64k-node-differential", "status": "pass", "evidence_verified": True,
            "execution_mode": "emulated-system", "native_arm64_slot": False, "case_count": len(commands), "lanes": lanes,
            "source": handoff["source"], "recipe": handoff["recipe"], "sdk": handoff["sdk"], "provider": provider,
            "supply": bindings, "evidence_index": list(evidence.index.values())}
