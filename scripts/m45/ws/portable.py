# SPDX-License-Identifier: MIT
"""Compare packaged ws endpoints with Node on loopback. Probe extensions separately."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

import check

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(check.ROOT / "scripts"))
from node_oracle import measured_host, oracle_binary, require_native_host
from application import application, read
from run import LOADER, digest, materialize, save

SCENARIOS = ("exchange", "close", "reject-path", "reject-protocol", "partial-to-client",
             "partial-to-server", "truncated-to-client", "truncated-to-server", "large-binary")


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, epilog="Use check.py's npm cache and Node executable, and a fresh --out.")
    for name in ("cache", "node", "tool", "kit", "out"):
        parser.add_argument("--" + name, type=lambda s: Path(s).resolve(), required=True)
    parser.add_argument("--build", action="store_true",
                        help="create a new kit on Ubuntu, otherwise verify and replay it")
    parser.add_argument("--extensions", action="store_true", help="separate offer and compression negotiation probes")
    parser.add_argument("--tool-sha256", required=True, type=str.lower)
    args = parser.parse_args()
    lock = read(check.ROOT / "toolchains/node-oracle.lock.json")
    target = {"linux": "linux-x64", "win32": "win-x64"}[sys.platform]
    require_native_host(measured_host(), target)
    cache = args.cache.parents[1] / "node-oracle" / lock["version"]
    expected, _, node_id = oracle_binary(cache, target, lock)
    if args.node != expected or digest(args.node) != node_id["sha256"]:
        raise ValueError("Expected the locked Node Oracle executable")
    version = subprocess.check_output([args.node, "--version"], timeout=10).decode().strip()
    if version != lock["version"]:
        raise ValueError("Expected Node " + lock["version"])

    args.out.mkdir(parents=True)
    source = args.out / "source"
    packages = materialize(args.cache, source, "ws")
    entry = source / "main.mjs"
    shutil.copyfile(check.FIXTURE, entry)
    bundle, app, identity = application(args, source, "ws", dict(
        fixture=digest(entry), runner=digest(Path(__file__)), trial=digest(Path(check.__file__))))
    node_hash = node_id["sha256"]
    save(args.out / "inputs.json", dict(platform=sys.platform, identity=identity, packages=packages,
         node=node_hash, node_version=version, perMessageDeflate="offer and negotiate" if args.extensions else False))

    # Resolve Node's original ws next to the entry, outside each trial's working directory.
    node = [str(args.node), "--no-addons", str(entry)]
    qjb = [*LOADER, str(args.tool), "run", str(bundle), "--"]
    ape = [*LOADER, str(app)]
    results = {}
    unsupported = {}
    scenarios = ("declined-offer", "negotiated-deflate") if args.extensions else SCENARIOS
    cli = [*LOADER, str(args.tool), "run", "--compat=node", str(entry), "--"]
    for scenario in scenarios:
        control = args.out / (scenario + "-node-control")
        for name, server, client in (("node-control", node, node),
                                     ("source-client", node, cli), ("source-server", cli, node),
                                     ("qjb-client", node, qjb), ("qjb-server", qjb, node),
                                     ("ape-client", node, ape), ("ape-server", ape, node)):
            label = scenario + "-" + name
            folder = args.out / label
            passed = check.trial(folder, scenario, server, client, control)
            results[label] = passed and (folder == control or results[control.name])
            if (folder / "unsupported").is_file():
                unsupported[label] = (folder / "unsupported").read_text().strip()
                results[label] = False
            print(label, "passed" if results[label] else "FAILED", flush=True)

    if (digest(args.node), digest(args.tool), digest(bundle), digest(app)) != (
            node_hash, identity["cli"], identity["qjb"], identity["ape"]):
        raise ValueError("Runtime or application changed during replay")
    save(args.out / "summary.json", results)
    save(args.out / "unsupported.json", unsupported)
    return int(not all(results.values()))


if __name__ == "__main__":
    sys.exit(main())
