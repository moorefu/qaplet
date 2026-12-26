# SPDX-License-Identifier: MIT
"""B9 offline transitive-package behavior matrix for a supplied Qaplet CLI."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "m44/scan"))
sys.path.insert(0, str(HERE.parent / "diagnose"))
sys.path.insert(0, str(HERE.parent))
from routes import provenance
from scan import digest, m3, node_oracle, npm, prepare, read, save

SCAN = "71fa8eda59c2c6ec5e51121f8e2fc30f5c91ffa78077c6d9124e5a2fb5e0f49e"
MATRIX_SHA256 = "e12505c7c0d8fea6308593143f028f7ddef72126fc47b816f824f6b77ec89bd1"


def read_samples(raw):
    # Bind the exact 28 case names, projects, modes and expected values before parsing.
    if hashlib.sha256(raw).hexdigest() != MATRIX_SHA256:
        raise ValueError("Expected the original 28-case matrix")
    return json.loads(raw)


def portable(args, project, packages, m3_hash):
    from application import application
    name = project_slug(project)
    work = args.out / 'portable' / name
    work.mkdir(parents=True)
    source = work / 'source'
    shutil.copytree(args.out / name, source)
    # This application entry and root manifest are ours. Preserve every npm member.
    (source / 'probe.mjs').replace(source / 'main.mjs')
    manifest = source / 'package.json'
    manifest.write_bytes(manifest.read_bytes().replace(b'\r\n', b'\n'))
    options = SimpleNamespace(kit=args.kit / name, out=work, build=args.build,
                              tool=args.tool, tool_sha256=args.tool_sha256)
    return application(options, source, name, dict(closure=packages, m3_lock=m3_hash,
                       scan=SCAN, cases=digest(HERE / 'matrix.json'), driver=digest(Path(__file__))))


def oracle(cache, baseline):
    lock = read(node_oracle.LOCK)
    if (lock["version"], lock["flags"]) != (baseline["node_version"], baseline["node_flags"]):
        raise ValueError("Node oracle differs from M4.4")
    host = node_oracle.measured_host()
    target = next(k for k, pair in node_oracle.TARGETS.items() if pair == (host["os"], host["cpu"]))
    folder = cache / "node-oracle" / lock["version"]
    exe = folder / "executables" / target / Path(lock["targets"][target]["binary"]).name
    if not exe.is_file():
        raise FileNotFoundError(exe)
    node, _, _ = node_oracle.oracle_binary(folder, target, lock)
    return node, lock


def observe(folder, runtime, source, command, name):
    proc = npm.execute(folder, runtime, source, command)
    result = dict(exit=proc.returncode, stderr=proc.stderr.decode("utf-8", "replace"))
    try:
        record = json.loads(proc.stdout)
    except ValueError:
        record = None
    if proc.returncode != 0 or not isinstance(record, dict) or record.get("name") != name:
        result["stdout"] = proc.stdout.decode("utf-8", "replace")
    else:
        result["record"] = record
    return result


def project_slug(project):
    return project.replace("@", "_at_").replace("/", "__")


def verify_packaged_artifacts(tool, bundle, app, identity):
    for key, path in (("cli", tool), ("qjb", bundle), ("ape", app)):
        if digest(path) != identity[key]:
            raise ValueError("Packaged artifact changed: " + key)


def classify(node, candidate, expected):
    # JSON comparison keeps booleans distinct from 0 and 1.
    control = node.get("record", {})
    if "value" not in control or json.dumps(control["value"]) != json.dumps(expected):
        return "unknown", "invalid_node_control"
    actual = candidate.get("record", {})
    if "error" in actual and actual.get("stage") in ("load", "call"):
        return "gap", actual["stage"] + "_error"
    if "value" not in actual:
        return "unknown", "timeout" if candidate["exit"] == "timeout" else "no_candidate_result"
    if json.dumps(actual["value"]) != json.dumps(control["value"]):
        return "gap", "output_mismatch"
    return "pass", "matched"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("cache", "scan", "tool", "out"):
        parser.add_argument("--" + key, type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--tool-sha256", type=str.lower, help="defaults to M4.4 eco8")
    parser.add_argument("--kit", type=lambda path: Path(path).resolve(), help="also exercise QJB and APE")
    parser.add_argument("--build", action="store_true", help="produce portable kits on Ubuntu")
    args = parser.parse_args()
    if (args.build and not args.kit) or (args.kit and not args.tool_sha256):
        parser.error("--build requires --kit and a portable trial requires --tool-sha256")
    if digest(args.scan) != SCAN:
        raise ValueError("Expected original eco8-matrix/compatibility.json")
    baseline = read(args.scan)
    cli = args.tool_sha256 or baseline["candidate_sha256"]
    if digest(args.tool) != cli:
        raise ValueError("CLI digest mismatch")
    if (digest(npm.LOCK) != baseline["baseline"]["identity"]["inputs"]["m43/npm/inputs.json"]
            or digest(m3.LOCK) != baseline["m3_lock_sha256"]):
        raise ValueError("Package locks changed")
    node, lock = oracle(args.cache, baseline)
    matrix = read_samples((HERE / "matrix.json").read_bytes())
    names = [name for cases in matrix.values() for name in cases]
    if len(names) != 28 or len(set(names)) != len(names) or set(names) & baseline["projects"].keys():
        raise ValueError("Expected 28 distinct additional packages")
    args.out.mkdir(parents=True)
    inputs = {file: digest(HERE / file) for file in (
        "probe.mjs", "load.cjs", "matrix.json", "check.py", "../diagnose/routes.py",
        "../../m44/scan/scan.py", "../../m43/npm/run.py", "../../m43/npm/inputs.py",
        "../../npm_inputs.py", "../../node_oracle.py")}
    rows = {}
    report = dict(schema="qaplet.m45.samples.v1", platform=platform.platform(), cli_sha256=cli,
                  scan_sha256=SCAN, node_sha256=digest(node), node_flags=lock["flags"],
                  node_version=lock["version"], npm_lock_sha256=digest(npm.LOCK),
                  m3_lock_sha256=digest(m3.LOCK), inputs=inputs, samples=rows)
    m3_lock = m3.read_lock(m3.LOCK)
    contents = m3.verify(m3_lock, args.cache / "npm-m3-02", {})
    for project, cases in matrix.items():
        source = args.out / project_slug(project)
        packages = prepare(source, project, args.cache, m3_lock, contents)
        if packages != baseline["projects"][project]["packages"]:
            raise ValueError("Package closure changed for " + project)
        for file in ("probe.mjs", "load.cjs"):
            shutil.copyfile(HERE / file, source / file)
        if args.kit:
            bundle, app, identity = portable(args, project, packages, report['m3_lock_sha256'])
            report.setdefault('kits', {})[project] = identity
        for name, (mode, expected) in cases.items():
            package = packages["node_modules/" + name]
            if package["name"] != name or mode not in ("cjs", "esm"):
                raise ValueError(name)
            folder = args.out / "runs" / name
            folder.mkdir(parents=True)
            row = rows[name] = dict(project=project, version=package["version"],
                                    mode=mode, expected=expected)
            row["node"] = observe(folder, "node", source,
                                  [node, *lock["flags"], "probe.mjs", name, mode], name)
            row["candidate"] = observe(folder, "candidate", source,
                                       [args.tool, "run", "--compat=node", "probe.mjs", "--", name, mode], name)
            row["status"], row["reason"] = classify(row["node"], row["candidate"], expected)
            if row["status"] == "gap":
                stack = row["candidate"]["record"].get("stack", "")
                row["location"] = provenance(stack, baseline["projects"][project], source)
            if args.kit:
                for label, cmd in [('qjb', [args.tool, 'run', bundle, '--']), ('ape', [app])]:
                    result = observe(folder, label, folder, [*cmd, name, mode], name)
                    state, why = classify(row['node'], result, expected)
                    row[label] = dict(status=state, reason=why, result=result)
            print(name, row["status"], row["reason"], flush=True)
        if args.kit:
            verify_packaged_artifacts(args.tool, bundle, app, identity)
    if set(rows) != set(names) or digest(HERE / "matrix.json") != MATRIX_SHA256:
        raise ValueError("Incomplete or changed 28-case matrix")
    if digest(args.tool) != cli or digest(node) != report["node_sha256"]:
        raise ValueError("Runtime changed during run")
    report["counts"] = {key: sum(r["status"] == key for r in rows.values())
                        for key in ("pass", "gap", "unknown")}
    if args.kit:
        report['packaged'] = {mode: {state: sum(row[mode]['status'] == state for row in rows.values())
                                     for state in report['counts']} for mode in ('qjb', 'ape')}
        print(report['packaged'])
    save(args.out / "report.json", report)
    print(report["counts"])
    return int(any(counts['pass'] != len(names)
                   for counts in [report['counts'], *report.get('packaged', {}).values()]))


if __name__ == "__main__":
    sys.exit(main())
