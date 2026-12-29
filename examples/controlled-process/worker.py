# SPDX-License-Identifier: MIT
"""A local three-level job. It changes no machine configuration."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path


def main(action, work, level="coordinator"):
    if action in ("cancel", "timeout", "runtime", "sink-failure", "stalled", "root-exit"):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    root = Path(work)
    with (root / (level + ".pid")).open("x", encoding="ascii") as marker:
        marker.write(str(os.getpid()))
    if level == "executor":
        if action == "apply":
            (root / "planned-state.txt").write_text("service=healthy\n", encoding="ascii")
            print("verified", flush=True)
            return 0
        if action.startswith("cleanup"):
            (root / "ready").touch()
        print("ready", flush=True)
        print("executor waiting", file=sys.stderr, flush=True)
        if action.startswith("cleanup"):
            deadline = time.monotonic() + 5
            while not (root / "stopping").exists():
                if time.monotonic() > deadline:
                    return 7
                time.sleep(.01)
            time.sleep(.20)
            (root / "flushed").touch()
            if action in ("cleanup-blocked", "cleanup-runtime"):
                time.sleep(12)
        elif action == "ordinary":
            time.sleep(.5)
            (root / "ordinary.done").touch()
        elif action == "detach":
            time.sleep(1)
            (root / "detached.done").touch()
        elif action == "flood":
            for _ in range(512):
                sys.stdout.buffer.write(b"a" * 8192)
                sys.stderr.buffer.write(b"b" * 8192)
            sys.stdout.buffer.write(b"done\n")
            sys.stderr.buffer.write(b"end\n")
        elif action == "grace":
            return 0 if sys.stdin.readline() == "stop\n" else 2
        else:
            time.sleep(15)  # finite even if the controller under test fails
        return 0
    next_level = "agent" if level == "coordinator" else "executor"
    child = subprocess.Popen([sys.executable, "-I", "-B", __file__, action, work, next_level],
                             start_new_session=action == "detach" and next_level == "executor")
    if level == "coordinator" and action.startswith("cleanup"):
        deadline = time.monotonic() + 6
        while not (root / "ready").exists():
            if time.monotonic() > deadline:
                return 8
            time.sleep(.01)
        if sys.stdin.readline() != "stop\n":
            return 3
        (root / "stopping").touch()
        return 0
    if level == "coordinator" and action in ("root-exit", "detach", "ordinary"):
        end = time.monotonic() + 6
        while not (root / "executor.pid").exists():
            if time.monotonic() >= end:
                return 88
            time.sleep(.01)
        return 17
    return child.wait(timeout=20)


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:]))
