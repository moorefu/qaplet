# Cosmopolitan APE minimal Windows diagnosis

Date: 2026-12-20 (Asia/Shanghai)
Branch: `codex/cosmopolitan-windows-ape-minimal-diagnosis`

## Environment and build boundary

- Windows NT 10.0.22000.0, x64/AMD64
- PowerShell 7.7.0
- Working checkout: `D:\Workspace\dairn\qaplet\.cache\worktrees\cosmo-ape-minimal-20261220\qaplet`
- Current working directory is on the project D: volume. `fsutil` and WMI queries were denied by the managed host, so the filesystem type and detailed OS inventory remain unknown.
- Windows PATH contains MinGW GCC 13.1.0. No `cosmocc`, `clang`, `clang-cl`, or usable WSL distribution is installed.
- The repository locks Cosmopolitan 5.1.0, release asset SHA-256 `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69`, tag commit `3b5cef4ad7a0c6b5e7517491d97eaeae9565278c`.

The repository build entry was attempted with:

```text
python scripts/dev.py build-ape --output-dir diagnostics/ape-minimal/out/qaplet-build
```

It refused before compiler execution with `Build/test execution requires Ubuntu; run this entry point inside the Ubuntu checkout`. No Windows Cosmopolitan build was substituted.

## Probe ladder

| Probe | Intended layer | Result | Identity / evidence |
|---|---|---|---|
| 0 | ordinary Windows PE | **PASS** | MinGW GCC 13.1.0, `probe0.exe`, PE x86-64, 53,456 bytes, SHA-256 `3e8192b1f8b089781dc73bcb4f05787ce5980045462ab84d21d638aa66d61fb0` was recorded from the generated file. It printed `probe0-ok` and exited 0. |
| 1 | minimal Cosmopolitan APE without ZIPOS or QuickJS | **NOT BUILT** | Requires the locked Linux cosmocc toolchain, unavailable on this Windows host. |
| 2 | minimal APE with ZIPOS resource | **NOT BUILT** | Same toolchain boundary. No substitute artifact was used. |
| 3 | minimal APE with QuickJS | **NOT BUILT** | Same toolchain boundary. |
| 4 | Qaplet runtime `--version` | **NOT BUILT** | Current M4.5 Windows artifact was not available in the Alpha bundle, and Windows build entry is Ubuntu-only. |
| 5 | public Alpha applications | **OBSERVED** | Alpha.1, Alpha.2 and Alpha.3 public artifacts were run as supplied. |

The Probe 0 file was built from `src/probe0.c` with:

```text
gcc src/probe0.c -O2 -o out/probe0.exe
```

PE inspection reported `file format pei-x86-64`, architecture `i386:x86-64`, and an executable entry point. `readelf` correctly rejected it as non-ELF. Probe 0 was a normal PE control, not an APE or Cosmopolitan build.

## Public Alpha comparison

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

Probe 0 passed, so ordinary Windows process creation and stdout are functional. The public Alpha artifacts all fail in a common early path, but Probes 1–4 could not be generated under this host's toolchain boundary. The evidence does not prove an APE Loader, Cosmopolitan Runtime, ZIPOS, QuickJS, Qaplet Runtime, cache, filesystem, security-software, or test-call root cause.

Known gaps include high-CPU thread stacks, module offsets, file-open traces, loader cache traces, Defender state, and a current M4.5 Windows artifact. Existing unrelated high-CPU Qaplet processes were present on the host during this experiment and were not touched or included in the probe measurements.
