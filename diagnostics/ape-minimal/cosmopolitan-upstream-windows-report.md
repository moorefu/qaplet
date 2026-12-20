# Cosmopolitan APE Windows upstream report

Status: reproducible but root cause not located

This report isolates a Windows startup failure with an upstream Cosmopolitan hello program. It contains no Qaplet, QuickJS, ZIPOS resource or application code.

## Build identity

- Cosmopolitan source commit `3b5cef4ad7a0c6b5e7517491d97eaeae9565278c`
- Source file `examples/hello.c`
- Locked Cosmopolitan archive SHA-256 `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69`
- Toolchain reported version `cosmocc (GCC) 16.2.0`
- Build command `cosmocc -Os -o official-hello.com official-hello.c`
- APE size 578,716 bytes
- APE SHA-256 `12ec29a036f47da53e91374cceef644ab14a8a72d81104a6a22eeb664be9ad3e`
- `file` reports the expected DOS/MBR APE polyglot header
- No external loader was used
- No ZIPOS resource, compression payload, QuickJS or Qaplet code was added

## Windows environment

- Windows NT `10.0.22000.0`
- x64 / AMD64
- PowerShell `7.7.0`
- WSL2 Ubuntu-22.04 was used only for the build
- Windows working volume is the project D: volume
- The ordinary PE control was built with MinGW GCC 13.1.0

## Reproduction command

```powershell
.\official-hello.com
```

The same executable was started with PowerShell `Start-Process`, a `cmd.exe /c` wrapper, and from the matrix directories listed below. Each run redirected stdout and stderr to separate files. A run was stopped after 30 seconds when it had not exited.

## Ordinary PE control

The ordinary PE control printed `probe0-ok` and exited with code 0. Windows process creation and ordinary stdout therefore worked on this host.

## Official APE observations

| Location or launch | Result | stdout | stderr | exit code | CPU | RSS | Handles | Threads |
|---|---|---|---|---|---:|---:|---:|---:|
| clean directory, first launch | timeout | empty | empty | none | 30.11 s | 3,960,832 | 52 | 1 |
| same directory, repeat 1 | timeout | empty | empty | none | 30.06 s | 3,944,448 | 52 | 1 |
| same directory, repeat 2 | timeout | empty | empty | none | 30.25 s | 3,956,736 | 52 | 1 |
| same directory, repeat 3 | timeout | empty | empty | none | 30.39 s | 3,956,736 | 52 | 1 |
| copied to clean directory | timeout | empty | empty | none | 30.14 s | 3,944,448 | 52 | 1 |
| path containing spaces | timeout | empty | empty | none | 30.20 s | 3,956,736 | 52 | 1 |
| non-ASCII path | timeout | empty | empty | none | 30.17 s | 3,960,832 | 52 | 1 |
| read-only test directory | timeout | empty | empty | none | 30.36 s | 3,944,448 | 52 | 1 |
| `cmd.exe /c` wrapper | timeout | empty | empty | none | wrapper sample only | 5,214,208 | 79 | 1 |

The direct PowerShell rows are process samples for the APE itself. The `cmd.exe` row samples the wrapper process and is retained only as a launch-path observation.

## Related Qaplet comparison

The same host produced the following results with artifacts built from the locked toolchain.

| Artifact | SHA-256 | Observation |
|---|---|---|
| Probe 1 minimal APE | `ddff0d4c23dded0edc9134a413044e0d2558631f4c803697f43817aed9857b6e` | First invocation once printed JSON, later clean-copy launches timed out at high CPU |
| Probe 2 APE + ZIPOS | `a4c30d30db315a6cf6eda03db7e057818d23fa5dc870e5de84739ef9349a01a8` | First and repeat launches timed out silently |
| Probe 3 APE + QuickJS | `d746ca10717d0331439172b8468b96de45900e72577cfa5ada25184032797f98` | First invocation once printed `42`, later launches timed out at high CPU |
| Probe 4 current Qaplet runtime | `d19678025141e3cad06a3993e0a14e70f4c6f57b49764cbad58bd3dfd7b64e71` | `--version` timed out silently in every tested path |
| Alpha.1 `qaplet.com` | `6c887a67faaa294df600573006cdfbc703accabb0964dc6bcb1fd41f7de5f41f` | 120-second silent high-CPU timeout |
| Alpha.2 `qaplet.com` | `dc48596a82f0e35c2f21cfd4ecadb99088ab96c2fccd3c9c7c3c8b5b4e108ea9` | 30-second silent high-CPU timeout |
| Alpha.3 `qaplet.com` | `482444a4047461504d42e9f25745855385762077ca051c2fdb0065b266ad5124` | 30-second silent high-CPU timeout |

## Current assessment

The ordinary PE control passes. The official upstream APE fails before producing output, without ZIPOS, QuickJS or Qaplet code. This makes those Qaplet layers unnecessary for reproducing the failure. The permitted classification is **reproducible but root cause not located**.

The evidence points to an interaction among the APE format, Cosmopolitan startup/runtime and this Windows host. It does not prove an APE loader defect, a Cosmopolitan runtime defect, a cache issue, a filesystem issue or a security product issue.

## Unknowns

- No thread call stack or module offset was available on this managed host.
- Windows Performance Recorder could not enable the required system profiling policy.
- No system-wide file-open trace or loader-cache trace was available.
- Defender state was observable only as an environment limitation, not as a controlled variable.
- No second Windows host or independent Cosmopolitan release was available for a cross-host comparison in this run.

## Suggested upstream reproduction request

Please reproduce the exact official source and archive identity on a clean Windows x64 host. Capture the APE loader path, the high-CPU thread stack, loaded module addresses, and file-open activity for the first 30 seconds. Compare direct launch with an explicit current Cosmopolitan loader and with the same binary on a second Windows version. The smallest reproducer is the official `examples/hello.c` binary above, which fails without Qaplet or ZIPOS.

Raw stdout, stderr, process samples, build identity and the Windows matrix script are in the adjacent `logs/`, `out/`, `src/` and `run_official_ape_windows.ps1` files.
