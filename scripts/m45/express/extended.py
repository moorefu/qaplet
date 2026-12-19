# SPDX-License-Identifier: MIT
"""Compare the extended Express source probe with the pinned local Node oracle."""
import argparse
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "m43/npm"))
from run import LOCK, digest, execute, materialize, save
import node_oracle

EXPECTED = b"""200 GET application/json; charset=utf-8 {"id":"red pen","label":"blue ink","tags":["a","b"]}
201 POST application/json; charset=utf-8 {"id":"42","name":"pencil","count":3}
400 POST application/json; charset=utf-8 {"error":"entity.parse.failed"}
409 GET application/json; charset=utf-8 {"error":"item conflict"}
404 GET application/json; charset=utf-8 {"error":"not found"}
closed
"""


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Use the repository .cache root and a fresh output directory.")
    for name in ("cache", "tool", "out"):
        parser.add_argument("--" + name, type=lambda s: Path(s).resolve(), required=True)
    parser.add_argument("--tool-sha256", required=True, type=str.lower)
    args = parser.parse_args()
    if digest(args.tool) != args.tool_sha256:
        raise ValueError("CLI digest mismatch")
    host = node_oracle.measured_host()
    target = next(k for k, pair in node_oracle.TARGETS.items() if pair == (host["os"], host["cpu"]))
    node_oracle.require_native_host(host, target)
    lock = node_oracle.load(node_oracle.LOCK)
    cache = args.cache / "node-oracle" / lock["version"]
    node, _, _ = node_oracle.oracle_binary(cache, target, lock)

    args.out.mkdir(parents=True)
    source = args.out / "source"
    packages = materialize(args.cache / "m43/npm", source, "express")
    if packages["node_modules/express"] != "5.1.0":
        raise ValueError("Expected Express 5.1.0")
    entry = "full.mjs"
    shutil.copyfile(HERE / entry, source / entry)
    save(args.out / "inputs.json", dict(host=host, cli=args.tool_sha256,
         node=digest(node), node_version=lock["version"], lock=digest(LOCK),
         packages=packages, fixture=digest(source / entry), runner=digest(Path(__file__))))

    control = execute(args.out, "node", source, [node, *lock["flags"], entry])
    candidate = execute(args.out, "source", source, [args.tool, "run", "--compat=node", entry, "--"])
    if digest(args.tool) != args.tool_sha256:
        raise ValueError("CLI changed during probe")
    oracle_ok = control.returncode == 0 and control.stdout == EXPECTED and not control.stderr
    matched = candidate.returncode == 0 and candidate.stdout == control.stdout and not candidate.stderr
    cases = ("get", "json_post", "malformed_json", "route_error", "not_found", "close")
    actual = candidate.stdout.splitlines(keepends=True)
    expected = EXPECTED.splitlines(keepends=True)
    checks = {name: i < len(actual) and actual[i] == expected[i] for i, name in enumerate(cases)}
    result = dict(node=oracle_ok, source=oracle_ok and matched, response_matches=checks if oracle_ok else None)
    save(args.out / "summary.json", result)
    print(result)
    return int(not result["source"])


if __name__ == "__main__":
    sys.exit(main())
