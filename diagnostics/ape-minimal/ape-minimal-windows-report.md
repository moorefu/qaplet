# Cosmopolitan APE minimal Windows diagnosis

Date: 2026-12-20 (Asia/Shanghai)
Branch: `codex/cosmopolitan-windows-ape-minimal-diagnosis`

## Environment and build boundary

- Windows NT 10.0.22000.0, x64/AMD64
- PowerShell 7.7.0
- Working checkout: `D:\Workspace\dairn\qaplet\.cache\worktrees\cosmo-ape-minimal-20261220\qaplet`
- Current working directory is on the project D: volume. `fsutil` and WMI queries were denied by the managed host, so the filesystem type and detailed OS inventory remain unknown.
- Windows PATH contains MinGW GCC 13.1.0. The locked `cosmocc` toolchain is not on Windows PATH. WSL is available through `C:\\Program Files\\WSL\\wsl.exe`, with Ubuntu-22.04 WSL2 running kernel `6.6.87.2-microsoft-standard-WSL2`.
- The repository locks Cosmopolitan 5.1.0, release asset SHA-256 `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69`, tag commit `3b5cef4ad7a0c6b5e7517491d97eaeae9565278c`.

The repository build entry was attempted with:

```text
python scripts/dev.py build-ape --output-dir diagnostics/ape-minimal/out/qaplet-build
```

It refused before compiler execution with `Build/test execution requires Ubuntu; run this entry point inside the Ubuntu checkout`. The same command then ran successfully in Ubuntu-22.04 WSL after using a Linux-native temporary checkout and a physical cache bind mount. The first invocation created the two locked Cosmopolitan startup probes.

## Probe ladder

| Probe | Intended layer | Result | Identity / evidence |
|---|---|---|---|
| 0 | ordinary Windows PE | **PASS** | MinGW GCC 13.1.0, `probe0.exe`, PE x86-64, 53,456 bytes, SHA-256 `3e8192b1f8b089781dc73bcb4f05787ce5980045462ab84d21d638aa66d61fb0` was recorded from the generated file. It printed `probe0-ok` and exited 0. |
| 1 | minimal Cosmopolitan APE without ZIPOS or QuickJS | **BUILT, Windows repeat hangs** | WSL build at pinned M4.5 checkout produced `probe1-hello.com`, 758,220 bytes, SHA-256 `ddff0d4c23dded0edc9134a413044e0d2558631f4c803697f43817aed9857b6e`. A first Windows invocation printed `{"probe":"hello","arch":"x86_64","page_size":4096}` and returned quickly. A fresh-copy repeat on the same host stayed silent for 30.0 s, consumed about 29.7 CPU seconds, RSS 4,014,080 bytes, 52 handles and 3 threads. |
| 2 | minimal APE with ZIPOS resource | **BUILT, Windows first and repeat hangs** | WSL build produced `probe2-zipos.com`, 760,508 bytes, SHA-256 `a4c30d30db315a6cf6eda03db7e057818d23fa5dc870e5de84739ef9349a01a8`. The program opens the embedded `qaplet/app.qjb` resource and prints it. Clean-first, clean-copy and three repeats all stayed silent for about 30 s and consumed about 29.7–30.1 CPU seconds, RSS 3.96–4.00 MiB, 52 handles and 1–3 threads. A path with spaces and a Unicode path showed the same result. |
| 3 | minimal APE with QuickJS | **BUILT, Windows repeat hangs** | WSL build produced `probe3-quickjs-eval.com`, 2,283,052 bytes, SHA-256 `d746ca10717d0331439172b8468b96de45900e72577cfa5ada25184032797f98`. A first Windows invocation printed `42` and returned quickly. A fresh-copy repeat stayed silent for 30.0 s, consumed about 29.9 CPU seconds, RSS 4,014,080 bytes, 52 handles and 3 threads. |
| 4 | Qaplet runtime `--version` | **BUILT, Windows repeat hangs** | Current M4.5 artifact `probe4-qaplet.com`, 6,000,922 bytes, SHA-256 `d19678025141e3cad06a3993e0a14e70f4c6f57b49764cbad58bd3dfd7b64e71`, was executed with only `--version`. Clean-first, clean-copy and three repeats, a path with spaces, a read-only test directory and a Unicode path all stayed silent for about 30 s and consumed about 29.7–30.2 CPU seconds, RSS 6.32–6.39 MiB, 108 handles and 1–4 threads. |
| 5 | public Alpha applications | **OBSERVED** | Alpha.1, Alpha.2 and Alpha.3 public artifacts were run as supplied. |

The Probe 0 file was built from `src/probe0.c` with:

```text
gcc src/probe0.c -O2 -o out/probe0.exe
```

PE inspection reported `file format pei-x86-64`, architecture `i386:x86-64`, and an executable entry point. `readelf` correctly rejected it as non-ELF. Probe 0 was a normal PE control, not an APE or Cosmopolitan build.

## Official Cosmopolitan minimal APE comparison

An additional control was built from the official Cosmopolitan `examples/hello.c` at commit `3b5cef4ad7a0c6b5e7517491d97eaeae9565278c`. The source is preserved as `src/official-hello.c`. It contains only the upstream `stdio.h` hello program and no Qaplet or QuickJS code.

Build identity

- Locked archive SHA-256 `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69`
- Toolchain command `cosmocc -Os -o official-hello.com official-hello.c`
- Reported cosmocc version `GCC 16.2.0`
- Output size 578,716 bytes
- Output SHA-256 `12ec29a036f47da53e91374cceef644ab14a8a72d81104a6a22eeb664be9ad3e`
- `file` identifies the output as the expected DOS/MBR APE polyglot header
- No ZIPOS resource, QuickJS, Qaplet runtime, external loader or appended application resource was added

The Windows matrix used PowerShell direct launch and a `cmd.exe /c` launch. The official sample stayed silent and timed out in the first clean directory, three same-directory repeats, a clean copy, a path with spaces, a Unicode path, a read-only directory and the `cmd.exe` run. PowerShell runs consumed about 30.1–30.4 CPU seconds, RSS 3.94–3.96 MiB and 52 handles with one thread. The `cmd.exe` wrapper itself showed zero CPU in the parent sample while the command still timed out, so that row is a wrapper observation rather than a replacement for the direct-launch evidence. Raw CSV and redirected streams are under `logs/`, with `run_official_ape_windows.ps1` providing the matrix.

This official upstream sample reproduces the same Windows silent high-CPU behavior without ZIPOS, QuickJS or Qaplet code. It strengthens the APE/Cosmopolitan/Windows-host boundary hypothesis. It does not identify the specific loader, runtime or host mechanism.

## Public Alpha comparison

## WSL follow-up and minimal APE evidence

The initial “no usable WSL” observation came from the restricted Windows agent context. An escalated authorized session found `Ubuntu-22.04` in WSL2 and successfully ran the repository context check with `build_allowed=true`. A Windows worktree could not be consumed directly because its `.git` file contains a Windows path, and the build contract rejects a symlinked cache. A Linux-native temporary checkout plus an isolated bind mount of the existing physical `.cache` satisfied both contracts.

The locked M4.5 Cosmopolitan build completed with `scripts/build_ape.py`, report `logs/wsl-ape-build-report.json`, and toolchain archive SHA-256 `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69`. The Windows run script and raw observations are `run_minimal_windows.ps1`, `logs/minimal-probes.json`, `logs/probe1-hello.stdout`, `logs/probe1-hello.stderr`, `logs/probe3-quickjs-eval.stdout`, and `logs/probe3-quickjs-eval.stderr`.

The minimal APE layer therefore reproduces the same silent high-CPU behavior after the first successful invocation. This narrows the common failure path to the APE/Cosmopolitan Windows boundary or host interaction, but the one-time successful invocation and the absence of thread stacks or API traces leave the root cause unresolved.

### Probe 2 and Probe 4 follow-up

Probe 2 was built from `src/probe2-zipos.c` with the pinned Cosmopolitan toolchain. It embeds the existing small QJB as `qaplet/app.qjb` and reads that resource without QuickJS or Qaplet builtins. The Windows runs were captured by `run_probe2_windows.ps1` and `run_probe2_unicode.ps1`. Probe 2 produced no stdout, stderr or exit code in any run. The run directories contained only the executable and the intentionally redirected output and sample files. No loader cache file was observed in those directories. This is an observation from directory-level inspection, not a system-wide file trace.

Probe 4 used the rebuilt M4.5 `qaplet.com` from source commit `10c4536e40e0cbd69d593f2eca2d27027fa73b96`. It was invoked only as `qaplet.com --version` by `run_probe4_windows.ps1` and `run_probe4_unicode.ps1`. Every tested location remained silent and timed out. The read-only directory test was performed without changing Windows security settings. The samples and raw redirected streams are under `logs/`, while the binaries and source are under `out/` and `src/`.

The managed Windows host did not expose Procmon, ETW stack traces, or a permitted thread-stack capture in this run. The CSV therefore records process-level CPU, RSS, handle and thread counts, while module offsets, API calls and system-wide file-open traces remain unknown. The repeated absence of output across a no-QuickJS ZIPOS probe and the current Qaplet runtime probe makes a Qaplet-specific initialization explanation less likely, but it does not prove an APE Loader or Cosmopolitan Runtime defect.

The public release bytes were not modified. ZIP and `qaplet.com` identities are:

| Release | ZIP SHA-256 | `qaplet.com` SHA-256 | Startup observation |
|---|---|---|---|
| Alpha.1 `v0.3.0-alpha.1` | `65bea167188a94d60d3b036fcce37b75b8d0a8a91b62ff3e76687ae861729ba4` | `6c887a67faaa294df600573006cdfbc703accabb0964dc6bcb1fd41f7de5f41f` | Six commands stayed alive for 120.9 s, empty stdout/stderr, no exit code, about one CPU second per wall second, RSS about 7.1 MiB, 113/116 handles, final thread count 1. |
| Alpha.2 `v0.2.0-alpha.2` | `a097584218625c4d01e369a2b060a79928245ccf581deef9bcb55632e1aea2b0` | `dc48596a82f0e35c2f21cfd4ecadb99088ab96c2fccd3c9c7c3c8b5b4e108ea9` | `qaplet.com --version` stayed alive for 30 s, empty output, high CPU, about 7.1 MiB RSS and 113 handles, then timeout. |
| Alpha.3 `v0.2.0-alpha.3` | `d56b96c988e4c4cc3000ed45ef6fd046259ced472998c5546d711649a5a2edc9` | `482444a4047461504d42e9f25745855385762077ca051c2fdb0065b266ad5124` | `qaplet.com --version` stayed alive for 30 s, empty output, high CPU, about 7.1 MiB RSS and 113 handles, then timeout. |

The Alpha.1 six-command matrix was `--version`, `inspect connected-local.qjb`, `verify connected-local.qjb --portable`, `connected-local.com`, `local-service.com`, and `m4-download.com`. Historical raw observations remain under `.cache/alpha1-diagnosis/` and are not release inputs.

GNU `objdump -f` identified all three supplied `qaplet.com` files as `pei-x86-64`, architecture `i386:x86-64`, executable, with these entry points:

| Release | Format | Entry point |
|---|---|---|
| Alpha.1 | `pei-x86-64` | `0x0000000004222214` |
| Alpha.2 | `pei-x86-64` | `0x0000000004221054` |
| Alpha.3 | `pei-x86-64` | `0x0000000004221614` |

This is the available PE/APE header observation. No external `ape-x86_64.elf` loader was used for the Windows runs.

## Classification

**可复现但根因未定位**

Probe 0 passed, so ordinary Windows process creation and stdout are functional. The official upstream hello APE also reproduces a silent high-CPU timeout from its first tested invocation. Probes 1 and 3 were built in WSL and showed a first successful Windows invocation followed by a reproducible silent high-CPU repeat. Probes 2 and 4 reproduce the same timeout from their first tested invocation. The public Alpha artifacts fail in the same broad early path. The evidence does not prove an APE Loader, Cosmopolitan Runtime, ZIPOS, QuickJS, Qaplet Runtime, cache, filesystem, security-software, or test-call root cause.

Known gaps include high-CPU thread stacks, module offsets, file-open traces, loader cache traces, Defender state, and a current M4.5 Windows artifact. Existing unrelated high-CPU Qaplet processes were present on the host during this experiment and were not touched or included in the probe measurements.
