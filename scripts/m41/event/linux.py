"""Sample process resources while the test is waiting for acknowledgement."""
import hashlib
import os
import platform
import subprocess
import sys
import threading
from pathlib import Path

root = Path(sys.argv[1])
loader = sys.argv[2]
print(platform.uname())
expected = {name: sha for sha, name in
            (line.split() for line in (root / "sha256").read_text().splitlines())}
for name in ("minimal", "raw", "event", "uv_poll", "uv_tcp"):
    path = root / (name + ".exe")
    digest = expected[path.name]
    print(path.name, digest, flush=True)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(path)
    with subprocess.Popen([loader, path, "--sample"], stdout=subprocess.PIPE,
                          stdin=subprocess.PIPE) as proc:
        timer = threading.Timer(10, proc.kill)
        timer.start()
        passed = name == "minimal"
        try:
            for line in proc.stdout:
                print(line.decode().strip())
                if line.startswith(b"phase "):
                    base = Path("/proc") / str(proc.pid)
                    fds = list((base / "fd").iterdir())
                    print("fds=", len(fds), "threads=", len(os.listdir(base / "task")),
                          [os.readlink(fd) for fd in fds if int(fd.name) > 2])
                    proc.stdin.write(b"x")
                    proc.stdin.flush()
                if line.strip() == b"PASS rounds=3":
                    passed = True
            print("exit=", proc.wait())
            if proc.returncode or not passed:
                raise RuntimeError(name)
        finally:
            if proc.poll() is None:
                proc.kill()
            timer.cancel()
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(path)
