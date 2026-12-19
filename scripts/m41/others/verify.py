"""Check the short local matrix and print observations from the raw logs."""
from pathlib import Path
import hashlib
import re
import sys

root = Path(sys.argv[1])
raw = root / "raw"
names = ("minimal", "poll", "libev", "cares", "both")


def check(ok, message):
    if not ok:
        raise SystemExit("Mismatch in " + message)


manifest = {line.split()[1]: line.split()[0]
            for line in (raw / "apes.sha256").read_text().splitlines()}
check(set(manifest) == {n + ".com" for n in names}, "APE set")
sizes = {}
for name in names:
    f = root / "bin" / (name + ".com")
    check(hashlib.sha256(f.read_bytes()).hexdigest() == manifest[f.name], name)
    sizes[name] = f.stat().st_size
    print(name, sizes[name], "delta_minimal", sizes[name] - sizes["minimal"],
          "delta_poll", sizes[name] - sizes.get("poll", sizes[name]) if name != "minimal" else "-")

for host in ("linux", "windows-prefill", "arm64", "read-test/raw/windows"):
    if host.startswith("read-test"):
        log = (root / (host + ".log")).read_text()
        manifest = {line.split()[1]: line.split()[0] for line in
                    (root / "read-test/raw/apes.sha256").read_text().splitlines()}
        for name in names:
            f = root / "read-test/bin" / (name + ".com")
            check(hashlib.sha256(f.read_bytes()).hexdigest() == manifest[f.name], str(f))
    else:
        log = (raw / (host + ".log")).read_text()
    windows = "windows" in host
    cpu = "aarch64" if host.startswith("arm64") else "x86_64"
    if cpu == "aarch64":
        page = "4096"
        check("M41_ARM_PASS" in log and page in log.splitlines(), host)
    for name in names:
        label = host + "/" + name
        file = name + ".com"
        header = file + (" sha256=" + manifest[file] if windows else "")
        check("\n" + header + "\n" in log, label)
        if not windows:
            check(log.count(file + ": OK") >= 2, label + " hash")
        block, rc, _ = log.split("\n" + header + "\n", 1)[1].partition("exit=")
        check(rc and _.startswith("0\n"), label + " exit")
        if name == "minimal":
            continue
        check("cpu=" + cpu in block and block.count("PASS packets=") == 1, label)
        backend = "libev=4.33 backend=poll mask=2" if name in ("libev", "both") else "backend=poll direct"
        check(block.count(backend) == 1, label + " backend")
        if name in ("cares", "both"):
            for marker in ("sysconfig=skipped", "cares=1.34.6 threadsafe=0 server=127.0.0.1:",
                           "callback=1 status=0 timeouts=0", "m41.test=127.0.0.42",
                           "callback=2 status=12 timeouts=1", "callback=3 status=24 timeouts=0",
                           "adds=3 removes=3 callbacks=3", "PASS packets=2"):
                check(block.count(marker) == 1, label + " " + marker)
        if host == "windows-prefill":
            print(label, "PASS")
            continue
        samples = re.findall(r"sample (\w+) threads=(\d+) (?:fds|handles)=(\d+)", block)
        phases = ["loop", "server"] + (["channel", "query"] if name in ("cares", "both") else []) + ["end"]
        check([s[0] for s in samples] == ["start"] + phases, label + " phases")
        print(label, "threads", sorted({s[1] for s in samples}),
              "handles" if windows else "fds", " ".join(s[0] + "=" + s[2] for s in samples))
print("PASS 5 APEs x 3 environments plus Windows sample build")
