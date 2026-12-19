# SPDX-License-Identifier: MIT
"""Short local allocator and connection audit for one supplied M4 kit."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import tempfile

SCRIPTS = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SCRIPTS))
from m4_tls_test import credentials


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def native(probe, out):
    cmd = ([] if os.name == "nt" else ["/bin/bash"]) + [str(probe)]
    with tempfile.TemporaryDirectory() as folder:
        credentials(Path(folder))
        line = subprocess.check_output([*cmd, "--memory", "issuer.pem"], cwd=folder, timeout=15)
    setup = {k: int(v) for k, v in (pair.split("=") for pair in line.decode().split())}
    # Compare with a key import and retirement independent of TLS.
    warm = setup["psa_warm"]
    if setup["psa_end"] != warm or setup["psa_pair"] < warm:
        raise RuntimeError(f"PSA setup charge retained: {setup}")

    # Reuse the fixture's protocol, body and negative-case assertions.
    log = out / "exchanges.log"
    with log.open("xb") as stream:
        subprocess.run([sys.executable, "-B", SCRIPTS / "m4_tls_test.py", probe],
                       stdout=stream, check=True, timeout=90)
    exchanges = []
    for line in log.read_text().splitlines():
        case, _, status = line.partition(" b'")
        values = {k: int(v) for k, v in re.findall(r"(\w+)=(-?\d+)", status)}
        if (values["native_end"] != values["native_expected"] or
                values["psa_end"] != warm or
                values["psa_peak"] < values["psa_end"]):
            raise RuntimeError(f"Unbalanced exchange: {line}")
        exchanges.append(dict(case=case, **values))
    if len(exchanges) != 12:
        raise RuntimeError("Incomplete TLS suite")
    return dict(setup=setup, exchanges=exchanges)


def hold(cli, mode, out, identity):
    path = out / f"{mode}.json"
    subprocess.run([sys.executable, "-B", SCRIPTS / "m41/hold.py", cli, path, mode,
                    "--steps", "1,16,64", "--rounds", "1"], check=True, timeout=120)
    trace = json.loads(path.read_bytes())
    if trace["sha256"] != identity:
        raise RuntimeError("CLI changed while running")
    rows = trace["runtime"]
    for row in rows:
        live = row['count']
        if row['networkSockets'] != live or row['tlsSockets'] != (live if mode == 'tls' else 0):
            raise RuntimeError(f"{mode} socket ledger mismatch: {row}")
        if row['socketQueuedBytes'] != 0:
            raise RuntimeError(f"{mode} pending payload after barrier: {row}")
    closed = [r["nativeBytes"] for r in rows if r["phase"] == "closed"]
    if len(closed) != 2 or closed[0] != closed[1]:
        raise RuntimeError(f"{mode} closed native bytes drifted: {closed}")
    held = {r["count"]: r["nativeBytes"] - closed[0] for r in rows
            if r["phase"] == "hold" and r["round"] == 0}
    if sorted(held) != [1, 16, 64] or min(held.values()) <= 0:
        raise RuntimeError(f"Invalid held samples: {held}")
    return dict(closed_native_bytes=closed[0], held_native_delta_bytes=held)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kit", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    kit = args.kit.resolve()
    cli, probe = kit / "qaplet-one.com", kit / "tls-client.com"
    inputs = {p.name: digest(p) for p in (cli, probe)}
    args.out.mkdir(parents=True)
    report = dict(os=platform.system(), machine=platform.machine(), sha256=inputs,
                  probe=native(probe, args.out))
    for mode in ("tcp", "tls"):
        report[mode] = hold(cli, mode, args.out, inputs[cli.name])
    if inputs != {p.name: digest(p) for p in (cli, probe)}:
        raise RuntimeError("Kit changed while running")
    (args.out / "audit.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
