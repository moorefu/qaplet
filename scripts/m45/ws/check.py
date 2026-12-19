# SPDX-License-Identifier: MIT
"""Run offline ws endpoints against a Node peer on IPv4 loopback."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = ROOT / "tests/fixtures/network/ws-interoperability.mjs"
sys.path.insert(0, str(ROOT / "scripts/m43/npm"))
from run import LOADER, LOCK, digest, materialize, save


def start(folder, role, command, scenario, *args):
    argv = [*command, role, scenario, *args]
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "COMSPEC") if k in os.environ}
    env.update(HOME=str(folder), TMPDIR=str(folder), TEMP=str(folder), TMP=str(folder))
    with (folder / (role + ".stdout")).open("wb") as stdout, \
            (folder / (role + ".stderr")).open("wb") as stderr:
        return subprocess.Popen(argv, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                stdout=stdout, stderr=stderr)


def wait_port(folder, server, deadline):
    # The server owns its ephemeral port continuously, including during startup.
    path = folder / "port"
    while time.monotonic() < deadline and server.poll() is None:
        try:
            data = path.read_bytes()
        except (FileNotFoundError, PermissionError):
            data = b""
        if data.endswith(b"\n"):
            port = int(data)
            if not 1 <= port <= 65535:
                raise ValueError("Invalid loopback port")
            return str(port)
        time.sleep(0.02)
    raise RuntimeError("Server exited or missed readiness deadline")


def trial(folder, scenario, server_cmd, client_cmd, control):
    folder.mkdir()
    shutil.copyfile(FIXTURE, folder / FIXTURE.name)
    processes = {}
    failure = None
    deadline = time.monotonic() + 10
    try:
        processes["server"] = start(folder, "server", server_cmd, scenario)
        port = wait_port(folder, processes["server"], deadline)
        processes["client"] = start(folder, "client", client_cmd, scenario, port)
        for role in ("client", "server"):
            if processes[role].wait(timeout=max(0, deadline - time.monotonic())):
                failure = role + " exited nonzero"
                break
    except (RuntimeError, subprocess.TimeoutExpired) as error:
        failure = str(error)
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.kill()
            process.wait()
    records = {}
    for role, process in processes.items():
        expected = f"{role} {scenario} passed\n".encode()
        events = role + ".events.json"
        events_ok = (folder / events).is_file()
        if folder != control:
            events_ok = (events_ok and (control / events).is_file() and
                         (folder / events).read_bytes() == (control / events).read_bytes())
        records[role] = dict(command=process.args, exit=process.returncode,
                             events_ok=events_ok,
                             output_ok=(folder / (role + ".stdout")).read_bytes() == expected)
    passed = failure is None and all(row["output_ok"] and row["events_ok"]
                                     for row in records.values())
    save(folder / "result.json", dict(processes=records, failure=failure, passed=passed))
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "tool", "node", "out"):
        parser.add_argument("--" + name, type=lambda s: Path(s).resolve(), required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    source = args.out / "source"
    packages = materialize(args.cache, source, "ws")
    save(args.out / "inputs.json", dict(node=digest(args.node), cli=digest(args.tool),
         fixture=digest(FIXTURE), lock=digest(LOCK), packages=packages, platform=sys.platform))
    node = [str(args.node), "--no-addons", FIXTURE.name]
    cli = [*LOADER, str(args.tool), "run", "--compat=node", FIXTURE.name, "--"]
    results = {}
    unsupported = {}
    for scenario in ("exchange", "close", "reject-path", "reject-protocol", "partial-to-client",
                     "partial-to-server", "truncated-to-client", "truncated-to-server"):
        control = source / (scenario + "-node-control")
        for name, server, client in (("node-control", node, node),
                                     ("cli-client", node, cli),
                                     ("cli-server", cli, node)):
            label = scenario + "-" + name
            folder = source / label
            results[label] = trial(folder, scenario, server, client, control)
            status = "passed" if results[label] else "FAILED"
            if not results[label] and (folder / "unsupported").is_file():
                unsupported[label] = (folder / "unsupported").read_text().strip()
                status = "UNSUPPORTED " + unsupported[label]
            print(label, status, flush=True)
    save(args.out / "summary.json", results)
    save(args.out / "unsupported.json", unsupported)
    return int(not all(results.values()))


if __name__ == "__main__":
    sys.exit(main())
