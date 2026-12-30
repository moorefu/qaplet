# SPDX-License-Identifier: MIT
"""Exercise one supplied Installer + application-mode builder. No compiler required."""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zipfile


def exercise(cli, root):
    def run(*args, rejection=None, launch=False, usage=False):
        exe = root / "a.com" if launch else cli
        shell = [] if os.name == "nt" else ["bash"]
        proc = subprocess.run([*shell, exe, *args], cwd=root, timeout=60, capture_output=True)
        if usage:
            if proc.returncode != 2 or proc.stdout or proc.stderr.splitlines() != [b"qaplet: INVALID_ARGUMENT"]:
                raise ValueError(("Expected one usage diagnostic", args, proc.returncode, proc.stderr[:250]))
            return
        if (proc.returncode != int(rejection is not None) or
                (rejection is not None and (proc.stdout or rejection not in proc.stderr))):
            raise ValueError((args, proc.returncode, proc.stdout[:250], proc.stderr[:250]))
        return proc.stdout

    app = root / "app"
    app.mkdir()
    (app / "main.mjs").write_text("""import {openResource} from 'qaplet:fs';
import {writeFileSync} from 'node:fs';
import index from './asset-index.mjs';
async function check(group) {
  const file = await openResource(group, 'data');
  try { return [file.info.external, (await file.readAt(65535n, 2)).toString('hex')]; }
  finally { await file.close(); }
}
const result = [await check(index)];
if (index.sidecar) result.push(await check(index.sidecar));
writeFileSync('receipt.json', JSON.stringify(result));
""", encoding="ascii", newline="\n")
    (root / "inside").write_bytes(bytes(65535) + b"AB")
    (root / "outside").write_bytes(bytes(65535) + b"XY")
    exe = root / "a.com"
    expected = [[False, "4142"]]
    for resource in ("embedded", "external", "mixed"):
        if resource == "external":
            run("pack", "app", "--store", "outside", "-o", "a.qjb")
            run("verify", "a.qjb", "--assets")
            inputs = ["a.qjb"]
            expected = [[True, "5859"]]
        else:
            inputs = ["app", "--store", "inside"]
            if resource == "mixed":
                inputs += ["--external", "outside"]
                expected = [[False, "4142"], [True, "5859"]]
            inputs += ["--entry", "main.mjs"]
        for mode in ("default", "cli", "service", "gui"):
            choose = [] if mode == "default" else ["--mode", mode]
            run("compile", *inputs, *choose, "-o", "a.com")
            raw = exe.read_bytes()
            pos = struct.unpack_from("<I", raw, 60)[0] + 92
            if mode == "default":
                original = raw
            baseline = bytearray(original)
            if mode == "gui":
                struct.pack_into("<H", baseline, pos, 2)
            if raw != baseline or struct.unpack_from("<H", original, pos)[0] != 3:
                raise ValueError("Mode changed data outside the validated subsystem")
            with zipfile.ZipFile(exe) as archive:
                archive.read("qaplet/app.qjb")
            run(launch=True)
            receipt = root / "receipt.json"
            if json.loads(receipt.read_bytes()) != expected:
                raise ValueError("Resource combination returned incorrect bytes")
            receipt.unlink()
            if resource != "external":
                run("inspect", "a.com", "--assets", "--json")
                run("verify", "a.com", "--assets")
                if mode == "gui":
                    bad = bytearray(raw)
                    bad[pos + 2] ^= 1
                    (root / "bad.com").write_bytes(bad)
                    run("verify", "bad.com", "--assets", rejection=b"Expected matching APE host")
                    (root / "bad.com").unlink()
            print(json.dumps(dict(mode=mode, resource=resource, sha256=hashlib.sha256(raw).hexdigest())), flush=True)
            exe.unlink()
            if resource == "mixed":
                (root / "assets.qap").unlink()
        if resource == "external":
            (root / "assets.qap").unlink()
    for layout in ([], ["--store", "inside"], ["--store", "inside", "--external", "outside"]):
        for verb, flags in (("pack", ["--mode", "gui"]), ("compile", ["--mode", "invalid"]),
                            ("compile", ["--mode"]), ("compile", ["--mode", "gui", "--mode", "cli"])):
            run(verb, "app", *layout, *flags, "-o", "bad.qjb", usage=True)
            if (root / "bad.qjb").exists() or (root / "assets.qap").exists():
                raise ValueError("Invalid options left an output")
    for options in ([], ["--entry", "main.mjs"], ["--external", "outside"]):
        run("compile", "app", "--store", "missing", *options, "--mode", "bogus", "-o", "out.com", usage=True)
    # A failed delegated pack remains a STORE error even if it reports usage.
    for mode in ([], ["--mode", "gui"]):
        run("compile", "app", "--store", "inside", "--entry", "-bad", *mode, "-o", "out.com",
            rejection=b"INVALID_ARGUMENT")
    for flags in (["--bad", "file"], ["--entry"], ["--entry", "main.mjs", "--entry", "main.mjs"]):
        run("compile", "app", "--store", "inside", *flags, "-o", "out.com", rejection=b"Expected --store file")
    if (root / "out.com").exists() or (root / "assets.qap").exists():
        raise ValueError("Invalid STORE options left an output")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        exercise(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
