# SPDX-License-Identifier: MIT
"""Offline M4.4 development inventory. A complete scan may contain failing applications."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts/m43/npm"))
import run as npm
from inputs import npm_inputs as m3
from run import digest, save
import node_oracle
from report import publish

APP73_IDENTITY = "d05b94312867e16b18ce71e13900dfc68c048f300d4fde1a7fad8bfab9ebe0f2"
EXTRA = {
    "commander": """import {Command} from 'commander';
const cmd = new Command().option('--item <item>').parse(['--item', 'qaplet'], {from:'user'});
console.log(cmd.opts().item);
""",
    "@clack/prompts": """import {CANCEL_SYMBOL, isCancel} from '@clack/prompts';
if (isCancel(CANCEL_SYMBOL) && !isCancel('ok')) console.log('qaplet');
""",
}


def read(path):
    return json.loads(path.read_bytes())


def observed(folder, mode, passed):
    record = read(folder / (mode + ".json"))
    peer = folder / (mode + "-peer.json")
    result = dict(passed=passed, exit=record["exit"], peer=read(peer) if peer.exists() else None)
    for key in ("stdout", "stderr"):
        result[key] = (folder / f"{mode}.{key}").read_bytes().decode("utf-8")
    return result


def baseline(directory):
    identity = read(directory / "identity.json")
    if digest(directory / "identity.json") != APP73_IDENTITY:
        raise ValueError("Expected M4.3 app73 artifact identity")
    for path, sha in identity["inputs"].items():
        if path not in ("cli", "m43/npm/run.py") and digest(ROOT / "scripts" / path) != sha:
            raise ValueError("M4.3 input changed: " + path)
    hosts = {}
    for suffix, system in (("linux", "Linux"), ("win", "Windows")):
        folder = directory.with_name(directory.name + "-" + suffix)
        meta, stages = read(folder / "meta.json"), read(folder / "summary.json")
        if meta["inputs"] != identity["inputs"] or not meta["platform"].startswith(system):
            raise ValueError("Host identity mismatch: " + suffix)
        hosts[suffix] = dict(platform=meta["platform"], projects={})
        for name in npm.PINS["roots"]:
            results = {mode: observed(folder / name, mode, stages[name][mode])
                       for mode in ("source", "qjb", "ape")}
            if stages[name]["source"] is False:
                results["trace"] = observed(folder / name, "trace", None)
            hosts[suffix]["projects"][name] = results
    parity = {}
    for name in npm.PINS["roots"]:
        parity[name] = {}
        for mode in ("source", "qjb", "ape"):
            a, b = (h["projects"][name][mode] for h in hosts.values())
            parity[name][mode] = all(a[k] == b[k] for k in ("passed", "exit", "stdout", "stderr"))
    return dict(identity=identity, hosts=hosts, parity=parity)


def prepare(source, name, cache, lock, contents):
    if name in npm.PINS["roots"]:
        paths = npm.materialize(cache / "m43/npm", source, name)
    else:
        source.mkdir()
        (source / "main.mjs").write_text(EXTRA[name], encoding="utf-8")
        paths, todo = {}, [name]
        while todo:
            dep = todo.pop()
            key = "node_modules/" + dep
            if key in paths:
                continue
            paths[key] = lock["packages"][dep]["version"]
            todo.extend(lock["packages"][dep]["dependencies"])
            for file, data in contents[dep].items():
                target = source / key / file
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        save(source / "package.json", {"dependencies": {name: paths["node_modules/" + name]}})
    packages = {}
    for path in paths:
        manifest = read(source / path / "package.json")
        packages[path] = {k: manifest[k] for k in (
            "name", "version", "type", "main", "exports", "imports", "dependencies",
            "optionalDependencies", "peerDependencies", "peerDependenciesMeta", "gypfile"
        ) if k in manifest}
    return packages


def command(cwd, args):
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC") if k in os.environ}
    env.update(HOME=str(cwd), TMPDIR=str(cwd), TEMP=str(cwd), TMP=str(cwd))
    p = subprocess.run(args, cwd=cwd, capture_output=True, env=env, timeout=20,
                       stdin=subprocess.DEVNULL)
    if p.returncode:
        raise RuntimeError(f"{args}: {p.stderr[:1000]!r}")
    return p.stdout


def probe(out, commands):
    builtins = read(ROOT / "compat/matrix.json")["builtins"]
    requests = [b["id"] for b in builtins] + [b["id"][5:] for b in builtins if b["bare"]]
    groups = [requests[i:i + 36] for i in range(0, len(requests), 36)]
    (out / "load.cjs").write_text("module.exports = id => require(id);\n", encoding="utf-8")
    # Isolate bare and prefixed requests to stay below the CLI's module budget.
    results = {name: {} for name in commands}
    script = (HERE / "shape.mjs").read_text(encoding="utf-8")
    for index, ids in enumerate(groups):
        entry = out / f"probe-{index}.mjs"
        entry.write_text("const ids = " + json.dumps(ids) + ";\n" + script, encoding="utf-8")
        for runtime, cmd in commands.items():
            raw = command(out, [*cmd, entry.name])
            rows = [json.loads(line) for line in raw.splitlines()]
            if [row["id"] for row in rows] != ids + ["globalThis"]:
                raise ValueError("incomplete probe: " + runtime)
            results[runtime].update({row["id"]: row for row in rows})
    return results


async def project(name, args, commands, lock, contents):
    folder = args.out / name.split("/")[-1]
    folder.mkdir()
    source = folder / "source"
    packages = prepare(source, name, args.cache, lock, contents)
    graph = json.loads(command(source, [*commands["node"], "--expose-internals",
                                        "--experimental-import-meta-resolve", HERE / "graph.mjs"]))
    files = sorted(p.relative_to(source).as_posix() for p in source.rglob("*") if p.is_file())
    native = [p for p in files if p.endswith((".node", "/binding.gyp"))]
    graph["unvisited_js"] = [p for p in files if p.endswith((".js", ".mjs", ".cjs"))
                             and p not in graph["files"]]
    results = {}
    for runtime, cmd in commands.items():
        argv = [*cmd, "main.mjs"]
        if runtime == "candidate":
            argv.append("--")
        if name in EXTRA:
            proc = npm.execute(folder, runtime, source, argv)
            passed = proc.returncode == 0 and proc.stdout == b"qaplet\n"
        else:
            passed = await npm.trial(name, folder, runtime, source, argv)
        results[runtime] = observed(folder, runtime, passed)
        if runtime == "candidate" and not passed and results[runtime]["exit"] != "timeout":
            (source / "trace.mjs").write_text(
                "try { await import('./main.mjs'); } catch(e) { console.log(String(e), e.code, e.stack); }\n",
                encoding="utf-8")
            trace = [*cmd, "trace.mjs", "--"]
            if name in EXTRA:
                npm.execute(folder, "trace", source, trace)
            else:
                await npm.trial(name, folder, "trace", source, trace)
            results["trace"] = observed(folder, "trace", None)
    print(name, "node", results["node"]["passed"], "candidate", results["candidate"]["passed"], flush=True)
    return dict(packages=packages, graph=graph, native=native, results=results,
                probe_sha256=digest(source / "main.mjs"))


async def scan(args):
    args.out.mkdir(parents=True)
    tool_hash = digest(args.tool)
    history = baseline(args.baseline)
    lock = m3.read_lock(m3.LOCK)
    contents = m3.verify(lock, args.cache / "npm-m3-02", {})
    oracle = read(node_oracle.LOCK)
    host = node_oracle.measured_host()
    target = next(key for key, pair in node_oracle.TARGETS.items()
                  if pair == (host["os"], host["cpu"]))
    cache = args.cache / "node-oracle" / oracle["version"]
    binary = cache / "executables" / target / Path(oracle["targets"][target]["binary"]).name
    if not binary.is_file():
        raise FileNotFoundError(binary)
    node, _, _ = node_oracle.oracle_binary(cache, target, oracle)
    commands = dict(node=[node, *oracle["flags"]],
                    candidate=[*npm.LOADER, args.tool, "run", "--compat=node"])
    surfaces = probe(args.out, commands)
    projects = {}
    for name in [*npm.PINS["roots"], *EXTRA]:
        projects[name] = await project(name, args, commands, lock, contents)
        if name in npm.PINS["roots"]:
            versions = {p: m["version"] for p, m in projects[name]["packages"].items()}
            for suffix in ("linux", "win"):
                folder = args.baseline.with_name(args.baseline.name + "-" + suffix)
                if read(folder / name / "packages.json") != versions:
                    raise ValueError(f"Historical package closure differs: {suffix} {name}")
    if digest(args.tool) != tool_hash:
        raise ValueError("Candidate changed during scan")
    return dict(schema="qaplet.m44.compatibility.v1", platform=platform.platform(),
                candidate_sha256=tool_hash, node_sha256=digest(node),
                node_version=oracle["version"], node_flags=oracle["flags"],
                runner_sha256=digest(Path(npm.__file__)), m3_lock_sha256=digest(m3.LOCK),
                baseline=history, surfaces=surfaces, projects=projects)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("tool", "cache", "baseline", "out"):
        parser.add_argument("--" + key, required=True, type=lambda s: Path(s).resolve())
    args = parser.parse_args()
    report = asyncio.run(scan(args))
    publish(report, args.out)
    if not all(item["results"]["node"]["passed"] for item in report["projects"].values()):
        raise SystemExit("Node control failed. See compatibility.md")
