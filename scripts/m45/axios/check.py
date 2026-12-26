# SPDX-License-Identifier: MIT
"""Replay the exported Axios browser client with Fetch on loopback, offline."""
import argparse
import json
from pathlib import Path
import platform
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
DIAG = HERE.parent / "diagnose"
sys.path.insert(0, str(DIAG))
import diagnose
sys.path.insert(0, str(HERE.parent))
from application import application
from diagnose import digest, npm, read, save

BROWSER = "axios/dist/browser/axios.cjs"
DATA = {"message": "你好", "items": [1, True, None]}
JSON_TYPE = "application/json; charset=utf-8"


class Peer(diagnose.Peer):
    def do_POST(self):
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= 1024:
            self.send_error(400)
            return
        if self.path != "/json":
            return super().do_POST()
        self.close_connection = True
        body = self.rfile.read(size).decode()
        self.server.seen.append(dict(path=self.path, method=self.command, body=body,
                                     contentType=self.headers.get_content_type()))
        payload = json.dumps({"received": json.loads(body)}, ensure_ascii=False).encode()
        self.send_response(201)
        self.send_header("Content-Type", JSON_TYPE)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(payload)


def trial(out, label, cwd, command, keys):
    with diagnose.peer() as http, diagnose.peer(keys) as tls:
        http.RequestHandlerClass = Peer
        runtime = "node" if label == "node" else "candidate"
        proc = npm.execute(out, label, cwd, [
            *command, runtime, "cjs", BROWSER, f"http://127.0.0.1:{http.server_port}",
            f"https://localhost:{tls.server_port}"])
    seen = http.seen + tls.seen
    save(out / (label + "-peer.json"), seen)
    # Keep raw stdout intact on disk. The original assessor expects exactly ten rows.
    lines = proc.stdout.splitlines()
    proc.stdout = b"\n".join(lines[:len(diagnose.CASES)])
    # Exclude only the extra JSON probe. Never hide an unexpected peer request.
    primary = [item for item in http.seen if item.get("path") != "/json"]
    result = diagnose.assess(proc, primary + tls.seen, runtime=runtime)
    result['peer'] = seen
    request = dict(path="/json", method="POST", contentType="application/json",
                   body=json.dumps(DATA, ensure_ascii=False, separators=(",", ":")))
    reply = dict(test="json", status=201, contentType=JSON_TYPE, body={"received": DATA})
    extra = [json.loads(line) for line in lines[len(diagnose.CASES):]]
    result["json_response"] = extra
    # Distinguish JSON true from 1, and an object from a stringified response.
    paths = ["/" + case for case in diagnose.CASES if case not in ("load", "reject", "https")]
    result["json"] = (http.seen[-1:] == [request] and [r["path"] for r in http.seen[:-1]] == paths
                      and [r["path"] for r in tls.seen] == ["/https"]
                      and json.dumps(extra, sort_keys=True) == json.dumps([reply], sort_keys=True))
    result["passed"] &= result["json"]
    return result


def observable(result):
    # Stacks, native error text and the TLS rejection causes differ by runtime.
    fields = ("test", "version", "status", "body", "header", "isAxiosError", "code", "verifiedCause")
    records = [{k: row[k] for k in fields if k in row} for row in result["records"]]
    return json.dumps([records, result["json_response"], result["peer"]], sort_keys=True)


def prepare(args, source):
    if digest(args.scan) != diagnose.SCAN:
        raise ValueError("Expected original eco8-matrix/compatibility.json")
    scan = read(args.scan)
    if digest(npm.LOCK) != scan["baseline"]["identity"]["inputs"]["m43/npm/inputs.json"]:
        raise ValueError("npm lock changed")
    diagnose.prepare(source, args.cache, "axios", scan["projects"]["axios"])
    package = read(source / "node_modules/axios/package.json")
    export = "./dist/browser/axios.cjs"
    if package["version"] != "1.13.2" or package["exports"].get(export) != export:
        raise ValueError("Unexpected Axios version or export")
    for path in (HERE / "main.mjs", DIAG / "axios.mjs", DIAG / "load.cjs"):
        shutil.copyfile(path, source / path.name)
    node, lock = diagnose.oracle(args.cache)
    if (lock["version"], lock["flags"]) != (scan["node_version"], scan["node_flags"]):
        raise ValueError("Node control differs from M4.4")
    return node, lock


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cache", "scan", "tool", "kit", "out"):
        parser.add_argument("--" + name, required=True, type=lambda p: Path(p).resolve())
    parser.add_argument("--build", action="store_true", help="create the application kit on Ubuntu")
    parser.add_argument("--tool-sha256", required=True, type=str.lower)
    args = parser.parse_args()
    args.out.mkdir(parents=True)
    source = args.out / "source"
    node, lock = prepare(args, source)
    bundle, app, identity = application(args, source, "axios", dict(
        scan=diagnose.SCAN, runner=digest(Path(__file__)), diagnose=digest(DIAG / "diagnose.py"),
        browser=digest(source / "node_modules" / BROWSER)))
    results = {}
    report = dict(identity_verified=False, platform=platform.platform(), machine=platform.machine(), identity=identity,
                  node=digest(node), version=lock["version"], flags=lock["flags"], results=results)
    with tempfile.TemporaryDirectory(dir=args.out) as tmp:
        keys = Path(tmp)
        config = keys / "openssl.cnf"
        config.write_text("[req]\ndistinguished_name = dn\n[dn]\n", encoding="ascii")
        with patch.dict("os.environ", OPENSSL_CONF=str(config)):
            diagnose.credentials(keys)
        for label, command in [
            ("node", [node, *lock["flags"], "main.mjs"]),
            ("source", [args.tool, "run", "--compat=node", "main.mjs", "--"]),
            ("qjb", [args.tool, "run", bundle, "--"]),
            ("ape", [app]),
        ]:
            cwd = source if label in ("node", "source") else args.out / label
            if cwd != source:
                cwd.mkdir()
            for pem in ("issuer.pem", "untrusted.pem"):
                shutil.copyfile(keys / pem, cwd / pem)
            result = results[label] = trial(args.out, label, cwd, command, keys)
            if label != "node":
                control = results["node"]
                result["matches_node"] = control["passed"] and observable(result) == observable(control)
                result["passed"] &= result["matches_node"]
            print(label, "passed" if result["passed"] else "FAILED", flush=True)
            save(args.out / "report.json", report)
    if (digest(node), digest(args.tool), digest(bundle), digest(app)) != (
            report["node"], identity["cli"], identity["qjb"], identity["ape"]):
        raise ValueError("Runtime or application changed during replay")
    report["identity_verified"] = True
    save(args.out / "report.json", report)
    return int(not all(result["passed"] for result in results.values()))


if __name__ == "__main__":
    sys.exit(main())
