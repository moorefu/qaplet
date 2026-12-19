# Axios 1.13.2 browser export with Fetch

Set `TOOL` to the absolute path of the supplied M4.5 Network CLI and `CLI_SHA` to its independently recorded SHA-256. Run in the checkout with the populated offline cache.

From the checkout root, use fresh kit and output directories. Pass the primary
checkout as `root` on each host. The kit contains an unsigned QJB and a compiled
application produced by the supplied CLI. No native build or download is required.

On Ubuntu x64 under WSL, create the kit and run all modes.

```sh
root="$PWD"
cli="${TOOL:?set TOOL to the supplied M4.5 CLI}"
out="$root/out/m45/axpkg45"
python3 -B scripts/m45/axios/check.py --build \
  --tool "$cli" --tool-sha256 "$CLI_SHA" --cache "$root/.cache" \
  --scan "$root/out/m44/eco8-matrix/compatibility.json" \
  --kit "$out/kit" --out "$out/ubuntu"
```

On Windows x64, replay the same files.

```powershell
$root = (Get-Location).Path
$out = "$root/out/m45/axpkg45"
python -B scripts/m45/axios/check.py `
  --tool $env:TOOL --tool-sha256 $env:CLI_SHA --cache "$root/.cache" `
  --scan "$root/out/m44/eco8-matrix/compatibility.json" `
  --kit "$out/kit" --out "$out/windows"
```

Each host checks the original scan, npm lock, archive integrity, package versions,
Node oracle and exported subpath. It inspects the QJB, runs portable verification
and compares every application member against the offline source tree. The test
entry replaces only the application probe. Axios and its dependencies are unchanged.

The source, QJB and standalone executable must match Node on the ten
[diagnostic controls](../diagnose/axios.mjs) and a JSON POST. The HTTP peer
records the UTF-8 request and returns a JSON envelope with status 201.
OpenSSL generates temporary credentials for localhost. The diagnostic uses a
wrong root on Qaplet and a hostname mismatch on Node. Both must reject before
sending HTTP. The runner compares application results and peer observations,
excluding runtime-specific error text, causes and stacks.

See `report.json` and the per-process logs under each host directory. This
covers only `axios/dist/browser/axios.cjs` with `adapter: 'fetch'`. The original
root import and Node HTTP adapter remain outside this result.
