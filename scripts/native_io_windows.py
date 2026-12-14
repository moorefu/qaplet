# SPDX-License-Identifier: MIT
"""Supplemental Windows ABI checks for the existing Ubuntu native-io APE."""
import ctypes
from ctypes import wintypes as W
from dataclasses import dataclass
import json
import re
import shutil

from build_ape import BuildError, identity, run
from foundation import sha256
from native_io_terminal import conpty


def filesystem(kernel, directory):
    volume = ctypes.create_unicode_buffer(32768)
    name = ctypes.create_unicode_buffer(256)
    if not kernel.GetVolumePathNameW(str(directory), volume, len(volume)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.GetVolumeInformationW(volume.value, None, 0, None, None, None, name, len(name)):
        raise ctypes.WinError(ctypes.get_last_error())
    return {"volume": volume.value, "filesystem": name.value}


@dataclass(frozen=True)
class RenameScenario:
    hold_source: bool
    share_delete: bool

    @property
    def share_mask(self):
        return 1 | 2 | (4 if self.share_delete else 0)

    @property
    def name(self):
        return "rename-" + ("source" if self.hold_source else "target") + ("-shared" if self.share_delete else "-denied")


def rename_probe(kernel, directory, invoke, scenario):
    directory.mkdir()
    source, target = directory / "new.tmp", directory / "target.dat"
    source.write_bytes(b"new")
    target.write_bytes(b"old")
    held = source if scenario.hold_source else target
    # Keep the handle in this process, independent of the APE's descriptor table.
    share = scenario.share_mask
    kernel.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, W.LPVOID, W.DWORD, W.DWORD, W.HANDLE]
    kernel.CreateFileW.restype = W.HANDLE
    kernel.ReadFile.argtypes = [W.HANDLE, W.LPVOID, W.DWORD, ctypes.POINTER(W.DWORD), W.LPVOID]
    kernel.CloseHandle.argtypes = [W.HANDLE]
    handle = kernel.CreateFileW(str(held), 0x80000000, share, None, 3, 0, None)
    if handle == W.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        record, = invoke(directory.name, "--win-rename", directory)
        buf, length = ctypes.create_string_buffer(16), W.DWORD()
        if not kernel.ReadFile(handle, buf, len(buf), ctypes.byref(length), None):
            raise ctypes.WinError(ctypes.get_last_error())
        record.update(held=held.name, share_mask=share, handle=buf.raw[:length.value].decode("ascii"),
                      source=source.read_text("ascii") if source.exists() else None,
                      target=target.read_text("ascii"))
    finally:
        if not kernel.CloseHandle(handle):
            raise ctypes.WinError(ctypes.get_last_error())
    return record


def replacement_matches(actual, scenario):
    if (actual["held"] != ("new.tmp" if scenario.hold_source else "target.dat") or
            actual["share_mask"] != scenario.share_mask):
        return False
    if actual["handle"] != ("new" if scenario.hold_source else "old"):
        return False
    if scenario.share_delete:
        return (actual["rc"], actual["errno"], actual["source"], actual["target"]) == (0, 0, None, "new")
    # Cosmopolitan errno values, independent of Python's Windows CRT.
    return (actual["rc"] == -1 and actual["errno"] in (13, 16) and
            (actual["source"], actual["target"]) == ("new", "old"))


def validate(args, report, directory, artifact):
    if (report["host"]["os"], report["host"]["execution_arch"]) != ("Windows", "x86_64"):
        raise BuildError("Windows x64 host required for the NTFS and ConPTY probes", "blocked")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    report["storage"] = filesystem(kernel, directory)
    if report["storage"]["filesystem"] != "NTFS":
        raise BuildError("The Windows rename fixture requires a measured NTFS volume", "blocked")
    executable = directory / "native-io.exe"
    shutil.copyfile(args.artifact, executable)
    if sha256(executable) != artifact["sha256"]:
        raise BuildError("Windows ABI probe differs from verified producer")

    def invoke(label, mode, work):
        _, output, _ = run(report, directory, label, [executable, mode], args.timeout, cwd=work)
        return [json.loads(line) for line in output.splitlines()]

    def observe(name, actual, passed):
        report["cases"].append({"case_id": name, "actual": actual, "status": "pass" if passed else "fail"})

    for hold_source in (False, True):
        for shared in (False, True):
            scenario = RenameScenario(hold_source=hold_source, share_delete=shared)
            actual = rename_probe(kernel, directory / scenario.name, invoke, scenario)
            observe(scenario.name, actual, replacement_matches(actual, scenario))
    for kind in ("tcp", "udp"):
        actual, = invoke(kind, "--win-" + kind, directory)
        local, client, remote = actual["ports"]
        observe(kind, actual, actual["valid"] == 1 and actual["lengths"] == [16] * 3 and
                0 < local <= 65535 and 0 < client == remote <= 65535)
    thread, = invoke("thread", "--win-thread", directory)
    observe("thread", thread, thread == {"setname": 0, "named": 1})
    pipes = directory / "redirected"
    pipes.mkdir()
    command, output, _ = run(report, directory, "detached-pipe", [executable, "--win-pipe"],
                             args.timeout, cwd=pipes, expected=None)
    observe("detached-pipe", output, command["exit_code"] == 0 and not command["timed_out"] and
            output.split() == ["QAPLET-DETACHED", "QAPLET-GRANDCHILD"])
    command, output = conpty([executable, "--win-console"], directory, args.timeout)
    report["commands"].append(command)
    report["session_logs"] = {kind: identity(path) for kind, path in
                              (("pipe", pipes / "session.log"), ("console", directory / "session.log"))
                              if path.is_file()}
    # Remove ConPTY's OSC title sequences. The byte-exact log is retained.
    output = re.sub(r"\x1b\]0;[^\x07]*\x07", "", output)
    observe("detached-console", output, command["exit_code"] == 0 and not command["timed_out"] and
            not command["error"] and all(command["cleanup"].values()) and
            output.split() == ["QAPLET-LEADER", "QAPLET-DETACHED", "QAPLET-GRANDCHILD"])
    if any(case["status"] != "pass" for case in report["cases"]):
        raise BuildError("Windows ABI observation differs from expected semantics")
    report.update(status="pass", reason="Supplemental NTFS, socket, pthread and detached Console probes passed")
