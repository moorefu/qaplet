# SPDX-License-Identifier: MIT
"""Short consumer test for trusted development builds of the Commander example."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile

import qjb


def check(command, directory, env, code, stdout=b"", error=b""):
    result = subprocess.run(command, cwd=directory, env=env, timeout=15, capture_output=True,
                            stdin=subprocess.DEVNULL)
    if (result.returncode != code or result.stdout != stdout or
            (error not in result.stderr if error else result.stderr)):
        raise RuntimeError((command, result.returncode, result.stdout, result.stderr))
    print(command[1:], code, result.stdout or result.stderr)


def exercise(build, cwd, standalone):
    win = os.name == "nt"
    env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "COMSPEC") if key in os.environ}
    env.update(PATH="", TMPDIR=str(cwd), TEMP=str(cwd), TMP=str(cwd), HOME=str(cwd), LANG="C.UTF-8")
    image = cwd / "test app.com"
    shutil.copyfile(build / ("my-app.com" if standalone else "qaplet.com"), image)
    image.chmod(0o755)
    digest = hashlib.sha256(image.read_bytes()).hexdigest()
    print("standalone" if standalone else "external", digest, flush=True)
    command = [str(image)]
    if not win:
        tools = cwd / "tools"
        tools.mkdir()
        for utility in ("uname", "mkdir", "dd", "gzip", "chmod", "mv"):
            (tools / utility).symlink_to(shutil.which(utility))
        env["PATH"] = str(tools)
        # WSL may intercept the MZ header before Bash gets ENOEXEC.
        # Select the embedded Linux loader without changing host binfmt.
        if "microsoft" in os.uname().release.lower():
            command = ["/bin/bash", "./test app.com"]
        else:
            command = ["/bin/bash", "-c", 'exec "$@"', "shell", "./test app.com"]
    if not standalone:
        shutil.copyfile(build / "commander.qjb", cwd / "example.qjb")
        command.extend(["run", "example.qjb", "--"])
    (cwd / "input.txt").write_bytes(b"Hello Qaplet!\n")
    check(command + ["--source", "input.txt", "--output", "upper case.txt"], cwd, env, 0, b"converted\n")
    if (cwd / "upper case.txt").read_bytes() != b"HELLO QAPLET!\n":
        raise RuntimeError("Commander output differs")
    check(command + ["--version"], cwd, env, 0, b"1.0.0\n")
    check(command, cwd, env, 1, error=b"required option")
    check(command + ["-s", "absent.txt", "-o", "dest"], cwd, env, 2, error=b"ENOENT")
    if (cwd / "dest").exists() or hashlib.sha256(image.read_bytes()).hexdigest() != digest:
        raise RuntimeError("unexpected output or modified APE")
    # Keep source assets out of the consumer cwd. The same URL operations must
    # work with both the external mount and the embedded application.
    with tempfile.TemporaryDirectory() as source:
        root = Path(source)
        shutil.copyfile(Path(__file__).resolve().parents[1] / "tests/fixtures/qjb-resources/main.mjs",
                        root / "main.mjs")
        assets = root / "assets"
        (assets / "nested").mkdir(parents=True)
        (assets / "nested/a.txt").write_bytes(b"alpha")
        (assets / "nested/b.txt").write_bytes(b"beta")
        (assets / "nested/blocks.bin").write_bytes(bytes(range(256)) * 64)
        (assets / "hello world.txt").write_bytes(b"Hello {{name}}!\n")
        (assets / "payload.bin").write_bytes(bytes([0, 255, 128, 65]))
        package = cwd / "resources.qjb"
        qjb.pack(root, package)
        if standalone:
            import qjb_preview
            qjb_preview.compile_app(build / "app-host.com", package, cwd / "resources.com")
            package.unlink()
    args = list(command if standalone else command[:-3])
    if standalone:
        args[-1] = "./resources.com" if not win else str(cwd / "resources.com")
    else:
        args.extend(["run", "resources.qjb", "--"])
    check(args, cwd, env, 0, b"QJB resources OK\n")
    if (cwd / "result.txt").read_bytes() != b"Hello Qaplet!\n":
        raise RuntimeError("Resource template output differs")
    if standalone:
        check(command, cwd, dict(env, COSMOPOLITAN_INIT_ZIPOS="elsewhere"), 1, error=b"ZipOS")
        return
    cli = command[:-3]
    package = cwd / "example.qjb"
    result = subprocess.run([*cli, "inspect", package.name, "--json"], cwd=cwd, env=env,
                            timeout=15, capture_output=True, stdin=subprocess.DEVNULL, check=True)
    if result.stderr or json.loads(result.stdout) != qjb.verify(package):
        raise RuntimeError("Native inspect differs from Python")
    check(cli + ["verify", package.name, "--portable"], cwd, env, 0,
          b"verified 'app/commander-transform.mjs' (16 members, unsigned); static checks only, application not executed\n")
    check(cli + ["verify", package.name, "--json"], cwd, env, 2, error=b"INVALID_ARGUMENT")
    for verb, option in (("inspect", "--json"), ("verify", "--portable")):
        check(cli + [verb, option], cwd, env, 2, error=b"INVALID_ARGUMENT")
    content = bytearray(package.read_bytes())
    content[content.index(b"Convert a UTF-8")] ^= 1
    package.write_bytes(content)
    for verb in ("verify", "inspect"):
        check(cli + [verb, package.name], cwd, env, 1, error=b"ERR_QJB_INTEGRITY")
    check(command + ["--version"], cwd, env, 1, error=b"Invalid or unsupported QJB")
    source = cwd / "source"
    source.mkdir()
    (source / "main.mjs").write_text(
        "import value from './a+b.mjs'; import same from './a%2Bb.mjs';"
        "if (value !== same) throw Error('module identity'); console.log(value.label,import.meta.url);")
    (source / "a+b.mjs").write_text("import label from './lib.cjs'; export default {label};")
    (source / "lib.cjs").write_text("module.exports=require('./lib/');")
    (source / "lib").mkdir()
    (source / "lib/index.js").write_text("module.exports=require('../data.json').value;")
    (source / "data.json").write_text('{"value":"mounted"}')
    (source / "package.json").write_text(r'{"description":"\\u0000"}')
    qjb.pack(source, package)
    check(command, cwd, env, 0, b"mounted qjb://0000000000000001/app/main.mjs\n")
    (source / "main.mjs").write_text(
        "import {writeFile} from 'node:fs/promises';"
        "try { await writeFile(import.meta.url, 'unexpected'); } catch(e) { console.log(e.code); }")
    qjb.pack(source, package)
    check(command, cwd, env, 0, b"EROFS\n")
    (source / "main.mjs").write_text("import './absent.mjs';")
    qjb.pack(source, package)
    (cwd / "absent.mjs").write_text("console.log('unexpected host fallback')")
    check(command, cwd, env, 1, error=b"code=14 MODULE_RESOLVE")
    if not win:
        (cwd / "package.json").symlink_to("/dev/null")
        (cwd / "main.js").write_text("console.log('file mode')")
        check(cli + ["run", "--compat=node", "main.js"], cwd, env, 0, b"file mode\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    for standalone in (True, False):
        with tempfile.TemporaryDirectory(prefix="qaplet trial ") as path:
            exercise(args.build, Path(path), standalone)
