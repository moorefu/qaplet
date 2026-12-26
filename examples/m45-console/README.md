# Qaplet Web Console

Set `TOOL` to the absolute path of the supplied M4.5 Network CLI. Run in the checkout with the populated offline cache.

Run the Network-profile `console.com` in a private writable directory on Windows,
or `bash console.com` on Linux. Open the exact `http://127.0.0.1:PORT` printed in
the terminal. Select **Stop server** to close all tabs' event streams and drain
in-flight responses. Closing a tab alone leaves the server running.

The Hono 4.10.8 dashboard shows Qaplet resource counters and plots up to 60
engine memory samples. Expand **Runtime diagnostics** for the raw ledger.
Memory is runtime accounting in bytes, separate from OS process RSS.
Settings change the title and sampling interval for all connected tabs.
**Download sample.csv** streams a fixed 90-row synthetic fixture from the
application VFS. The browser counts received bytes before offering the file.
No outbound service, TLS configuration, registry access or CDN is needed.

## Try the source on Windows

From the checkout root in PowerShell, use the supplied CLI, cached Hono archive
and a fresh output directory. The [driver](../../scripts/m45/console/run.py)
checks the [integrity lock](../../scripts/m43/npm/inputs.json), materializes
unmodified Hono and the [M44 adapter](../m44-service/adapter.mjs) beside the
entry point, then runs the source tests. Launch that prepared source for
interactive use. The repository example relies on this preparation step.

```powershell
$root = (Get-Location).Path
$cli = $env:TOOL
$out = "$root\out\m45\web45\demo"
python -B scripts/m45/console/run.py --source-only --tool $cli --cache "$root\.cache\m43\npm" --out $out
New-Item -ItemType Directory "$out\interactive" | Out-Null
Push-Location "$out\interactive"
try { & $cli run --compat=node "$out\source\main.mjs" -- } finally { Pop-Location }
```

## Local interface and storage

- Only IPv4 loopback is bound. Send the exact Host including port. Every supplied
  Origin must match the printed origin, and writes require it. Cross-site Fetch
  Metadata is refused. These are browser protections. A local process can set
  these headers, so use on a trusted host without forwarding the port.
- `GET /diagnostics` returns a snapshot with decimal strings for BigInt counters.
  `GET /events` sends snapshots over SSE and ends with a named `closed` event
  during `POST /shutdown`. Stalled sockets get four seconds to drain.
- `GET /config` reads the saved settings. `PUT /config` accepts
  `application/json`, e.g. `{"name":"Desk 1","interval":2}`.
  Use 1–32 letters, digits, spaces, dots, underscores or hyphens with no outer
  spaces. Choose 1, 2 or 5 seconds. The adapter buffers at most 64 KiB per
  request and the settings handler allows at most 512 decoded code units.
- Start one instance per private working directory. The app creates
  `qaplet-console-data/settings.json` there. It accepts no file or URL parameters.
  It checks directory identity, canonical paths, regular file type, size and
  link count. It saves by exclusively creating `settings.new` then renaming it.
  Existing invalid storage fails closed. If interrupted during a save, inspect
  any leftover `settings.new` before removing it while stopped. Keep the parent
  and directory protected from other writers. Path checks cannot prevent a
  concurrent local filesystem replacement between checks and use.
- `GET /sample.csv` sends the embedded bytes in paced chunks with the total in
  `X-Sample-Bytes`. The browser rejects redirects and incomplete transfers.

## Three-mode development check

Use new output directories for every run. On Ubuntu with the existing Network
CLI, pack, inspect, verify portability, compile the application and exercise
source, QJB and APE. The driver never compiles the runtime.

```sh
root="$PWD"
cli="${TOOL:?set TOOL to the supplied M4.5 CLI}"
web="$root/out/m45/web45"
python3 -B scripts/m45/console/run.py --build \
  --tool "$cli" --cache "$root/.cache/m43/npm" \
  --artifacts "$web/artifacts" --out "$web/linux"
```

On Windows use the same CLI and Ubuntu artifacts, with `$root` and `$cli` as above.

```powershell
$web = "$root\out\m45\web45"
python -B scripts/m45/console/run.py --tool $cli --cache "$root\.cache\m43\npm" --artifacts "$web\artifacts" --out "$web\windows"
```

The driver compares SHA-256 identities against `identity.json` in the trusted
artifact directory. Each mode uses its own working directory and logs.
`report.json` records checks for assets, host and origin policy, settings,
persistence after restart, linked-file rejection (NTFS hard link on Windows,
symlink on Linux), diagnostic snapshots, sample bytes, SSE and orderly exit.
These focused HTTP checks do not qualify a release or test browser rendering.
