# SPDX-License-Identifier: MIT
"""Offline Express source checks. --overlay tests only the JS change on an older CLI."""
import argparse
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "scripts/m43/npm"))
from run import EXPECTED, LOCK, digest, execute, materialize, save


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "tool", "node", "out"):
        parser.add_argument("--" + name, type=lambda arg: Path(arg).resolve(), required=True)
    parser.add_argument("--overlay", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    source = args.out / "source"
    packages = materialize(args.cache, source, "express")
    save(args.out / "packages.json", packages)
    fixtures = ROOT / "tests/fixtures"
    for path in (fixtures / "network/stack.mjs", fixtures / "node-oracle/error-stack-capture.mjs",
                 HERE / "route.mjs", HERE / "operations.mjs"):
        shutil.copyfile(path, source / path.name)
    inputs = dict(cli=digest(args.tool), node=digest(args.node), lock=digest(LOCK),
                  express=digest(source / "main.mjs"))
    if args.overlay:
        factory = ROOT / "src/network_compat.js"
        inputs["overlay"] = digest(factory)
        # Evaluate the actual factory with isolated, unused service objects.
        # Only Error is shared. No private services are provided by this probe.
        (source / "overlay.mjs").write_bytes(factory.read_bytes() + b"({}, {}, {}, {}, {}, {})\n")
    save(args.out / "inputs.json", inputs)
    expected = (EXPECTED["express"] + "\n").encode()
    results = {}
    for label, entry, argv, stdout in (
        ("capture", "error-stack-capture.mjs", [], b""),
        ("stack", "stack.mjs", [], b"stack ok\n"),
        ("express", "main.mjs", [], expected),
        ("route", "route.mjs", [], expected),
        ("send", "route.mjs", ["send"], expected),
        ("operations", "operations.mjs", [],
         b'etag W/"c-Hbr9TZcu9n9pCCJuPeTyA2PVDTQ"\nheaders function function\n' + expected),
    ):
        folder = args.out / label
        folder.mkdir()
        commands = {"node": [args.node, "--no-addons", entry, *argv],
                    "source": [args.tool, "run", "--compat=node", entry, "--", *argv]}
        if args.overlay:
            wrapper = "overlay-" + entry
            (source / wrapper).write_text(
                f"import './overlay.mjs';\ntry {{ await import('./{entry}'); }}\n"
                "catch (e) { console.log(String(e), e.stack); throw e; }\n", encoding="utf-8")
            commands["overlay"] = [args.tool, "run", "--compat=node", wrapper, "--", *argv]
        results[label] = {}
        for mode, command in commands.items():
            proc = execute(folder, mode, source, command)
            results[label][mode] = proc.returncode == 0 and proc.stdout == stdout
        print(label, results[label], flush=True)
    save(args.out / "summary.json", results)
    return int(not all(all(row.values()) for row in results.values()))


if __name__ == "__main__":
    sys.exit(main())
