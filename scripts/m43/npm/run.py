# SPDX-License-Identifier: MIT
"""Manual npm project trials. Nonzero exit if any stage fails or is blocked."""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

from inputs import HERE, LOCK, PINS, materialize
from m41.layers.fixture import Fixture, response

WINDOWS = os.name == "nt"
LOADER = [] if WINDOWS else ["/bin/bash"]
EXPECTED = {"hono": "200 hello qaplet", "express": "200 hello qaplet",
            "ws": "1000 00,11,22,33", "eventsource": "00,11,22,33"}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def execute(out, label, cwd, cmd):
    command = [*([] if label == "node" else LOADER), *map(str, cmd)]
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC") if k in os.environ}
    env.update(HOME=str(cwd), TMPDIR=str(cwd), TEMP=str(cwd), TMP=str(cwd))
    start = time.monotonic()
    try:
        proc = subprocess.run(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=10)
    except subprocess.TimeoutExpired as exc:
        proc = subprocess.CompletedProcess(command, "timeout", exc.stdout or b"", exc.stderr or b"")
    record = dict(command=command, exit=proc.returncode, cwd=str(cwd),
                  elapsed_ms=round((time.monotonic() - start) * 1000, 2))
    (out / (label + ".stdout")).write_bytes(proc.stdout)
    (out / (label + ".stderr")).write_bytes(proc.stderr)
    save(out / (label + ".json"), record)
    return proc


async def trial(project, out, mode, cwd, cmd):
    fixture = None
    if project not in ("hono", "express"):
        layer = {"eventsource": "sse", "ws": "ws"}.get(project, "http")
        fixture = Fixture(layer, 2, cwd)
        if layer == "http":
            fixture.body = response(b"qaplet", b"text/plain")
        server = await fixture.start()
        try:
            port = server.sockets[0].getsockname()[1]
            proc = await asyncio.to_thread(execute, out, mode, cwd, [*cmd, str(port)])
        finally:
            await fixture.settle(server)
        save(out / (mode + "-peer.json"),
             dict(requests=fixture.requests_per_connection, errors=fixture.errors))
    else:
        proc = await asyncio.to_thread(execute, out, mode, cwd, cmd)
    expected = (EXPECTED.get(project, "qaplet") + "\n").encode()
    return (proc.returncode == 0 and proc.stdout == expected and
            (not fixture or (not fixture.errors and fixture.requests_per_connection == [1])))


async def project_run(args, project, root, identity):
    out = args.out / project
    out.mkdir()
    source = root / "source"
    packages = materialize(args.cache, source, project)
    save(out / "packages.json", packages)
    bundle = args.artifacts / (project + ".qjb")
    app = args.artifacts / (project + ".com")
    stages = {}
    if args.build:
        for stage, command in [
            ("pack", ["pack", "source", "-o", bundle]),
            ("inspect", ["inspect", bundle]),
            ("verify", ["verify", bundle, "--portable"]),
            ("compile", ["compile", bundle, "-o", app]),
        ]:
            if False in stages.values():
                stages[stage] = None
            else:
                stages[stage] = execute(out, stage, root, [args.tool, *command]).returncode == 0
        identity[project] = dict(stages=stages.copy(),
                                 qjb=digest(bundle) if stages["verify"] else None,
                                 ape=digest(app) if stages["compile"] else None)
    record = identity[project]
    commands = {"source": [args.tool, "run", "--compat=node", "main.mjs", "--"],
                "qjb": [args.tool, "run", bundle, "--"], "ape": [app]}
    if args.node:
        commands["node"] = [args.node, "--no-addons", "main.mjs"]
    for mode, command in commands.items():
        cwd = source if mode == "node" else root / mode
        if mode in ("qjb", "ape"):
            if not record[mode]:
                stages[mode] = None
                continue
            if digest(bundle if mode == "qjb" else app) != record[mode]:
                raise ValueError(f"Artifact differs for {project} {mode}")
            cwd.mkdir()
        stages[mode] = await trial(project, out, mode, cwd, command)
    if not stages["source"]:
        # The CLI can collapse uncaught module failures to a numeric status.
        # Keep this independent diagnostic outside the packaged application.
        (source / "trace.mjs").write_bytes(
            b"try { await import('./main.mjs'); } catch (e) { console.log(String(e), e.code, e.stack); }\n")
        await trial(project, out, "trace", source,
                    [args.tool, "run", "--compat=node", "trace.mjs", "--"])
    print(project, stages, flush=True)
    return stages


async def run(args):
    if args.build:
        if sys.platform != "linux" or platform.freedesktop_os_release()["ID"] != "ubuntu":
            raise ValueError("Build on Ubuntu")
        args.artifacts.mkdir(parents=True)
    args.out.mkdir(parents=True)
    manifest = args.artifacts / "identity.json"
    scripts = HERE.parents[1]
    files = [LOCK, HERE / "run.py", HERE / "inputs.py", scripts / "npm_inputs.py",
             scripts / "m41/layers/fixture.py", *(HERE / (p + ".mjs") for p in PINS["roots"])]
    inputs = {p.relative_to(scripts).as_posix(): digest(p) for p in files}
    inputs["cli"] = digest(args.tool)
    if args.build:
        identity = {"inputs": inputs}
    else:
        identity = json.loads(manifest.read_bytes())
        if identity["inputs"] != inputs:
            raise ValueError("CLI, input lock, runner or probes differ from Ubuntu build")
    save(args.out / "meta.json", dict(platform=platform.platform(), argv=sys.argv, inputs=inputs,
                                     node_sha256=digest(args.node) if args.node else None))
    summary = {}
    for project in PINS["roots"]:
        with tempfile.TemporaryDirectory(dir=args.out if WINDOWS else "/var/tmp") as tmp:
            summary[project] = await project_run(args, project, Path(tmp), identity)
    if args.build:
        save(manifest, identity)
    save(args.out / "summary.json", summary)
    return int(any(not all(stages.values()) for stages in summary.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("tool", "cache", "artifacts", "out"):
        parser.add_argument("--" + name, type=lambda s: Path(s).resolve(), required=True)
    parser.add_argument("--node", type=lambda s: Path(s).resolve(), help="optional local Node control")
    parser.add_argument("--build", action="store_true")
    sys.exit(asyncio.run(run(parser.parse_args())))
