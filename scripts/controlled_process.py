#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run local controlled-process regressions in a disposable directory."""
import argparse
import base64
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import zipfile


ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/controlled-process"
FIXTURE = ROOT / "tests/fixtures/controlled-process/run.mjs"
WINDOWS = sys.platform == "win32"


def check(condition, what):
    if not condition:
        raise RuntimeError(what)


def alive(pid):
    if WINDOWS:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = ctypes.c_void_p
        handle = kernel.OpenProcess(0x100000, False, pid)  # SYNCHRONIZE only
        if not handle:
            check(ctypes.get_last_error() == 87, "Cannot verify PID")
            return False
        try:
            status = kernel.WaitForSingleObject(ctypes.c_void_p(handle), 0)
            check(status in (0, 258), "Cannot wait for process")
            return status == 258
        finally:
            check(kernel.CloseHandle(ctypes.c_void_p(handle)), "CloseHandle failed")
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def wait_for_cleanup(work, detached):
    pids = {level: int((work / (level + ".pid")).read_text(encoding="ascii"))
            for level in ("coordinator", "agent", "executor")}
    check(len(set(pids.values())) == 3 and min(pids.values()) > 1, "Invalid fixture identity")
    deadline = time.monotonic() + 3
    while True:
        if sys.platform == "linux":
            # Only this fixture supervisor adopts orphaned grandchildren.
            for level in ("agent", "executor"):
                try:
                    os.waitpid(pids[level], os.WNOHANG)
                except ChildProcessError:
                    pass
        remaining = [name for name, pid in pids.items() if alive(pid)]
        if not remaining:
            break
        check(time.monotonic() < deadline, "Surviving processes: " + repr(remaining))
        time.sleep(.02)
    check((work / "detached.done").exists() == detached, "Unexpected breakaway outcome")
    return pids


def local_wheel(work):
    """Create a minimal pure-Python wheel from literal local source."""
    path = work / "task_fixture-1.0-py3-none-any.whl"
    info = "task_fixture-1.0.dist-info/"
    files = {
        "task_fixture.py": b"status = 'installed'\n",
        info + "METADATA": b"Metadata-Version: 2.1\nName: task-fixture\nVersion: 1.0\n",
        info + "WHEEL": b"Wheel-Version: 1.0\nGenerator: Qaplet\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    entries = []
    with zipfile.ZipFile(path, "x") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
            entries.append(f"{name},sha256={digest},{len(data)}\n")
        archive.writestr(info + "RECORD", "".join(entries) + info + "RECORD,,\n")
    return path


def run(command, expected=0, *, session=False):
    completed = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, timeout=14, cwd=ROOT, check=False, start_new_session=session)
    check(completed.returncode == expected,
          f"exit={completed.returncode}, stderr={completed.stderr[-800:]!r}, stdout={completed.stdout[-300:]!r}")
    return completed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", required=True, type=Path)
    parser.add_argument("--app", type=Path, help="Also verify the compiled example with pip")
    parser.add_argument("--case", action="append", dest="cases")
    options = parser.parse_args()
    if sys.platform == "linux":
        check(ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) == 0, "Cannot enable test subreaper")
    if sys.platform not in ("win32", "linux"):
        raise RuntimeError("This PID oracle targets Windows and Linux only")
    prefix = [] if WINDOWS else ["/bin/bash"]
    tool = options.tool.resolve(strict=True)
    base = [*prefix, tool, "run", "--compat=node"]
    print(json.dumps({"platform": sys.platform, "tool_sha256": hashlib.sha256(tool.read_bytes()).hexdigest()}))
    launcher = [*prefix, options.app.resolve(strict=True)] if options.app else [*base, EXAMPLE / "main.mjs", "--"]
    cases = ["live-finish", "live-cancel", "grace-prototype", "grace-force", "grace-late",
             "quota", "quota-first", "quota-late", "stderr", "cleanup", "cleanup-blocked", "cleanup-runtime",
             "group-locked", "group-setters", "serial", "ordinary", "apply", "grace", "cancel", "timeout", "root-exit", "runtime",
             "flood", "stalled", "sink-failure", "pip"]
    if not WINDOWS:
        cases.extend(["term", "detach", "moved-kill", "moved-term-peer", "moved-kill-peer", "moved-runtime"])
    for action in options.cases or cases:
        check(action in cases, "Unknown case")
        with tempfile.TemporaryDirectory(prefix="qaplet task ") as temp:
            work = Path(temp).resolve()
            start = time.monotonic()
            if action in ("live-finish", "live-cancel"):
                mode = action.split("-")[1]
                completed = run([*base, EXAMPLE / "live.mjs", "--", mode])
                lines = [json.loads(line) for line in completed.stdout.splitlines()]
                result = lines.pop()
                streams = {"stdout": "", "stderr": ""}
                for line in lines:
                    streams[line["stream"]] += line["text"]
                check(streams == {"stdout": "progress 1/2 ✓\nprogress 2/2 ✓\n", "stderr": "note 📝\n"},
                      f"Incorrect UTF-8 progress: {streams!r}")
                check(result["reason"] == ("aborted" if mode == "cancel" else "exit")
                      and result["forced"] == (mode == "cancel"), "Unexpected worker result")
            elif action == "stderr":
                for suffix in (b"\n", b"\r\n", b""):
                    completed = run([*launcher, "3000", "100", sys.executable, "-I", "-c",
                                     f"import sys;sys.stderr.buffer.write(b'progress'+{suffix!r})"])
                    lines = completed.stderr.splitlines()
                    check(len(lines) == 2 and lines[0] == b"progress", f"Joined JSON record: {lines!r}")
                    result = json.loads(lines[-1])
                    check(result["stderrBytes"] == 8 + len(suffix) and result["code"] == 0, "stderr accounting")
            elif action == "pip":
                target = work / "installed package"
                command = [*launcher, "12000", "250", sys.executable, "-I", "-B", "-m", "pip",
                           "--isolated", "--disable-pip-version-check", "--no-cache-dir", "--no-input",
                           "install", "--no-compile", "--no-deps", "--no-index", "--target", target, local_wheel(work)]
                completed = run(command)
                install = run([sys.executable, "-I", "-B", "-c",
                               "import sys;sys.path.insert(0,sys.argv[1]);import task_fixture;print(task_fixture.status)",
                               target])
                check(install.stdout.strip() == b"installed", "Local installation incomplete")
                result = json.loads(completed.stderr.splitlines()[-1])
                check(result["reason"] == "exit" and result["code"] == 0, "Installer result")
            else:
                runtime = action in ("runtime", "cleanup-runtime", "moved-runtime")
                completed = run([*base, FIXTURE, "--", action, sys.executable, EXAMPLE / "worker.py", work],
                                expected=23 if runtime else 0, session=action.startswith("moved-"))
                result = {"runtime_exit": 23} if runtime else json.loads(completed.stdout)
                if action.startswith("quota"):
                    check(not (work / "orphan").exists() and result["detached"] and result["destroyed"]
                          and result["killed"] and not alive(result["pid"]), f"Partial setup leaked: {result}")
                elif action.startswith("moved-"):
                    direct, peer = map(int, (work / "moved").read_text(encoding="ascii").split())
                    check(direct > 1 and not alive(direct) and not (work / "late").exists(), "Moved child survived")
                    check(bool(peer) == action.endswith("-peer"), "Missing original group fixture")
                    if peer:
                        pid, status = os.waitpid(peer, 0)
                        check(pid == peer and os.WIFSIGNALED(status), "Original group member survived")
                    result["exited_pids"] = {"direct": direct, "peer": peer or None}
                elif action != "serial" and not action.startswith(("grace-", "group-")):
                    result["exited_pids"] = wait_for_cleanup(work, action == "detach")
                if action.startswith("cleanup"):
                    check((work / "flushed").exists(), f"Lost descendant cleanup: {result}")
                if action.startswith("cleanup") or action == "root-exit":
                    check(time.monotonic() - start < 4, "Cleanup exceeded grace and bounded native wait")
                if action == "ordinary":
                    check((work / "ordinary.done").exists(), "Default child was accidentally grouped")
                if action == "apply":
                    check((work / "planned-state.txt").read_text(encoding="ascii") == "service=healthy\n",
                          "Missing applied state")
            print(json.dumps({"case": action, "seconds": round(time.monotonic() - start, 3), **result}), flush=True)


if __name__ == "__main__":
    main()
