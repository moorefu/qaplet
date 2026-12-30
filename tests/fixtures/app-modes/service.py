# SPDX-License-Identifier: MIT
"""Exercise a fresh kit's foreground worker. No external manager or registration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor


def verify(kit, *, heartbeat=False):
    image = kit / "service/pulse.com"
    expected = json.loads((kit / "build.json").read_bytes())["service"]["sha256"]
    if hashlib.sha256(image.read_bytes()).hexdigest() != expected:
        raise ValueError("Worker identity mismatch")
    command = [image] if os.name == "nt" else ["bash", image]
    records = []
    for args, code, reason, control in [
        (["--check"], 0, "check", None), (["--fail"], 1, None, None),
        (["--unknown"], 2, None, None), (["--check", "--fail"], 2, None, None),
        (["--control", "--control"], 2, None, None),
        (["--control"], 0, "control", b"stop\n"),
        (["--control"], 0, "control", b"stop\r\n"),
        (["--control"], 0, "control", b"stop\nstop\n"),
        (["--control"], 0, "control", (b"stop\n", b"stop\n")),
        (["--control"], 0, "control", b"stop\r\ninvalid\n"),
        (["--control"], 2, "invalid_control", b"invalid\nstop\n"),
        (["--control"], 2, "invalid_control", b"stop\rX\nstop\n"),
        (["--control"], 2, "invalid_control", b"other\n"),
        *[(["--control"], 2, "invalid_control", b"stop\r"[:n]) for n in range(1, 6)],
        (["--control"], 0, "eof", b""),
        *([([], 0, "SIGTERM", None), ([], 0, "SIGINT", None)] if os.name == "posix" else [])
    ]:
        sample = heartbeat and control == b"stop\n"
        two_lines = isinstance(control, tuple)
        if two_lines:
            control = b"".join(control)
        split = control == b"stop\r\n" or two_lines
        with subprocess.Popen([*command, *args], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
            with ThreadPoolExecutor(1) as pool:
                try:
                    first = pool.submit(p.stdout.readline).result(timeout=8)
                    if reason:
                        ready = json.loads(first)
                        # Windows Cosmopolitan getpid() is a logical identifier.
                        # Stop only the child we launched, never a PID from stdout.
                        if (ready["event"] != "ready" or not isinstance(ready["pid"], int)
                                or ready["pid"] <= 0 or os.name == "posix" and ready["pid"] != p.pid):
                            raise ValueError(("Not the foreground process", ready, p.pid))
                    started = time.monotonic()
                    if sample:
                        first += pool.submit(p.stdout.readline).result(timeout=38)
                    if split:
                        # The first LF is conclusive. A final CR alone must wait.
                        prefix = b"stop\n" if two_lines else control[:-1]
                        p.stdin.write(prefix)
                        p.stdin.flush()
                        if two_lines:
                            # A late second command may encounter a closed pipe.
                            p.wait(timeout=8)
                        else:
                            try:
                                p.wait(timeout=.15)
                            except subprocess.TimeoutExpired:
                                pass
                            else:
                                raise ValueError("Stopped before receiving LF")
                    stop = time.monotonic()
                    if sample and stop - started < 25:
                        raise ValueError("Unexpected early heartbeat")
                    if reason in ("SIGTERM", "SIGINT"):
                        p.send_signal(getattr(signal, reason))
                    out, err = p.communicate(control[len(prefix):] if split else control, timeout=8)
                finally:
                    if p.poll() is None:
                        p.kill()
                        p.wait(timeout=5)
            lines = [json.loads(line) for line in (first + out).splitlines()]
            if p.returncode != code:
                raise ValueError(("Unexpected exit", args, p.returncode, err[:128]))
            if reason:
                health = [{"event": "healthy", "pid": ready["pid"]}] if sample else []
                if err or lines != [ready, *health, {"event": "stopping", "reason": reason},
                                    {"event": "stopped", "pid": ready["pid"]}]:
                    raise ValueError(("Shutdown incomplete", lines, err[:128]))
            elif lines or not (b"startup_failed" if code == 1 else b"Usage") in err:
                raise ValueError(("Missing failure diagnostic", lines, err[:128]))
            records.append(dict(args=args, code=code, native_pid=p.pid, reason=reason,
                                control=control.decode() if control is not None else None,
                                log=lines, error=err.decode().strip(), split=split,
                                health_seconds=round(stop-started, 3) if sample else None,
                                exit_seconds=round(time.monotonic()-stop, 3)))
    return dict(platform=sys.platform, sha256=expected, cases=records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("--heartbeat", action="store_true", help="Also wait for a real 30-second heartbeat")
    args = parser.parse_args()
    print(json.dumps(verify(args.kit.resolve(), heartbeat=args.heartbeat), indent=2))
