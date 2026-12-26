# SPDX-License-Identifier: MIT
"""Bind actual ARM64 64 KiB guest originals to an authenticated M3 supply."""

from pathlib import Path, PurePosixPath
import re
from types import SimpleNamespace
from uuid import UUID

from core_gate import Evidence, require, same, unique
from evidence_m3_native_provider import checked_identity, selected_file, selected_original
from foundation import ROOT
from input_lock import InputLock
import m3_guest_node as guest_node
from sdk_node_endurance import FIXTURE, HOST, SOURCE


LANES = {"single-lifecycle": ("lifecycle-1000", 1000), "mixed": ("mixed-100", 100)}
GUEST_SOURCE = {"lock": "guests/arm64.lock.json", "runner": "scripts/arm64_guest.py",
                "resource_observer": "scripts/guest_observation.py"}
# Ubuntu jammy-updates/main amd64, qemu-system-arm 1:6.2+dfsg-2ubuntu6.32.
# The independent verifier can read this exact member without installing or running QEMU.
QEMU_MEMBER = "usr/bin/qemu-system-aarch64"
QEMU_ID = {"size_bytes": 20744000, "sha256": "4a65d86ea43b503f5f4164471f7aafd8f2a56deacbd3a443dd5acbaa5fa0d30b"}


def original_path(reference):
    value = reference["path"]
    path = PurePosixPath(value)
    require(path.is_absolute() and path.anchor == "/" and path.as_posix() == value and
            ".." not in path.parts and not any(char in value for char in ("\\", ":", "\x00")),
            "Expected a canonical absolute guest original path")
    require(type(reference.get("size_bytes")) is int and reference["size_bytes"] >= 0 and
            re.fullmatch(r"[0-9a-f]{64}", reference.get("sha256", "")),
            "Missing or invalid guest original identity: " + value)
    return path


def read_lanes(selection, base, lanes, description, *, selected_reports=None):
    require(isinstance(selection, dict), "Select " + description + " originals explicitly")
    originals, directories = {}, []
    error = None
    for lane in lanes:
        if lane not in selection:
            continue
        try:
            pair = selection[lane]
            require(isinstance(pair, dict) and "guest_report" in pair,
                    "Select a manifest and guest report for " + lane)
            guest_path = selected_file(pair["guest_report"]["path"], base, basename="guest.json")
            try:
                guest, guest_body = selected_original(guest_path, pair["guest_report"])
                report_id = guest_body["report_id"]
                require(isinstance(report_id, str) and str(UUID(report_id)) == report_id, "Invalid guest report identity")
                if selected_reports is not None:
                    selected_reports.setdefault(report_id, set()).add((guest["sha256"], guest["size_bytes"]))
            finally:
                require(set(pair) == {"manifest", "guest_report"}, "Select a manifest and guest report for " + lane)
                manifest_path = selected_file(pair["manifest"]["path"], base, basename="manifest.json")
                require(manifest_path.parent == guest_path.parent, "Select each guest and manifest from one original lane")
                directories.append(manifest_path.parent)
            manifest, manifest_body = selected_original(manifest_path, pair["manifest"])
            originals[lane] = (manifest, guest, manifest_body, guest_body)
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as failure:
            error = error or failure
    require(set(selection) == set(lanes), "Select " + description + " originals explicitly")
    require(len(set(directories)) == len(directories), "Duplicate actual 64 KiB lane directory")
    if error is not None:
        raise error
    require(len({guest["report_id"] for _, _, _, guest in originals.values()}) == len(lanes) and
            len({manifest["sha256"] for manifest, _, _, _ in originals.values()}) == len(lanes),
            "Duplicate or conflicting actual 64 KiB originals")
    return originals


def hosted_supplier(supply_root, product_source, supply_refs, handoff, provider, toolchain_archive):
    # The caller has already authenticated these identities against the provider archives and exact Git source.
    lineage_path = selected_file((supply_root / "lineage.json").as_posix(), supply_root)
    supplier_path = selected_file((supply_root / "sdk/build.json").as_posix(), supply_root)
    lineage, body = selected_original(lineage_path, supply_refs["handoff"])
    supplier, producer = selected_original(supplier_path, handoff["supplier"])
    require(body == handoff, "Staged Ubuntu supply lineage changed")
    recipe, ci = producer["sdk_recipe"], producer["ci"]
    require((handoff["schema"], handoff["status"], producer["status"], producer["host"]["os"],
             producer["controlled_probe"], recipe["working_tree_dirty"]) ==
            ("qaplet-m3-ci-supply.v1", "pass", "pass", "Linux", False, False) and
            recipe["git_commit"] == handoff["source"] == provider["source_commit"] == ci["commit"] and
            (ci["run_id"], ci["run_attempt"]) == (str(provider["run_id"]), str(provider["attempt"])) and
            recipe["sha256"] == handoff["recipe"] == producer["sdk"]["recipe_id"] and
            producer["sdk"]["sha256"] == handoff["sdk"], "Ubuntu supply provenance differs from selected hosted run")
    distribution = supplier_path.parent / "artifacts"
    archive_path = selected_file((distribution / "qaplet-sdk.zip").as_posix(), supply_root)
    archive = checked_identity(archive_path, handoff["archive"])
    require(same(archive, producer["package"]), "SDK ZIP differs from Ubuntu producer")
    lock_path = product_source / "toolchains/qaplet.lock.json"
    lock_ref = checked_identity(lock_path, handoff["input_lock"])
    lock = InputLock(lock_path)
    provider_zip = checked_identity(toolchain_archive, handoff["provider_zip"])
    require(lock.identity() == producer["input_lock"] and same(provider_zip, producer["toolchain"]["archive"]) and
            same(provider_zip, lock.component("cosmocc")["archive"]), "Toolchain differs from locked Ubuntu supply")
    args = SimpleNamespace(supplier=supplier_path, distribution=distribution, hosted_lineage=lineage_path,
                           product_source=product_source)
    bindings = {"lineage": lineage, "supplier": supplier, "archive": archive, "input_lock": lock_ref,
                "provider_zip": {**provider_zip, "original_path": handoff["provider_zip"]["path"]}}
    return args, bindings


def hosted_inputs(supply_root, product_source, supply_refs, handoff, provider, toolchain_archive):
    args, bindings = hosted_supplier(supply_root, product_source, supply_refs, handoff, provider, toolchain_archive)
    host_path = supply_root / "endurance/report.json"
    endurance, claim = selected_original(host_path, supply_refs["endurance_producer"])
    cli, = handoff["primary_artifacts"]
    require(claim["schema"] == "qaplet-node-endurance-build.v1" and
            (claim["source"], claim["recipe"], claim["sdk"]) == (handoff["source"], handoff["recipe"], handoff["sdk"]) and
            (claim["handoff"], claim["supplier"], claim["archive"], claim["cli"]) ==
            (supply_refs["handoff"], handoff["supplier"], handoff["archive"], cli),
            "Endurance Host belongs to a different Ubuntu supply")
    for key, product_file in (("host_source", SOURCE), ("fixture", FIXTURE)):
        relative = product_file.relative_to(guest_node.ROOT)
        checked_identity(product_source / relative, claim[key])
    args.endurance = host_path
    return args, {**bindings, "endurance_producer": endurance}


class LaneOriginals(Evidence):
    """Allow only specific original paths from the selected lane and its locked inputs."""

    def __init__(self, directory):
        super().__init__({}, directory)
        self.allowed = {}
        self.selected = {}

    def bind(self, reference, path, expected=None):
        original = original_path(reference)
        require(expected is None or original == expected, "Guest original is outside its selected role: " + str(original))
        previous = self.allowed.setdefault(str(original), path)
        require(previous == path, "Conflicting guest original path: " + str(original))
        return original

    def bind_selected(self, path, reference=None):
        previous = self.allowed.setdefault(str(path), path)
        require(previous == path, "Conflicting selected guest path: " + str(path))
        if reference is not None:
            require(self.selected.setdefault(path, reference) == reference,
                    "Conflicting guest selection identity: " + str(path))

    def reference(self, path):
        require(path in self.selected, "Guest transport requires a selected identity: " + str(path))
        return self.selected[path]

    def read(self, reference):
        info = reference if isinstance(reference, dict) else {"path": str(reference)}
        original = info["path"]
        selected = self.selected.get(self.allowed.get(original))
        if selected is not None:
            require("sha256" not in info or same(info, selected), "Evidence SHA-256/size mismatch: " + original)
            reference = {**selected, "path": original}
        return super().read(reference)

    def resolve(self, value):
        require(value in self.allowed, "Guest original is outside selected evidence: " + value)
        path = self.allowed[value]
        return selected_file(path.as_posix(), self.base)


def checked_base(cache, guest):
    """Bind a split initramfs to this checkout's immutable 64 KiB base."""
    from arm64_guest import verify_base

    qemu = guest["qemu"]
    binding, base = verify_base(cache, 65536)
    metadata = guest["base_cache"]
    require(metadata["legacy"] is False and type(metadata["hit"]) is bool
            and metadata["directory"] == str(Path(binding["kernel"]["path"]).parent) and qemu["base"] == binding and
            all(qemu[k] == binding[k] for k in ("kernel", "config", "compressed_kernel")),
            "Guest base or kernel differs")
    return base


def transport_originals(product_source, originals, expected_cases, *, evidence=None):
    manifest_ref, guest_ref, _, guest = originals
    manifest, guest_report = Path(manifest_ref["path"]), Path(guest_ref["path"])
    if evidence is None:
        evidence = LaneOriginals(manifest.parent)
    evidence.bind_selected(manifest, manifest_ref)
    evidence.bind_selected(guest_report, guest_ref)
    lane = evidence.bind(guest["manifest"], manifest).parent
    require(original_path(guest["manifest"]) == lane / "manifest.json", "Wrong original guest manifest name")

    report_id = guest["report_id"]
    raw = lane / "evidence" / report_id
    raw_local = manifest.parent / "evidence" / report_id
    qemu = guest["qemu"]
    cases = unique(guest["cases"])
    require(set(cases) == set(expected_cases), "Guest original belongs to a different contract lane")
    for reference, filename in ((qemu["init"], "init"), (qemu["protocol"]["log"], "qemu-evidence.log"),
                                (qemu["serial_log"], "qemu-serial.stdout.log"), (qemu["stderr_log"], "qemu-serial.stderr.log")):
        evidence.bind(reference, raw_local / filename, raw / filename)
    launch, = [command for command in guest["commands"] if "-accel" in command["argv"]]
    require((launch["stdout_log"], launch["stderr_log"]) == (qemu["serial_log"]["path"], qemu["stderr_log"]["path"]),
            "Guest launch refers to different serial originals")
    for name, case in cases.items():
        require(case["serial_log"] == qemu["serial_log"], "Guest case refers to different serial originals")
        for stream in ("stdout", "stderr"):
            filename = f"{name}.{stream}.log"
            evidence.bind(case[stream + "_log"], raw_local / filename, raw / filename)

    rootfs = original_path(qemu["rootfs"])
    require(rootfs.parts[-5:] == (".cache", "guests", "build", report_id, "initramfs.cpio.gz"),
            "Guest initramfs is outside its own build directory")
    cache = rootfs.parents[2]
    evidence.bind(qemu["rootfs"], Path(str(rootfs)))
    if "base" in qemu:
        base = checked_base(Path(cache), guest)
        with evidence.resolve(str(rootfs)).open("rb") as stream:
            require(stream.read(len(base)) == base, "Booted initramfs differs from the locked base")
    elif "base_cache" in guest:
        require(guest["base_cache"]["legacy"] is True, "Missing guest base identity")
    for field in ("kernel", "config", "compressed_kernel"):
        ref = qemu[field]
        path = original_path(ref)
        require(path.is_relative_to(cache / "unpacked"), "Guest kernel original is outside its locked cache")
        evidence.bind(ref, Path(str(path)))
    executable = original_path(qemu["executable"])
    require(executable.name == "qemu-system-aarch64", "Expected the original full-system QEMU executable")
    tool = ROOT / ".cache/guests/tools" / executable.name
    if executable == PurePosixPath("/") / QEMU_MEMBER and same(qemu["executable"], QEMU_ID) and tool.exists():
        checked_identity(tool, QEMU_ID)
        evidence.bind(qemu["executable"], tool)
    else:
        evidence.bind(qemu["executable"], Path(str(executable)))

    for name, relative in GUEST_SOURCE.items():
        reference = guest["source"][name]
        evidence.bind(reference, product_source / relative)
        evidence.read(reference)
    require(guest["guest_lock"] == guest["source"]["lock"], "Guest report contradicts its source lock")
    lock = evidence.json(guest["source"]["lock"])
    required_inputs = set(lock["metadata"]) | set(lock["common_packages"]) | set(lock["profiles"]["65536"]["packages"])
    inputs = {}
    for reference in guest["inputs"]:
        path = original_path(reference)
        require(path.parts[-4:-1] == (".cache", "guests", "inputs") and
                path.name in required_inputs - inputs.keys(), "Unknown, duplicate, or out-of-scope guest input")
        inputs[path.name] = evidence.bind(reference, Path(str(path)))
    require(set(inputs) == required_inputs, "Missing required signed guest inputs")
    return evidence, lane


def lane_originals(args, product_source, originals, case_name):
    _, _, manifest, guest = originals
    evidence, lane = transport_originals(product_source, originals, {"m3-" + case_name})
    capture = product_source / "tests/fixtures/sdk/m3-guest-node.sh"
    files = {guest_node.CAPTURE: capture, guest_node.LOADER: args.distribution / "ape-aarch64.elf",
             guest_node.ENDURANCE: args.endurance.parent / (HOST + ".com"),
             guest_node.ENDURANCE_ENTRY: args.endurance.parent / FIXTURE.name,
             "/payload/endurance/input.bin": args.manifest.parent / "input.bin"}
    declared, transported = unique(manifest["files"], "guest_path"), unique(guest["files"], "guest_path")
    require(set(declared) == set(files) and declared == transported, "Manifest and guest payload originals differ")
    for name, path in files.items():
        evidence.bind(declared[name], path)
    for name in ("supplier", "endurance"):
        evidence.bind(manifest[name], getattr(args, name))
    return evidence, lane


def verify_endurance(selection, base, *, supply_root, product_source, supply_refs, handoff, provider, toolchain_archive,
                     selected_reports=None):
    """Replay required #45 endurance originals from the authenticated hosted Ubuntu M3 supply."""
    originals = read_lanes(selection, base, LANES, "single-lifecycle and mixed", selected_reports=selected_reports)

    supply, bindings = hosted_inputs(supply_root, product_source, supply_refs, handoff, provider, toolchain_archive)
    lanes = {}
    original_lanes = set()
    for lane, pair in originals.items():
        manifest_ref, guest_ref, _, guest = pair
        case_name, minimum = LANES[lane]
        args = SimpleNamespace(**vars(supply), lane=lane, manifest=Path(manifest_ref["path"]),
                               guest_report=Path(guest_ref["path"]))
        evidence, original_lane = lane_originals(args, product_source, pair, case_name)
        require(original_lane not in original_lanes, "Duplicate original guest lane")
        original_lanes.add(original_lane)
        result = {}
        guest_node.verify_endurance(args, evidence, result)
        workload = result["workloads"][case_name]
        require(workload["count"] >= minimum and workload["final"]["completed"] == workload["count"],
                "Insufficient completed endurance cycles: " + lane)
        lanes[lane] = {**result, "guest_report": guest_ref, "manifest": manifest_ref,
                       "report_id": guest["report_id"], "cleanup": guest["cleanup"], "qemu": guest["qemu"],
                       "evidence_index": list(evidence.index.values())}
    return {"scope": "actual-arm64-64k-endurance", "status": "pass", "evidence_verified": True,
            "execution_mode": "emulated-system", "native_arm64_slot": False,
            "source": handoff["source"], "recipe": handoff["recipe"], "sdk": handoff["sdk"],
            "provider": provider, "supply": bindings, "lanes": lanes}
