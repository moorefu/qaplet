# M4.5 B9 offline package samples

Run from the M4.5 checkout with a fresh output directory. The 28 cases come
from the Express, Axios, EventSource and Clack closures of the fixed nine apps.
Each case runs in separate Node and Qaplet processes with a ten-second limit.
No package manager, downloads, servers, builds or product patches are needed.
The proxy case selects between loopback URLs without making a request.

Windows PowerShell

```powershell
$p = 'D:/Workspace/dairn/qaplet'
python -B scripts/m45/samples/check.py --cache $p/.cache --scan $p/out/m44/eco8-matrix/compatibility.json --tool $p/out/m44/eco8/qaplet-one.com --out $p/out/m45/sample45/win-m44
```

Linux with the same supplied CLI and a cached Linux Node oracle

```sh
p=/mnt/d/Workspace/dairn/qaplet
python3 -B scripts/m45/samples/check.py --cache "$p/.cache" \
  --scan "$p/out/m44/eco8-matrix/compatibility.json" \
  --tool "$p/out/m44/eco8/qaplet-one.com" --out "$p/out/m45/sample45/linux-m44"
```

For a later M4.5 CLI change `--tool`, pass the independently recorded
`--tool-sha256 HEX` and choose another `--out`. Keep the original scan.
The runner verifies its digest, both npm locks, package archives and closure
metadata, and the host oracle against its pinned Node archive. Linux uses
the existing Bash APE launcher.

`matrix.json` pairs each import mode with the expected JSON value from
the API exercised in `probe.mjs`. See `report.json` for identities, counts,
values, exceptions and stack locations. Raw streams and execution metadata
are under `runs/<package>/`.

- `pass` requires the expected Node result and a matching candidate value.
- `gap` records a load or call exception or an output mismatch with a valid
  control. A confirmed location identifies a stack frame in the package
  source. Root cause and behavior after a failure may still be unknown.
- `unknown` covers a failed control, timeout or missing usable result.

A caught error can have process exit code zero. The runner exits nonzero
for any gap, unknown or verification failure. Counts describe only these
specific calls in source mode and stay separate from the nine app results.
