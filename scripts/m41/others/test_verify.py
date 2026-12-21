"""Replay a successful matrix, corrupting only temporary copies of host logs."""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

root = Path(sys.argv[1]).resolve()
verify = Path(__file__).with_name("verify.py")
hosts = ("linux", "windows", "arm64-4k", "arm64-64k")


def replay(directory, expected=None):
    run = subprocess.run([sys.executable, "-B", verify, directory],
                         capture_output=True, text=True)
    if expected is None:
        run.check_returncode()
    elif run.returncode != 1 or run.stderr.strip() != "Mismatch in " + expected:
        raise AssertionError((expected, run.returncode, run.stderr))


with tempfile.TemporaryDirectory(dir=root.parent) as tmp:
    raw = Path(tmp) / "raw"
    raw.mkdir()
    shutil.copytree(root / "bin", Path(tmp) / "bin")
    for filename in ["apes.sha256", *(h + ".log" for h in hosts)]:
        shutil.copy(root / "raw" / filename, raw)
    replay(tmp)
    for host in hosts:
        log = raw / (host + ".log")
        original = log.read_text()
        reason = host + " execution digests and exits"
        marks = list(re.finditer(r"^(\w+\.com (?:pre|post)=)([0-9a-f]{64})$", original, re.M))
        if len(marks) != 10:
            raise AssertionError(host)
        for mark in marks:
            i = mark.start(2)
            log.write_text(original[:i] + ("1" if original[i] == "0" else "0") + original[i+1:])
            replay(tmp, reason)
            print(host, mark[1][:-1], "rejected")
        log.write_text(re.sub(r" (?:pre|post)=[0-9a-f]{64}", "", original))
        replay(tmp, reason)
        print(host, "filename-only rejected")
        log.write_text(original)
    replay(tmp)
    print("PASS 40 digest changes and 4 filename-only logs rejected")
