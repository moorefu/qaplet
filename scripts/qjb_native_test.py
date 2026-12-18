# SPDX-License-Identifier: MIT
"""Compare the native builder to the Python reference on trusted local inputs."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import qjb
import qjb_preview
from foundation import ROOT


def exercise(build, cache, cwd):
    def tool(*args, fail=None, split=False):
        exe = "split/qaplet.com" if split else "qaplet.com"
        cmd = [str(cwd / exe)] if os.name == "nt" else ["/bin/bash", "./" + exe]
        proc = subprocess.run([*cmd, *args], cwd=cwd, timeout=15, capture_output=True,
                              stdin=subprocess.DEVNULL, env=env)
        if fail is None:
            if proc.returncode or proc.stderr or proc.stdout:
                raise RuntimeError((args, proc.returncode, proc.stdout, proc.stderr))
        elif proc.returncode != 1 or fail not in proc.stderr:
            raise RuntimeError((args, proc.returncode, proc.stderr))

    env = dict(os.environ, PATH="", HOME=str(cwd), TMPDIR=str(cwd))
    if os.name != "nt":
        (cwd / "tools").mkdir()
        for name in ("uname", "mkdir", "dd", "gzip", "chmod", "mv"):
            (cwd / "tools" / name).symlink_to(shutil.which(name))
        env["PATH"] = str(cwd / "tools")
    (cwd / "split").mkdir()
    for source, target in [("qaplet-one.com", "qaplet.com"), ("app-host.com", "split/app-host.com"),
                           ("qaplet.com", "split/qaplet.com")]:
        shutil.copyfile(build / source, cwd / target)
        (cwd / target).chmod(0o755)

    source = cwd / "example source"
    source.mkdir()
    entry = "commander-transform.mjs"
    shutil.copyfile(ROOT / "examples" / entry, source / entry)
    opts = ["--npm", "commander", "--npm-cache", str(cache)]
    ref = cwd / "reference.qjb"
    qjb.pack_entry(source, ref, ["commander"], cache, relative=entry)
    qjb_preview.compile_app(build / "app-host.com", ref, cwd / "reference.com")
    tool("pack", source, *opts, "-o", cwd / "native.qjb")
    tool("pack", source, "--npm", "commander", "--tgz", cache / "commander-15.0.0.tgz",
         "-o", "tgz.qjb")
    tool("compile", source, *opts, "-o", cwd / "direct.com")
    tool("compile", "native.qjb", "-o", "external.com", split=True)
    for name in ("native.qjb", "tgz.qjb", "direct.com", "external.com"):
        if (cwd / name).read_bytes() != ref.with_suffix(Path(name).suffix).read_bytes():
            raise RuntimeError("Native output differs: " + name)

    tool("pack", source, "--npm", "commander", "--npm-cache", "absent", "-o", "bad",
         fail=b"commander@15.0.0")
    tool("pack", source, "-o", source / "bad", fail=b"inside source")
    tool("pack", source, "--entry", "app/" + entry, "-o", "bad", fail=b"ERR_QJB_MANIFEST")
    # The app.json metadata cap does not apply to ordinary application files.
    for name, data in [("padded", b"{}".ljust(65537)),
                       ("large", b'{"description":"' + b"a" * (9 << 20) + b'"}')]:
        (source / "package.json").write_bytes(data)
        tool("pack", source, "-o", name + ".qjb")
        reference = cwd / (name + "-ref.qjb")
        qjb.pack(source, reference, entry)
        if (cwd / (name + ".qjb")).read_bytes() != reference.read_bytes():
            raise RuntimeError("Large package.json changed during packing")
    (source / "package.json").write_text('{"dependencies":{"missing":"1.2.3"}}')
    tool("pack", source, "-o", "bad", fail=b"missing@1.2.3")
    (source / "package.json").write_text('{"dependencies":{"commander":"15.0.0"}}')
    tool("pack", source, *opts, "-o", "declared.qjb")
    tool("pack", source, *opts, "-o", "native.qjb", fail=b"Cannot publish")
    if (cwd / "native.qjb").read_bytes() != ref.read_bytes():
        raise RuntimeError("Overwrote an existing package")
    (cwd / "split/app-host.com").write_bytes(b"wrong host")
    tool("compile", ref, "-o", "bad", fail=b"mismatched", split=True)
    if os.name != "nt":
        (cwd / "x:").symlink_to(source, target_is_directory=True)
        tool("pack", "x:/.", "-o", "bad", fail=b"invalid source component")
    if (cwd / "bad").exists() or list(cwd.rglob("*.tmp.*")):
        raise RuntimeError("Failed build left an output or temporary file")
    print("Native pack and both compile paths match Python. Negative cases passed.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    parser.add_argument("--npm-cache", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="native build ") as scratch:
        exercise(args.build.resolve(), args.npm_cache.resolve(), Path(scratch))
