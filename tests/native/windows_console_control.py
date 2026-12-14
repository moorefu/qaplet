# SPDX-License-Identifier: MIT
"""Raw Win32 control for the supplemental detached Console experiment.

Run on Windows with a new evidence directory as the only argument. The
children use no Qaplet or Cosmopolitan code. All consoles belong to this
fixture, never the caller.
"""
import ctypes
from ctypes import wintypes as W
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve()


def observe(name):
    nt = ctypes.WinDLL("kernel32", use_last_error=True)
    nt.GetStdHandle.argtypes = [W.DWORD]
    nt.GetStdHandle.restype = W.HANDLE
    nt.GetConsoleMode.argtypes = [W.HANDLE, ctypes.POINTER(W.DWORD)]
    nt.GetFileType.argtypes = [W.HANDLE]
    nt.WriteFile.argtypes = [W.HANDLE, W.LPCVOID, W.DWORD, ctypes.POINTER(W.DWORD), W.LPVOID]
    nt.GetConsoleProcessList.argtypes = [ctypes.POINTER(W.DWORD), W.DWORD]
    nt.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, W.LPVOID, W.DWORD, W.DWORD, W.HANDLE]
    nt.CreateFileW.restype = W.HANDLE
    nt.CloseHandle.argtypes = [W.HANDLE]
    out = nt.GetStdHandle(-11)
    count, mode = W.DWORD(), W.DWORD()
    msg = (name + "\n").encode("ascii")
    console = nt.GetConsoleProcessList((W.DWORD * 16)(), 16) > 0
    is_console = bool(nt.GetConsoleMode(out, ctypes.byref(mode)))
    file_type = nt.GetFileType(out)
    wrote = bool(nt.WriteFile(out, msg, len(msg), ctypes.byref(count), None))
    error = 0 if wrote else ctypes.get_last_error()
    new = nt.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)
    opened = new != W.HANDLE(-1).value
    open_error = 0 if opened else ctypes.get_last_error()
    if opened and not nt.CloseHandle(new):
        raise ctypes.WinError(ctypes.get_last_error())
    record = dict(console=console, console_mode=is_console, file_type=file_type, wrote=wrote,
                  written=count.value, error=error, open_conout=opened, open_error=open_error)
    Path(name + ".json").write_text(json.dumps(record), encoding="utf-8")


def leader():
    detached = subprocess.DETACHED_PROCESS
    group = subprocess.CREATE_NEW_PROCESS_GROUP
    with open("CONOUT$", "wb", buffering=0) as console, open("redirected.bin", "xb") as file:
        for name, output, flags in (
            ("attached", console, 0), ("detached", console, detached),
            ("no-console", subprocess.DEVNULL, detached), ("pipe", subprocess.PIPE, detached),
            ("file", file, detached), ("background", subprocess.PIPE, detached | group),
        ):
            child = subprocess.run([sys.executable, "-I", HERE, "--child", name],
                                   stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.PIPE,
                                   creationflags=flags, check=True, timeout=10)
            if child.stderr:
                raise RuntimeError(child.stderr)
            if child.stdout is not None:
                Path(name + ".bin").write_bytes(child.stdout)


def control(directory):
    sys.path.insert(0, str(HERE.parents[2] / "scripts"))
    from native_io_terminal import conpty
    directory.mkdir(parents=True)
    command, output = conpty([sys.executable, "-I", HERE, "--leader"], directory, 75)
    cases = {f.stem: json.loads(f.read_bytes()) for f in directory.glob("*.json")}
    result = dict(command=command, windows=list(sys.getwindowsversion()), observations=cases,
                  scope="Win32 control only. No SDK or APE acceptance.")
    (directory / "control.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    if command["exit_code"] or command["timed_out"] or command["error"] or not all(command["cleanup"].values()):
        raise RuntimeError("Console control did not exit cleanly")
    if set(cases) != {"attached", "detached", "no-console", "pipe", "file", "background"}:
        raise RuntimeError("Incomplete observations")
    for name, row in cases.items():
        if row["console"] != (name == "attached") or row["open_conout"] != row["console"]:
            raise RuntimeError("Unexpected console attachment for " + name)
        if name != "detached" and (not row["wrote"] or row["written"] != len(name) + 1):
            raise RuntimeError("Control write failed for " + name)
    if not cases["attached"]["console_mode"] or "attached" not in output:
        raise RuntimeError("Missing attached control output")
    for name, file in (("pipe", "pipe"), ("file", "redirected"), ("background", "background")):
        if (directory / (file + ".bin")).read_bytes() != (name + "\n").encode():
            raise RuntimeError("Redirected output differs for " + name)
    # The detached console write is the variable being measured.
    print(json.dumps(cases, sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1] == "--child":
        observe(sys.argv[2])
    elif sys.argv[1] == "--leader":
        leader()
    else:
        control(Path(sys.argv[1]).resolve())
