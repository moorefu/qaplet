# Alpha.1 Windows APE startup diagnosis

Date: 2026-12-20 (Asia/Shanghai)
Branch: `codex/alpha1-windows-ape-startup-diagnosis`

## Scope and asset integrity

This diagnosis used a fresh download from the public Alpha.1 release URL. The ZIP was not modified.

| Artifact | SHA-256 | Size |
|---|---|---:|
| `qaplet-0.3.0-alpha.1.zip` | `65bea167188a94d60d3b036fcce37b75b8d0a8a91b62ff3e76687ae861729ba4` | 41,300,974 |
| extracted `qaplet.com` | `6c887a67faaa294df600573006cdfbc703accabb0964dc6bcb1fd41f7de5f41f` | 10,749,918 |

The `qaplet.com` hash above was also declared by the ZIP `BUILD.json`. The report contains no copied release binaries. Raw downloaded and extracted files remain under the ignored `.cache/alpha1-diagnosis/` directory.

## Environment

- Windows NT 10.0.22000.0
- x64 / AMD64 process architecture
- PowerShell 7.7.0
- Working directory was the extracted Alpha.1 directory for each launch
- Defender cmdlets were unavailable in this environment, so Defender state was not observable
- `qaplet.com` was an unsigned file according to `Get-AuthenticodeSignature`
- No `dumpbin`, `llvm-readobj`, or `sigcheck` executable was available

Full environment capture: `.cache/alpha1-diagnosis/environment.json`.

## Minimal reproduction

Commands tested:

```text
qaplet.com --version
qaplet.com inspect connected-local.qjb
qaplet.com verify connected-local.qjb --portable
connected-local.com
local-service.com
m4-download.com
```

All six commands reproduced the startup loop. The 15-second matrix kept every process alive through the timeout, produced empty stdout and stderr, and showed approximately one CPU second per wall second. RSS stayed near 7.1 MB. qaplet/connected/local processes had 113 handles and m4 had 116. No child process was observed. Raw record: `.cache/alpha1-diagnosis/runs/summary.json`.

A second matrix ran all six commands for 120 seconds. Every process was alive at 120.9 seconds and was then force-stopped. Results were:

| Command | Exit | CPU time | RSS | Handles | Threads at final sample | stdout/stderr |
|---|---|---:|---:|---:|---:|---|
| `qaplet.com --version` | timeout | 118.03 s | 7,106,560 | 113 | 1 | empty / empty |
| `qaplet.com inspect connected-local.qjb` | timeout | 117.70 s | 7,106,560 | 113 | 1 | empty / empty |
| `qaplet.com verify connected-local.qjb --portable` | timeout | 117.86 s | 7,106,560 | 113 | 1 | empty / empty |
| `connected-local.com` | timeout | 117.83 s | 7,102,464 | 113 | 1 | empty / empty |
| `local-service.com` | timeout | 117.38 s | 7,106,560 | 113 | 1 | empty / empty |
| `m4-download.com` | timeout | 117.53 s | 7,221,248 | 116 | 1 | empty / empty |

Raw record: `.cache/alpha1-diagnosis/runs120/summary.json`.

## Historical comparison availability

Conventional public asset URLs for `v0.3.0-alpha.2` and `v0.3.0-alpha.3` returned HTTP 404 in this environment. The GitHub releases API request returned HTTP 403. No Alpha.2 or Alpha.3 binary was therefore available for a same-environment comparison. No current M4.5 Windows artifact was available in the downloaded Alpha.1 bundle.

## Classification

**Reproducible but root cause not located.**

The same pre-output loop occurs in the CLI and all three bundled application APEs. This localizes the symptom to a common early startup path, but the available observations do not distinguish APE Loader, ZIPOS/Cosmopolitan initialization, QuickJS initialization, cache creation, filesystem behavior, or security scanning. No code, tag, release, or public ZIP was changed. No repair is claimed.

## Remaining unknowns

- High-CPU thread call stack and module offset
- Whether the loop is in APE Loader, ZIPOS, Cosmopolitan runtime, or QuickJS initialization
- File-open/read loop and cache access pattern
- Defender or third-party security-software involvement
- Behavior on Alpha.2, Alpha.3, and a current M4.5 Windows artifact
- Whether the same artifact behaves differently on another Windows build or filesystem

