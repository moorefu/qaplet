# SPDX-License-Identifier: MIT
"""Offline M4.4 failure routes and isolated Axios Fetch trials."""
import argparse
import asyncio
from contextlib import contextmanager
import http.server
import json
import os
from pathlib import Path
import platform
import shutil
import ssl
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "m44/scan"))
from routes import inventory, paths, provenance
from scan import digest, node_oracle, npm, observed, read, save
from m4_tls_test import credentials

SCAN = "71fa8eda59c2c6ec5e51121f8e2fc30f5c91ffa78077c6d9124e5a2fb5e0f49e"
ENTRIES = {
    "root-import": ("esm", "axios"),
    "root-require": ("cjs", "axios"),
    "node": ("cjs", "axios/dist/node/axios.cjs"),
    "browser": ("cjs", "axios/dist/browser/axios.cjs"),
    "bundle": ("esm", "./node_modules/axios/dist/esm/axios.js"),
    "adapter": ("esm", "axios/unsafe/adapters/fetch.js"),
}
CASES = "load get post headers status disconnect timeout abort https reject".split()


def oracle(cache):
    lock = read(node_oracle.LOCK)
    host = node_oracle.measured_host()
    target = next(k for k, pair in node_oracle.TARGETS.items() if pair == (host["os"], host["cpu"]))
    folder = cache / "node-oracle" / lock["version"]
    exe = folder / "executables" / target / Path(lock["targets"][target]["binary"]).name
    if not exe.is_file():
        raise FileNotFoundError(exe)
    node, _, _ = node_oracle.oracle_binary(folder, target, lock)
    return node, lock


class Peer(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.close_connection = True
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        header = self.headers.get("X-Probe")
        self.server.seen.append(dict(path=self.path, method=self.command,
                                     tls=isinstance(self.connection, ssl.SSLSocket),
                                     body=body.decode(), header=header))
        if self.path in ("/timeout", "/abort"):
            time.sleep(.8)
            return
        if self.path == "/disconnect":
            return
        payload = {"/post": body, "/status": b"teapot"}.get(self.path, b"ok")
        self.send_response(418 if self.path == "/status" else 200)
        self.send_header("Connection", "close")
        self.send_header("Content-Length", str(len(payload)))
        if header == "sent":
            self.send_header("X-Reply", "sent")
        self.end_headers()
        self.wfile.write(payload)

    do_POST = do_GET


@contextmanager
def peer(keys=None):
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server:
        server.seen = []
        if keys:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(keys / "leaf.pem", keys / "leaf.key")
            ctx.set_alpn_protocols(["http/1.1"])
            server.socket = ctx.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, args=(.05,))
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def valid_result(row, runtime, direct):
    row.pop('verifiedCause', None)
    if row.get('passed') is not True:
        return False
    name = row['test']
    if name == 'load':
        return direct or row.get('version') == '1.13.2'
    if name in ('get', 'post', 'headers', 'https'):
        return (row.get('status') == 200 and row.get('body') == ('hello' if name == 'post' else 'ok')
                and row.get('header') == ('sent' if name == 'headers' else None)
                and 'error' not in row)
    codes = {'status': 'ERR_BAD_REQUEST', 'disconnect': 'ERR_NETWORK',
             'timeout': 'ETIMEDOUT', 'abort': 'ERR_CANCELED', 'reject': 'ERR_NETWORK'}
    if name not in codes or row.get('isAxiosError') is not True or row.get('code') != codes[name]:
        return False
    if name == 'status':
        return row.get('status') == 418 and row.get('body') == 'teapot'
    if 'status' in row or 'body' in row:
        return False
    if name == 'disconnect':
        if runtime == 'node':
            valid = row.get('causeCode') == 'UND_ERR_SOCKET' and row.get('cause') == 'SocketError: other side closed'
        else:
            valid = (row.get('causeCode') == 'ERR_HTTP_INVALID_RESPONSE' and
                     row.get('cause') == 'Error: Premature end of HTTP response')
        if valid:
            row['verifiedCause'] = 'peer-disconnect'
        return valid
    if name == 'reject':
        # Only Node distinguishes the hostname mismatch from other TLS failures.
        # Validate each original cause before comparing the portable failure category.
        if runtime == 'node':
            valid = (row.get('causeCode') == 'ERR_TLS_CERT_ALTNAME_INVALID' and
                     row.get('cause', '').startswith('Error [ERR_TLS_CERT_ALTNAME_INVALID]: Hostname/IP does not match'))
        else:
            valid = (row.get('causeCode') == 'ERR_SOCKET' and
                     row.get('cause') == 'Error: TLS handshake or certificate verification failed')
        if valid:
            row['verifiedCause'] = 'tls-rejection'
        return valid
    return True


def assess(proc, seen, *, runtime='candidate', direct=False):
    records = [json.loads(line) for line in proc.stdout.splitlines()]
    passed = proc.returncode == 0 and [r["test"] for r in records] == CASES
    expected = [dict(path='/' + name, method='POST' if name == 'post' else 'GET',
                     tls=name == 'https', body='hello' if name == 'post' else '',
                     header='sent' if name == 'headers' else None) for name in CASES[1:-1]]
    passed &= seen == expected
    for row in records:
        path = '/' + row['test']
        observed = [item for item in seen if item.get('path') == path]
        required = [item for item in expected if item['path'] == path]
        row.pop('verifiedCause', None)
        row['passed'] = observed == required and valid_result(row, runtime, direct)
        passed &= row['passed']
    return dict(passed=passed, exit=proc.returncode, records=records, peer=seen,
                unrun=[case for case in CASES if not any(r["test"] == case for r in records)])


def axios(source, out, node, flags, tool, project):
    for file in ("load.cjs", "axios.mjs", "isolate.mjs"):
        shutil.copyfile(HERE / file, source / file)
    results = {}
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        keys = Path(tmp)
        # Avoid duplicate basicConstraints from system v3_ca defaults.
        config = keys / "openssl.cnf"
        config.write_text("[req]\ndistinguished_name = dn\n[dn]\n", encoding="ascii")
        previous = os.environ.get("OPENSSL_CONF")
        os.environ["OPENSSL_CONF"] = str(config)
        try:
            credentials(keys)
        finally:
            if previous is None:
                del os.environ["OPENSSL_CONF"]
            else:
                os.environ["OPENSSL_CONF"] = previous
        for file in ("issuer.pem", "untrusted.pem"):
            shutil.copyfile(keys / file, source / file)
        for name, (mode, spec) in ENTRIES.items():
            folder = out / name
            folder.mkdir()
            entry = results[name] = dict(mode=mode, spec=spec)
            for runtime, cmd in [("node", [node, *flags, "axios.mjs"]),
                                 ("candidate", [tool, "run", "--compat=node", "axios.mjs", "--"])]:
                with peer() as httpd, peer(keys) as tls:
                    proc = npm.execute(folder, runtime, source, [
                        *cmd, runtime, mode, spec, f"http://127.0.0.1:{httpd.server_port}",
                        f"https://localhost:{tls.server_port}"])
                result = entry[runtime] = assess(proc, httpd.seen + tls.seen, runtime=runtime,
                                                       direct=name == 'adapter')
                if result["records"] and not result["records"][0]["passed"]:
                    result["load_provenance"] = provenance(result["records"][0].get("stack", ""), project, source)
                print(name, runtime, result["exit"], "failed",
                      [r["test"] for r in result["records"] if not r["passed"]], flush=True)
    return results


def prepare(source, cache, name, project):
    packages = npm.materialize(cache / "m43/npm", source, name)
    versions = {p: m["version"] for p, m in project["packages"].items()}
    if packages != versions or digest(source / "main.mjs") != project["probe_sha256"]:
        raise ValueError(f"M4.4 closure or probe mismatch for {name}")


async def replay(args, scan, node, flags):
    projects = {}
    for name, project in scan["projects"].items():
        row = projects[name] = dict(version=project["packages"]["node_modules/" + name]["version"],
                                    scan_results=project["results"], static=inventory(project))
        if project["results"]["candidate"]["passed"]:
            continue
        folder = args.out / name
        folder.mkdir()
        source = folder / "source"
        prepare(source, args.cache, name, project)
        cmd = [args.tool, "run", "--compat=node"]
        replay = row["replay"] = {}
        for label, argv in [("node", [node, *flags, "main.mjs"]),
                            ("candidate", [*cmd, "main.mjs", "--"])]:
            passed = await npm.trial(name, folder, label, source, argv)
            replay[label] = observed(folder, label, passed)
        if replay["candidate"]["passed"]:
            continue
        (source / "trace.mjs").write_text(
            "try { await import('./main.mjs'); } catch(e) {\n"
            "  console.log(JSON.stringify({error:String(e), code:e.code, stack:e.stack}));\n"
            "}\n",
            encoding="utf-8")
        await npm.trial(name, folder, "trace", source, [*cmd, "trace.mjs", "--"])
        trace = replay["trace"] = observed(folder, "trace", None)
        error = json.loads(trace["stdout"]) if trace["stdout"].strip() else {}
        trace["exception"] = error
        evidence = replay["provenance"] = provenance(error.get("stack") or "", project, source)
        if evidence["package_frames"]:
            top = evidence["package_frames"][0]
            row["static"]["to_trace"] = paths(project["graph"]["files"]).get(top["file"])
        print(name, replay["candidate"]["stderr"].strip(), evidence["status"], flush=True)
    return projects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("scan", "cache", "tool", "out"):
        parser.add_argument("--" + key, required=True, type=lambda p: Path(p).resolve())
    args = parser.parse_args()
    if digest(args.scan) != SCAN:
        raise ValueError("Expected locked eco8-matrix compatibility.json")
    scan = read(args.scan)
    node, lock = oracle(args.cache)
    if lock["version"] != scan["node_version"] or lock["flags"] != scan["node_flags"]:
        raise ValueError("Oracle mismatch")
    args.out.mkdir(parents=True)
    report = dict(schema="qaplet.m45.diagnostics.v1", platform=platform.platform(), scan_sha256=SCAN, scan_platform=scan["platform"],
                  scan_cli=scan["candidate_sha256"], cli=digest(args.tool), node=digest(node),
                  node_version=lock["version"], npm_lock=digest(npm.LOCK),
                  static_ranking=scan["ranking"])
    report["projects"] = asyncio.run(replay(args, scan, node, lock["flags"]))
    source = args.out / "axios/source"
    report["axios"] = axios(source, args.out, node, lock["flags"], args.tool, scan["projects"]["axios"])
    report["isolated"] = {}
    for label, cmd in [("node", [node, *lock["flags"], "isolate.mjs"]),
                       ("candidate", [args.tool, "run", "--compat=node", "isolate.mjs"])]:
        proc = npm.execute(args.out, label, source, cmd)
        rows = [json.loads(line) for line in proc.stdout.splitlines()]
        report["isolated"][label] = dict(exit=proc.returncode, records=rows)
    if digest(args.tool) != report["cli"]:
        raise ValueError("CLI changed during run")
    save(args.out / "report.json", report)
    controls = [item["node"] for item in report["axios"].values()]
    controls.extend(p["replay"]["node"] for p in report["projects"].values() if "replay" in p)
    isolated = report["isolated"]["node"]
    if (not all(c["passed"] for c in controls) or isolated["exit"] != 0 or
            len(isolated["records"]) != 3 or not all(r["loaded"] for r in isolated["records"])):
        raise SystemExit("Node control failed")


if __name__ == "__main__":
    main()
