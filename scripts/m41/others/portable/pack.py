"""Use the supplied Qaplet checkout's verified helper recipe in scratch."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys

baseline, cache, out = map(Path, sys.argv[1:])
sys.path.insert(0, str(baseline / "scripts"))
import build_ape

work = Path.cwd()
logs = out / "raw" / "helpers"
logs.mkdir()
args = argparse.Namespace(helper_source_cache=cache / "sources/ape-loader",
                          build_dir=work, compile_timeout=45, timeout=15)
report = {"report_id": "m41", "commands": []}
tree = work / "tc"

def run(record, directory, label, argv, timeout, *rest):
    # subprocess has no shell fallback for APE tools on WSL without binfmt.
    exe = Path(argv[0])
    if exe.is_absolute():
        with exe.open("rb") as stream:
            if stream.read(2) == b"MZ":
                argv = [tree / "bin/ape-x86_64.elf", *argv]
    return build_ape.run(record, directory, label, argv, timeout, *rest)


helpers = build_ape.ape_helpers.prepare(args, report, logs, tree, run)
loader = Path(helpers["loader"]["path"])
shutil.copy2(loader, out / "bin/ape-aarch64.elf")
shutil.copy2(baseline / "third_party/ape-helpers/LICENSE", out / "licenses/ape-helpers.txt")
for name in ("minimal", "poll", "libev", "cares", "both"):
    dest = work / (name + ".com")
    arm = work / (name + ".aarch64.elf")
    build_ape.ape_helpers.loads(arm.read_bytes(), require_arm64=True)
    run(report, logs, name + "-pack", [
        helpers["packer"]["path"], "-V", "-1", "-l", tree / "bin/ape-x86_64.elf",
        "-l", loader, "-M", tree / "bin/ape-m1.c", "-o", dest,
        work / (name + ".com.dbg"), arm], 15, work, dict(os.environ))
    run(report, logs, name + "-pecheck", [tree / "bin/pecheck", dest], 15, work)
(out / "raw/helpers.json").write_text(json.dumps(report, indent=2) + "\n")
