# SPDX-License-Identifier: MIT
"""Run 20 additional pinned npm behaviors independently from the original 28."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from m45.samples import check
from m45.application import application

MATRIX_SHA256 = "907f1faff2d7c25c751ada6274e8b5adaea42aeee37358f4d29f7b32d700be7d"
FORMS = ("source", "qjb", "ape")


def read_cases(raw, original, projects):
    if hashlib.sha256(raw).hexdigest() != MATRIX_SHA256:
        raise ValueError("Expected the additional 20-case matrix")
    matrix = json.loads(raw)
    seen = set(projects) | {name for group in original.values() for name in group}
    for project, group in matrix.items():
        packages = projects[project]["packages"]
        for name, (version, mode, _) in group.items():
            package = packages["node_modules/" + name]
            if name in seen or mode not in ("cjs", "esm"):
                raise ValueError("Duplicate package or unknown import mode: " + name)
            if (package["name"], package["version"]) != (name, version):
                raise ValueError("Unexpected locked package: " + name)
            seen.add(name)
    if sum(map(len, matrix.values())) != 20:
        raise ValueError("Incomplete additional matrix")
    return matrix


def trial(args, project, cases, node, flags, lock, contents, report, baseline):
    slug = check.project_slug(project)
    work = args.out / slug
    work.mkdir()
    source = work / "source"
    packages = check.prepare(source, project, args.cache, lock, contents)
    if packages != baseline["packages"]:
        raise ValueError("Package closure changed for " + project)
    # Only the application entry and its manifest are ours. Keep all npm bytes.
    shutil.copyfile(HERE / "additional.mjs", source / "main.mjs")
    shutil.copyfile(HERE / "load.cjs", source / "load.cjs")
    manifest = source / "package.json"
    manifest.write_bytes(manifest.read_bytes().replace(b"\r\n", b"\n"))
    options = SimpleNamespace(kit=args.kit / slug, out=work, build=args.build,
                              tool=args.tool, tool_sha256=args.tool_sha256)
    bundle, app, identity = application(options, source, slug, dict(
        closure=packages, scan=check.SCAN, m3_lock=report["m3_lock_sha256"], inputs=report["inputs"]))
    report["kits"][project] = identity
    for name, (version, mode, expected) in cases.items():
        folder = args.out / "runs" / name
        folder.mkdir(parents=True)
        control = check.observe(folder, "node", source, [node, *flags, "main.mjs", name, mode], name)
        row = report["samples"][name] = dict(project=project, version=version, mode=mode,
                                             expected=expected, node=control)
        for form, cwd, command in (
            ("source", source, [args.tool, "run", "--compat=node", "main.mjs", "--"]),
            ("qjb", folder, [args.tool, "run", bundle, "--"]),
            ("ape", folder, [app]),
        ):
            result = check.observe(folder, form, cwd, [*command, name, mode], name)
            status, reason = check.classify(control, result, expected)
            row[form] = dict(status=status, reason=reason, result=result)
            if status == "gap" and form == "source":
                stack = result["record"].get("stack", "")
                row[form]["location"] = check.provenance(stack, baseline, source)
        print(name, *(row[form]["status"] for form in FORMS), flush=True)
    check.verify_packaged_artifacts(args.tool, bundle, app, identity)


def inputs():
    return {name: check.digest(HERE / name) for name in (
        "additional.py", "additional.mjs", "additional.json", "load.cjs", "check.py", "matrix.json",
        "../diagnose/routes.py", "../../m44/scan/scan.py", "../../m43/npm/run.py",
        "../../m43/npm/inputs.py", "../../npm_inputs.py", "../../node_oracle.py")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("cache", "scan", "tool", "kit", "out"):
        parser.add_argument("--" + arg, type=lambda p: Path(p).resolve(), required=True)
    parser.add_argument("--tool-sha256", type=str.lower, required=True)
    parser.add_argument("--build", action="store_true", help="produce kits on Ubuntu")
    args = parser.parse_args()
    if check.digest(args.scan) != check.SCAN or check.digest(args.tool) != args.tool_sha256:
        raise ValueError("Unexpected CLI or original eco8 scan")
    baseline = check.read(args.scan)
    m3 = check.digest(check.m3.LOCK)
    npm = check.digest(check.npm.LOCK)
    if m3 != baseline["m3_lock_sha256"] or npm != baseline["baseline"]["identity"]["inputs"]["m43/npm/inputs.json"]:
        raise ValueError("Package locks changed")
    original = check.read_samples((HERE / "matrix.json").read_bytes())
    matrix = read_cases((HERE / "additional.json").read_bytes(), original, baseline["projects"])
    node, oracle = check.oracle(args.cache, baseline)
    lock = check.m3.read_lock(check.m3.LOCK)
    contents = check.m3.verify(lock, args.cache / "npm-m3-02", {})
    report = dict(schema="qaplet.m45.additional.v1", platform=platform.platform(),
                  cli_sha256=args.tool_sha256, node_sha256=check.digest(node), node_version=oracle["version"],
                  node_flags=oracle["flags"], scan_sha256=check.SCAN, m3_lock_sha256=m3,
                  npm_lock_sha256=npm, inputs=inputs(), samples={}, kits={})
    args.out.mkdir(parents=True)
    for project, cases in matrix.items():
        trial(args, project, cases, node, oracle["flags"], lock, contents, report, baseline["projects"][project])
    if (inputs() != report["inputs"] or check.digest(args.tool) != args.tool_sha256 or
            check.digest(node) != report["node_sha256"] or len(report["samples"]) != 20):
        raise ValueError("Changed inputs or incomplete additional sample run")
    rows = report["samples"].values()
    report["counts"] = {
        form: {key: sum(r[form]["status"] == key for r in rows) for key in ("pass", "gap", "unknown")}
        for form in FORMS
    }
    check.save(args.out / "report.json", report)
    print(report["counts"])
    return int(any(counts["pass"] != len(rows) for counts in report["counts"].values()))


if __name__ == "__main__":
    sys.exit(main())
