#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Observe real directory aliases, Linux DAC, and cooperative rm cancellation."""
from collections import defaultdict
import errno
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import stat
import subprocess
import tempfile

import node_oracle
from m3_checkpoint_c import bound_leaf, fingerprint
from node_buffer_acceptance import node_environment
from workflow_support import identity, write_json


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = "tests/fixtures/node-fs"
SUITE = f"{FIXTURES}/oracle-suite.json"
LINK_METADATA = "28-link-metadata-sync"
LINK_LIST = "28-readdir-linked-tree"
LINK_REMOVE = "28-remove-linked-tree"
DAC = "28-metadata-permissions"
ABORT = "28-remove-abort"
CASES = (LINK_METADATA, LINK_LIST, LINK_REMOVE, DAC, ABORT)
LINKS = (LINK_METADATA, LINK_LIST, LINK_REMOVE)
STREAMS = {"stdin": "stdin.bin", "stdout": "stdout.log", "stderr": "stderr.log"}
GROUP_LOGS = tuple(f"group-{phase}.{stream}.log" for phase in ("before", "after") for stream in ("stdout", "stderr"))
CAPTURE_LIMIT = 16 * 1024
GROUP_LIMIT = 1024 * 1024
TIMEOUT = 30
# The recorded Windows mount point tag must also be checkable on POSIX readers.
MOUNT_POINT_TAG = 0xA0000003
LOCAL_DRIVER = {"sha256": "078cde51cc938b26073cd5c1c0876e74dde9c6d1ca01f0b19c0c11247f362487",
                "size_bytes": 21137}
STDIO = {"stdio": "regular-files"}
REPLAY_ERRORS = (AttributeError, IndexError, KeyError, OSError, TypeError, ValueError)
DAC_FILESYSTEMS = ("ext2", "ext3", "ext4", "xfs", "btrfs", "tmpfs", "overlay", "zfs")


def roles(case):
    return ("product",) if case == ABORT else ("oracle", "product")


def applicable(target):
    return tuple(case for case in CASES if case != DAC or target.startswith("linux-"))


def fixture(case):
    return f"{FIXTURES}/{case.removeprefix('28-')}.mjs"


def link_name(case):
    return "link" if case == LINK_METADATA else "tree/link"


def expected_effects(case):
    if case in (LINK_LIST, LINK_REMOVE):
        return {"target/keep": b"keep"}
    if case == DAC:
        return {"permission-denied/file": b"private", "permission-readonly/file": b"kept"}
    if case == ABORT:
        return {"untouched": b"seed", "accepted": b"seed"}
    return {}


def link_observation(root, case):
    link = root / link_name(case)
    target = root / "target"
    observed = {"target_directory": target.is_dir(), "tree_directory": (root / "tree").is_dir(), "link": None}
    if os.path.lexists(link):
        info = link.lstat()
        observed["link"] = {"type": stat.S_IFMT(info.st_mode), "tag": getattr(info, "st_reparse_tag", None),
                            "readlink": os.readlink(link), "target_same_file": link.samefile(target)}
    return observed


def remove_owned_link(root, case):
    link = root / link_name(case)
    if link.parent != root and not ordinary_directory(link.parent):
        return
    if os.path.lexists(link):
        info = link.lstat()
        if os.name == "nt" and info.st_reparse_tag == MOUNT_POINT_TAG:
            link.rmdir()
        elif stat.S_ISLNK(info.st_mode):
            link.unlink()


def ordinary_directory(path):
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    return stat.S_ISDIR(info.st_mode) and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT


def make_link(root, case):
    (root / "target").mkdir()
    relative = link_name(case)
    link = root / relative
    if case != LINK_METADATA:
        link.parent.mkdir()
        (root / "target/keep").write_bytes(b"keep")
    if os.name == "nt":
        powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        subprocess.run([str(powershell), "-NoProfile", "-NonInteractive", "-Command",
                        f"New-Item -ItemType Junction -Path '{relative}' -Target (Join-Path (Get-Location) target) | Out-Null"],
                       cwd=root, check=True, capture_output=True, timeout=10)
    else:
        link.symlink_to("target" if case == LINK_METADATA else "../target", target_is_directory=True)


def denied(operation):
    try:
        operation()
    except PermissionError as error:
        return error.errno
    return None


def dac_modes(root):
    return [stat.S_IMODE((root / name).stat().st_mode) for name in ("permission-denied", "permission-readonly")]


def dac_setup(root):
    if os.geteuid() == 0:
        raise ValueError("Real DAC requires an unprivileged Linux account")
    device = root.stat().st_dev
    dev = f"{os.major(device)}:{os.minor(device)}"
    mounts = Path("/proc/self/mountinfo").read_text().splitlines()
    filesystems = {line.split(" - ", 1)[1].split()[0] for line in mounts if line.split()[2] == dev}
    if len(filesystems) != 1:
        raise ValueError("Cannot identify the native Linux temporary filesystem")
    filesystem, = filesystems
    if filesystem not in DAC_FILESYSTEMS:
        raise ValueError("Linux DAC requires a native temporary filesystem: " + filesystem)
    for name, content in expected_effects(DAC).items():
        path = root / name
        path.parent.mkdir()
        path.write_bytes(content)
    (root / "permission-denied").chmod(0)
    (root / "permission-readonly").chmod(0o555)
    modes = dac_modes(root)
    stat_errno = denied((root / "permission-denied/file").stat)
    mkdir_errno = denied((root / "permission-readonly/observer").mkdir)
    if modes != [0, 0o555] or stat_errno != errno.EACCES or mkdir_errno != errno.EACCES:
        raise ValueError("Temporary filesystem did not enforce the actual DAC fixture")
    return {"uid": os.geteuid(), "mount_device": dev, "filesystem": filesystem, "modes": modes,
            "stat_errno": stat_errno, "mkdir_errno": mkdir_errno}


def collect_side(case, role, case_root, argv, environment, timeout, max_output):
    retained = case_root / role
    retained.mkdir(parents=True)
    source = ROOT / fixture(case)
    entry = retained / source.name
    entry.write_bytes(source.read_bytes())
    side = {"fixture": identity(entry)}
    # Keep the Windows launcher fixture and its working directory on the same volume,
    # as in the original #28 junction supervisor.
    temp_base = case_root if os.name == "nt" else "/tmp" if case == DAC else None
    with tempfile.TemporaryDirectory(prefix=f"qaplet-{case}-{role}-", dir=temp_base) as temporary:
        root = Path(temporary).resolve()
        observation = {"cwd": str(root), "before": {}, "after": {}}
        try:
            if case in LINKS:
                make_link(root, case)
                observation["before"] = link_observation(root, case)
            elif case == DAC:
                observation["before"] = dac_setup(root)
            side["command"] = node_oracle.supervised([*argv, str(entry)], retained, timeout, environment,
                                                       max_output, STDIO["stdio"], cwd=root)
            if case in LINKS:
                observation["after"] = link_observation(root, case)
            elif case == DAC:
                observation["after"] = {"modes": dac_modes(root), "new_present": os.path.lexists(root / "permission-readonly/new")}
        finally:
            if case in LINKS:
                remove_owned_link(root, case)
                observation["link_retired"] = not os.path.lexists(root / link_name(case))
            if case == DAC:
                for relative in ("permission-denied", "permission-readonly"):
                    path = root / relative
                    if ordinary_directory(path):
                        path.chmod(0o700)
                observation["restored_modes"] = dac_modes(root) if "uid" in observation["before"] else None
        effects = side["effects"] = {}
        for name in expected_effects(case):
            observed = root / name
            if observed.parent != root and not ordinary_directory(observed.parent):
                continue
            if os.path.lexists(observed):
                info = observed.lstat()
                if (not stat.S_ISREG(info.st_mode) or info.st_size > CAPTURE_LIMIT or
                        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                    raise ValueError("Unexpected live directory fixture effect: " + name)
                copy = retained / name
                copy.parent.mkdir(parents=True, exist_ok=True)
                copy.write_bytes(observed.read_bytes())
                effects[name] = identity(copy)
    observation["temporary_removed"] = not os.path.lexists(root)
    path = retained / "actual.json"
    write_json(path, observation)
    side["observation"] = identity(path)
    return side


def validate_observation(case, role, target, command, observation):
    from m3_native_matrix import recorded_path, require

    cwd = recorded_path(command["cwd"])
    prefix = f"qaplet-{case}-{role}-"
    require(observation["cwd"] == command["cwd"] and cwd.name.startswith(prefix) and
            cwd.name != prefix and observation["temporary_removed"] is True,
            "Live directory fixture execution root or retirement differs")
    before, after = observation["before"], observation["after"]
    if case in LINKS:
        link = before["link"]
        expected_tree = case != LINK_METADATA
        require(before["target_directory"] is True and before["tree_directory"] is expected_tree and
                link["target_same_file"] is True and observation["link_retired"] is True,
                "Live link reachability or retirement differs")
        if target == "win-x64":
            target_name = PureWindowsPath(link["readlink"].removeprefix("\\\\?\\"))
            require(link["tag"] == MOUNT_POINT_TAG and link["type"] == stat.S_IFDIR and
                    target_name == PureWindowsPath(command["cwd"]) / "target", "Actual Windows junction type or target differs")
        else:
            require(link["tag"] is None and link["type"] == stat.S_IFLNK and
                    link["readlink"] == ("../target" if expected_tree else "target"),
                    "Actual POSIX symlink type or target differs")
        return (after == {"link": None, "target_directory": True, "tree_directory": False}
                if case == LINK_REMOVE else after == before)
    if case == DAC:
        require(cwd.parent == PurePosixPath("/tmp") and type(before["uid"]) is int and before["uid"] > 0 and
                before["filesystem"] in DAC_FILESYSTEMS and
                len(before["mount_device"].split(":")) == 2 and all(part.isdecimal() for part in before["mount_device"].split(":")) and
                before["modes"] == [0, 0o555] and before["stat_errno"] == before["mkdir_errno"] == errno.EACCES and
                observation["restored_modes"] == [0o700, 0o700], "Actual Linux DAC denials or mode restoration differ")
        return after == {"modes": [0, 0o555], "new_present": False}
    return before == after == {}


def passed(case, role, target, side, file, read):
    command = side["command"]
    effects = side["effects"]
    expected = expected_effects(case)
    if case == ABORT and "accepted" not in effects:
        del expected["accepted"]
    return (validate_observation(case, role, target, command, read(side["observation"])) and
            command["exit_code"] == 0 and not command["timed_out"] and not command["supervisor_reason"] and
            all(file(command["logs"][name]).read_bytes() == b"" for name in ("stdout", "stderr")) and
            effects.keys() == expected.keys() and all(file(effects[name]).read_bytes() == data for name, data in expected.items()))


def collect(report, raw, oracle, product, target, timeout, max_output):
    from m3_native_matrix import read

    result = {"driver": identity(__file__), "cases": []}
    report["directory_os"] = result
    environment = node_environment()
    for case in applicable(target):
        row = {"id": case, "sides": {}, "status": "pass"}
        result["cases"].append(row)
        for role in roles(case):
            try:
                argv = oracle if role == "oracle" else product
                side = collect_side(case, role, raw / case, argv, environment, min(timeout, TIMEOUT),
                                    min(max_output, CAPTURE_LIMIT))
                row["sides"][role] = side
                if not passed(case, role, target, side, lambda ref: Path(ref["path"]), lambda ref: read(ref["path"])):
                    row["status"] = "fail"
            except (*REPLAY_ERRORS, subprocess.SubprocessError) as error:
                row["sides"].setdefault(role, {})["error"] = str(error)
                row["status"] = "not_run"
    if any(row["status"] != "pass" for row in result["cases"]) and report["status"] == "pass":
        report["status"] = "mismatch"


def expected_leaves(case, role, target):
    capture = role + "-capture/"
    retained = role + "/"
    return [*(capture + name for name in STREAMS.values()),
            *(capture + name for name in GROUP_LOGS if target.startswith("darwin-")),
            retained + "actual.json", retained + Path(fixture(case)).name,
            *(retained + name for name in expected_effects(case))]


def physical_aliases(originals, directory, target, ordinary):
    """Inspect paths for every expected case, even if its report row or capture is absent."""
    from m3_native_matrix import recorded_path

    owners = defaultdict(list)
    for case in applicable(target):
        for role in roles(case):
            for name in expected_leaves(case, role, target):
                expected = directory / case / name
                try:
                    _, info = bound_leaf(originals, str(expected), expected)
                except (OSError, ValueError):
                    continue
                owners[info.st_dev, info.st_ino].append(case)
    for root in ordinary:
        for name in (*STREAMS.values(), *GROUP_LOGS):
            expected = recorded_path(root) / name
            try:
                _, info = bound_leaf(originals, str(expected), expected)
            except (OSError, ValueError):
                continue
            if (info.st_dev, info.st_ino) in owners:
                owners[info.st_dev, info.st_ino].append(None)
    return {case for matches in owners.values() if len(matches) > 1 for case in matches if case is not None}


def preflight_side(originals, side, local_root, case_root, case, role, target):
    from m3_native_matrix import (mutation_tree_entries, preflight_successful_capture, recorded_path,
                                  require, same_actual_leaf)

    def bind(ref, relative, limit, exact=None):
        expected = case_root / relative
        require(recorded_path(ref["path"]) == expected, "Directory OS raw path differs: " + relative)
        path, info = bound_leaf(originals, ref["path"], expected)
        require(same_actual_leaf(path, local_root / relative), "Directory OS raw path was redirected: " + relative)
        require(info.st_nlink == 1, "Directory OS raw capture aliases another physical file: " + relative)
        size = fingerprint(ref)["size_bytes"]
        require(size == info.st_size and size <= limit and (exact is None or size == exact),
                "Directory OS raw capture length differs: " + relative)
        return size

    command = side["command"]
    if target == "win-x64":
        cwd = recorded_path(command["cwd"])
        require(cwd.parent == case_root and not os.path.lexists(local_root / cwd.name),
                "Windows directory OS case did not retire its owned same-volume working directory")
    budget = command["max_output_bytes"]
    require(type(budget) is int and 0 < budget <= CAPTURE_LIMIT and budget == command["capture"]["retained_budget_bytes"] and
            type(command["timeout_seconds"]) in (int, float) and 0 < command["timeout_seconds"] <= TIMEOUT,
            "Directory OS capture budget or deadline differs")
    require(command["logs"].keys() == {"stdout", "stderr"}, "Directory OS raw stream inventory differs")
    capture = role + "-capture/"
    output_size = 0
    for stream, name in STREAMS.items():
        ref = command["stdin"] if stream == "stdin" else command["logs"][stream]
        require(stream == "stdin" or ref["path"] == command[stream + "_log"], "Directory OS raw stream path differs")
        output_size += bind(ref, capture + name, budget, 0 if stream == "stdin" else None)
    require(output_size <= budget, "Directory OS combined capture exceeds its budget")
    preflight_successful_capture(command)
    cleanup = command["supervisor_cleanup"]
    if target.startswith("darwin-"):
        group = cleanup["darwin_group"]
        for phase in ("before", "after"):
            logs = group[phase]["logs"]
            require(logs.keys() == {"stdout", "stderr"}, "Directory OS Darwin raw stream inventory differs")
            for stream, ref in logs.items():
                bind(ref, capture + f"group-{phase}.{stream}.log", GROUP_LIMIT)
    else:
        require("darwin_group" not in cleanup, "Unexpected directory OS Darwin process observations")
    source = ROOT / fixture(case)
    size = source.stat().st_size
    bind(side["fixture"], role + "/" + source.name, size, size)
    bind(side["observation"], role + "/actual.json", CAPTURE_LIMIT)
    effects = expected_effects(case)
    require(side["effects"].keys() <= effects.keys(), "Unexpected directory OS retained effect")
    for name, data in effects.items():
        if name in side["effects"]:
            bind(side["effects"][name], role + "/" + name, len(data))
    entries = mutation_tree_entries(local_root / role)
    require({name for name in entries if not name.endswith("/")} ==
            {"actual.json", source.name, *side["effects"]}, "Directory OS retained files differ from the recorded effects")


def replay(originals, receipt, frozen, directory, target, oracle, product, ordinary, *, local_archive=False):
    from m3_native_matrix import (check_command, check_stdio_cleanup, recorded_path, require, same,
                                  same_actual_leaf, verify_differential_execution)

    extra = receipt["directory_os"]
    checkout = recorded_path(receipt["supervisor_inputs"][0]["path"]).parent.parent
    driver = ROOT / "scripts/m3_directory_os.py"
    require(recorded_path(extra["driver"]["path"]) == checkout / driver.relative_to(ROOT).as_posix() and
            (same(extra["driver"], identity(driver)) or local_archive and same(extra["driver"], LOCAL_DRIVER)),
            "Directory OS driver differs from the reviewed source")
    originals.file(extra["driver"])
    rows = extra["cases"]
    applicable_cases = applicable(target)
    replays = {row["id"]: row for row in rows}
    require(len(rows) == len(replays) and replays.keys() <= set(applicable_cases), "Unexpected or duplicate directory OS case")
    directory = recorded_path(directory)
    parent = originals.path(str(directory))
    aliases = physical_aliases(originals, directory, target, ordinary)
    outcomes = {}
    # Resolve all capture paths and sizes before reading any case-owned originals.
    for case, row in replays.items():
        try:
            require(case not in aliases, "Directory OS raw capture aliases another physical observation")
            require(row["sides"].keys() == set(roles(case)), "Directory OS side inventory differs")
            for role in roles(case):
                side = row["sides"][role]
                require("error" not in side, side.get("error", "Directory OS setup failed"))
                preflight_side(originals, side, parent / case, directory / case, case, role, target)
        except REPLAY_ERRORS as error:
            outcomes[case] = {"status": "invalid", "reason": str(error)}
    for case, row in replays.items():
        if case in outcomes:
            continue
        try:
            relative = fixture(case)
            fixed = identity(ROOT / relative)
            require(same(frozen[relative], fixed), "Directory OS fixture differs from the supplied SDK recipe")
            fixture_ref = {**fixed, "path": str(checkout / relative)}
            require(same_actual_leaf(originals.file(fixture_ref), originals.path(str(checkout)) / relative),
                    "Directory OS fixture original differs from the checkout")
            differences = []
            for role in roles(case):
                side = row["sides"][role]
                command = side["command"]
                argv = oracle if role == "oracle" else product
                require(command["argv"] == [*argv, side["fixture"]["path"]] and same(side["fixture"], fixed),
                        "Directory OS argv or fixture differs from the selected launcher and fixed source")
                originals.file(side["fixture"])
                check_command(originals, command, passed=True)
                check_stdio_cleanup(originals, command, STDIO, target, directory / case / role, command["stdin"])
                verify_differential_execution(command)
                for ref in side["effects"].values():
                    originals.file(ref)
                if not passed(case, role, target, side, originals.file, originals.read):
                    differences.append(role)
            status = "fail" if differences else "pass"
            require(row["status"] == status, "Directory OS raw result changed")
            outcomes[case] = {"status": status, **({"differences": differences} if differences else {})}
        except REPLAY_ERRORS as error:
            outcomes[case] = {"status": "invalid", "reason": str(error)}
    return outcomes
