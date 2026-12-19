# M4.5 B9 offline package samples

Run from the M4.5 checkout with a fresh output directory. The 28 cases come
from the Express, Axios, EventSource and Clack closures of the fixed nine apps.
Each case runs in separate Node and Qaplet processes with a ten-second limit.
No package manager, downloads, servers, builds or product patches are needed.
The proxy case selects between loopback URLs without making a request.

Windows PowerShell

```powershell
$p = (Get-Location).Path
python -B scripts/m45/samples/check.py --cache $p/.cache --scan $p/out/m44/eco8-matrix/compatibility.json --tool $p/out/m44/eco8/qaplet-one.com --out $p/out/m45/sample45/win-m44
```

Linux with the same supplied CLI and a cached Linux Node oracle

```sh
p="$PWD"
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

## Replay the same 28 cases in packaged applications

Use the supplied CLI and its independently recorded digest. Add
`--tool-sha256 HEX --kit /absolute/path/to/new-kit --build` on Ubuntu.
On Windows supply the same kit and digest, omit `--build`, and choose a
fresh output directory. Four offline applications group the scenarios by
locked dependency closure. Each packaged invocation runs in its case
directory without a source tree. Read `report.json` for separate source,
QJB and APE outcomes against the Node source control. A gap or unknown
returns a nonzero status. These are small use cases of 28 additional
packages, separate from the nine historical applications.
