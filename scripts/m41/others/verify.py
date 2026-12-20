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


manifest = {}
for line in (raw / "apes.sha256").read_text().splitlines():
    match = re.fullmatch(r"([0-9a-f]{64})  (\w+\.com)", line)
    check(match, "manifest format")
    digest, filename = match.groups()
    check(filename not in manifest, "duplicate " + filename)
    manifest[filename] = digest
check(set(manifest) == {n + ".com" for n in names}, "APE set")
sizes = {}
for name in names:
    f = root / "bin" / (name + ".com")
    check(hashlib.sha256(f.read_bytes()).hexdigest() == manifest[f.name], name)
    sizes[name] = f.stat().st_size
    print(name, sizes[name], "delta_minimal", sizes[name] - sizes["minimal"],
          "delta_poll", sizes[name] - sizes.get("poll", sizes[name]) if name != "minimal" else "-")

for host in ("linux", "windows", "arm64-4k", "arm64-64k"):
    log = (raw / (host + ".log")).read_text()
    windows = host == "windows"
    cpu = "aarch64" if host.startswith("arm64") else "x86_64"
    if cpu == "aarch64":
        page = "4096" if host == "arm64-4k" else "65536"
        check("M41_ARM_PASS" in log and page in log.splitlines(), host)
    # Only execution boundaries count, never staging checks.
    lines = log.splitlines()
    order = list(manifest) if windows else [n + ".com" for n in names]
    expected = [marker for f in order for marker in
                (f + " pre=" + manifest[f], "exit=0", f + " post=" + manifest[f])]
    indices = [i for i, line in enumerate(lines)
               if re.match(r"\S+\.com (pre|post)=|exit=", line)]
    check([lines[i] for i in indices] == expected, host + " execution digests and exits")
    for offset, file in enumerate(order):
        name = file[:-4]
        label = host + "/" + name
        start, end, post = indices[offset * 3:offset * 3 + 3]
        check(post == end + 1, label + " post")
        block = "\n".join(lines[start + 1:end])
        if name == "minimal":
            continue
        check("cpu=" + cpu in block and block.count("PASS packets=") == 2, label)
        backend = "libev=4.33 backend=poll mask=2" if name in ("libev", "both") else "backend=poll direct"
        check(block.count(backend) == 2, label + " backend")
        if name in ("cares", "both"):
            events = re.findall(r"callback=(\d+)|sample (query)", block)
            check(events == [("1", ""), ("2", ""), ("", "query"), ("3", "")] * 2,
                  label + " query checkpoint before cancellation")
            for marker in ("sysconfig=skipped", "cares=1.34.6 threadsafe=0 server=127.0.0.1:",
                           "callback=1 status=0 timeouts=0", "m41.test=127.0.0.42",
                           "callback=2 status=12 timeouts=1", "callback=3 status=24 timeouts=0",
                           "adds=3 removes=3 callbacks=3", "PASS packets=2"):
                check(block.count(marker) == 2, label + " " + marker)
        samples = re.findall(r"sample (\w+) threads=(\d+) (?:fds|handles)=(\d+)", block)
        phases = ["loop", "server"] + (["channel", "query"] if name in ("cares", "both") else []) + ["end"]
        check([s[0] for s in samples] == ["start"] + phases * 2, label + " phases")
        print(label, "threads", sorted({s[1] for s in samples}),
              "handles" if windows else "fds", " ".join(s[0] + "=" + s[2] for s in samples))
print("PASS 5 APEs x 4 environments")
