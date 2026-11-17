# M3-02 original npm input closure

2026-11-18 Asia/Shanghai. Implemented on `codex/qaplet-m3-02`; planning commit
`679061c` was an ancestor before work. Source implementation is `df9ffaf`; final
Windows/Ubuntu validation used integration merge
`82ec1783d9911a77dcab844d280e7a3cb14dbe6f`. This record concerns original npm input
closure only. It does not claim Node mode, Commander/Clack application execution,
an Oracle differential result, SDK/APE supply, or M3 platform acceptance.

## Implementation and identities

- [Pinned lock](../../toolchains/npm-m3.lock.json): seven exact Q28/B23 selections,
  explicit graph, original registry records, SHA-512 SRI/SHA-1/independent SHA-256,
  manifest bytes and full manifest objects, MIT license bytes, all 47 original
  files, and reviewed static/dynamic dependency audit of all 15 runtime JS files.
- [Input CLI](../../scripts/npm_inputs.py): explicit acquisition, offline verification
  and publication of unchanged real `node_modules`; no Node/npm invocation,
  lifecycle/install scripts, import rewrites, replacement packages or substitute
  bundle. Original distribution files are preserved.
- [Public CLI tests](../../tests/contracts/test_npm_inputs.py) and
  [usage/budgets](../../docs/development/npm-inputs.md).

Canonical lock SHA-256 is
`9a2d9aafbafe4fdb814114ce7fbebcd8298da28f7c4e809b968ab24886acdb95`.
Recipe SHA-256 is
`b953fed760604abad867e49dd2453ae747eab4033c7d476742f385060e0d135d`.
Final context reports verify raw recipe/lock/tests equal the selected commit's
Git blobs. Original package SHA-256 values are:

| Original | SHA-256 |
| --- | --- |
| commander 15.0.0 | `632c1e039b31e98fa79c4fae5b10a5ffbbf9df0f21c9ffb3d74e95734b30696f` |
| @clack/prompts 1.8.1 | `a4e1e70bf4bd35e82a76a3fc1dd7ab0081d0a885dd80b81101310fe31c3e2d0b` |
| @clack/core 1.5.1 | `256c7ba43e14da5e3bc5e79870f7e95bcbd4eb7831f263fd11f5666b44d020dd` |
| sisteransi 1.0.5 | `9e4d29b24315611de5a1767ca1b09716f40bb04534836295fe36d80c643974b3` |
| fast-wrap-ansi 0.2.0 | `fb53e1b6199dc0113785c91354181412812ac898be274426366e0c36b78fb278` |
| fast-string-width 3.0.2 | `72daf113df209b0e55a227ff5f62683ca99da07b59c5da36a2da62920cb3752a` |
| fast-string-truncated-width 3.0.2 | `b2c5d5236b8ad83481ae13726f9d78934cbc75e18836f9929bf105c4422db769` |

The original manifests match the declared graph, all selected versions satisfy
their published exact/caret ranges, and no runtime optional/peer/bundled dependency
was found. Development dependencies remain visible in manifests and are not part
of the installed runtime closure. The 39 static references include eight Node
builtin identities: child_process, events, fs, path, process, readline, tty, util.
There is no executable dynamic dependency loading in these exact runtime sources.
Commander `lib/help.js:7-9` contains non-executable JSDoc import types.

## Retained evidence and commands

All paths below are relative to the physical main workspace
`D:/Workspace/dairn/qaplet`, not the disposable ticket worktree.

| Evidence | Location and result |
| --- | --- |
| Explicit fresh acquisition | `out/qaplet-m3/02-npm-inputs/fetch.json`: fourteen HTTP 200 downloads, seven complete originals; `.cache/npm-m3-02-reacquired/` holds exact version metadata and tarballs |
| Acquisition lock snapshot | `out/qaplet-m3/02-npm-inputs/fetch-lock.json`, SHA-256 `0d59a626de8e2ec2b997ce1b90949c7f2bb1f5d6e24de6330ea6533b2025d72a`; acquisition ran before physical CRLF lock was normalized to its committed LF bytes; same JSON/package identities |
| Windows input validation | `out/qaplet-m3/02-npm-inputs/windows-final/`: seven tests, verify, materialize and replay all exit 0 |
| Ubuntu offline input validation | `out/qaplet-m3/02-npm-inputs/ubuntu-offline-confirmed/`: seven tests, verify, materialize and replay all exit 0; x86_64, page size 4096, kernel `6.6.87.2-microsoft-standard-WSL2` |
| Earlier passing Ubuntu replay | `out/qaplet-m3/02-npm-inputs/ubuntu-offline-final-2/`; sysfs diagnostics reflect host devices, so final confirmed run additionally records namespace-aware socket interface enumeration |
| Reproducible evidence commands | `out/qaplet-m3/02-npm-inputs/run_validation.py`; each final directory has `context.json`, exact argv/exit codes, `*.stdout.txt`, `*.stderr.txt`, JSON receipts and real `application-inputs/` |
| Controlled negative originals | Each final `test-cases/` retains mutated original copies, controlled archive locks, reports, raw subprocess stdout/stderr and command/path mappings; canonical cache bytes are unchanged |

The actual fetch command was:

```powershell
python scripts/npm_inputs.py fetch --cache D:/Workspace/dairn/qaplet/.cache/npm-m3-02-reacquired --report D:/Workspace/dairn/qaplet/out/qaplet-m3/02-npm-inputs/fetch.json
```

Ubuntu final validation ran the retained helper under `unshare -Urn`, with
process-local `GIT_DIR=/mnt/d/Workspace/dairn/qaplet/.git/worktrees/qaplet-m3-02`
and `GIT_WORK_TREE=/mnt/d/Workspace/dairn/qaplet/.cache/worktrees/qaplet-m3-02`.
These map the Windows-created worktree's Git metadata without modifying Git
configuration or worktree metadata. Namespace-aware interface enumeration reports
only `lo`; `/proc/net/route` is empty. Thus verify/materialize/replay and all tests
actually completed without network access. Windows and Ubuntu consume identical
original archive hashes and canonical lock bytes.

Initial restricted Windows download access failed with WinError 10051. Explicit
authorized acquisition outside that restricted process succeeded. Ubuntu
`sudo -n unshare -n` required an unavailable password; unprivileged `unshare -Urn`
provided the isolation. The first unprivileged attempt exposed Windows `.git`
path syntax; process-local Git paths fixed that invocation. The empty failed
`ubuntu-offline-final/` directory is not passing evidence.

## Public behavior and remaining scope

TDD cycles used the preconfirmed public CLI seam. The initial missing-input test
failed before the CLI existed, then passed; materialization and fetch tests failed
before those commands existed, then passed. Collision testing exposed report
creation inside a refused output directory; the guard now rejects it before any
write. Materialized replay testing exposed acceptance of extra empty directories;
it now rejects unreviewed directories. Final original-input tests have no skips.

Negative cases cover absent original closure, missing leaf tarball, archive
tampering, registry/manifest dependency contradiction, refusal to repair corrupt
preexisting cache, tar traversal, Windows-special names, symlink/hardlink members,
duplicates/case collisions, expansion/member budgets, output/report overlap and
materialized tampering/unreviewed directories. All failures preserve canonical
inputs and refuse successful materialization.

The input CLI introduces no Qaplet Runtime, native handle, SDK API or capability
declaration; its bounded archive processing, structured error codes, context-managed
files and temporary-directory cleanup apply here. Runtime B20/B21/B22 and
stop/close/native-retirement acceptance remains with the corresponding runtime
tickets. Fixed Node Oracle and Qaplet application execution are `not_run` in this
ticket. No build was necessary; other native targets, actual ARM64 64K, endurance,
formal M3 review and release gates retain their original scope.

## Integration follow-up

After merge `9dd9cd4`, repository preflight correctly rejected twelve test text
operations without explicit encoding. The tests now use UTF-8 for those reads and
writes; the input CLI and pinned originals are unchanged. Preflight passes at
`out/qaplet-m3/02-npm-inputs/integration-preflight-utf8.json`. The seven original
input tests pass again without skips; raw output is retained in
`integration-contracts-authorized.stdout.log` / `.stderr.log` in the same directory.
An earlier restricted run could not read the acquired cache and is retained as a
failed access-context observation in `integration-contracts.*.log`.
