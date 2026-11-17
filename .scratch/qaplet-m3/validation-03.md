# 03 · Node file bootstrap implementation and local evidence

This historical product source is frozen at `6b616764c25a4660e93813f903b3d24b32386d02`.
Implementation commits are `aae250e` and `eb1e926`; this head includes the
integration branches for tickets 01 and 02. At this historical handoff the ticket
was `review_fixes_pending`; the checks below did not establish application-final
scheduling cleanup. The matching-source fix and completion evidence are now in
[initial review fixes](initial-review-fixes.md), frozen at `0e0bc66`. Historical
results below retain their original source identity and scope.

## Implemented slice

Independent `qaplet_m3_config`, limits, snapshot and factory select immutable
Node mode without changing old public structures, nested layouts or enum values.
The factory copies initial argv/env/cwd and separate optional Host/launcher
descriptions; bounded owner string copies and thread-safe POD snapshots expose
effective limits and separate execution/application/core/native facts. Factory
diagnostics preserve actual native errors and rollback responsibility; incomplete
native rollback retains a CLOSED cleanup handle rather than freeing live state.

The public CLI accepts `run --compat=node FILE [-- args]`. SDK/CLI eval refuses
the mode while preserving normal ABI/input/owner/reentry/lifecycle checks.
Argument/limit preflight refusals leave the application unstarted; accepted
resolve/load failures consume its single start. Repeated pump/run_once/run
advances that application. Root settlement and DONE/IDLE do not assert natural
application completion; ticket 20 supplies that later contract.

Every stdio route requires ATTACH or IGNORE. Safe native byte mappings and
existing exclusive terminal leases are reused; unsafe blocking pipes are refused
by the SDK. The CLI prepares/restores its own POSIX pipe flags, preserves actual
inherited route identity before relay setup, and safely diagnoses a missing
route. Actual `/dev/null` is recognized separately from arbitrary character
devices. There are no placeholder Node Stream/TTY methods or Node builtins.
The current Node surface stays explicitly partial. Host gaps and native waits
pause the active execution deadline; the old mode retains its absolute deadline.

## Immutable Ubuntu supply

Final supplier directory is
[`out/qaplet-m3/03-sdk-6b61676/`](../../out/qaplet-m3/03-sdk-6b61676/).
`workflow.json`, `source-snapshot.json`, `sdk-build.json`, the full isolated
`source/` checkout, raw compile/link/audit logs and sealed `artifacts/` are
retained. The producer records `working_tree_dirty=false`; actual SDK recipe,
QuickJS, original Nightly/toolchain/native helpers and build commands are bound
there. This is an Ubuntu build; Windows only consumes these supplied bytes.

| Item | SHA-256 |
| --- | --- |
| SDK recipe | `35d8c90607ef19d508a0a924aa1778df7c119a9181a45ee18b4d1f6aa342babc` |
| SDK ZIP | `ebed3bff2e5fe3f28aaea67ece0c6683a143f8e076024f2afe69aa3eefb6e3c1` |
| Public CLI | `1fa4e3974a1ef3cb15745f9a0f12109c85ef4daf7fad92f75ff7391db3d33107` |
| Public Host | `94b114aeedbc3109d0280503bc97c66f052d04bcbd1e9f938e1f597c824a9385` |

Actual build entry:

```text
python3 scripts/dev.py build-sdk --repo /mnt/d/Workspace/dairn/qaplet --source-ref 6b616764c25a4660e93813f903b3d24b32386d02 --output-dir /mnt/d/Workspace/dairn/qaplet/out/qaplet-m3/03-sdk-6b61676
```

Reusable source/toolchain/build caches stay in the main repository `.cache/`.
All final evidence below is in the main repository `out/qaplet-m3/`, so deleting
the implementation worktree does not remove it. Reports preserve their original
Windows or WSL paths; no path rewriting or historical result promotion occurred.

## Actual checks

| Main `out/qaplet-m3/` original | Result and exact scope |
| --- | --- |
| `03-engine-6b61676/{workflow,local-check,selected-sdk,public-c}.json` | PASS; 44 selected SDK/CLI/example cases plus ordinary C header compile. Includes current M3 C boundary and old frozen header/ABI/value/module/error/runtime behavior. |
| `03-loop-6b61676/{workflow,local-check,selected-sdk,public-c}.json` | PASS; 67 selected loop/owner/stop/close cases. These overlap the engine profile; they are not 111 distinct cases. |
| `03-public-6b61676/report.json` | PASS; sealed ZIP extracted to `/tmp/qaplet-m3-public-*` outside all source checkouts, ordinary `cc` public-only compile, supplied public header/archive compile/link and execution. Six cases: public M3 runtime, regular-file mapping, blocking-pipe rejection after an earlier input map, actual Host PTY restoration, actual CLI PTY restoration, and one separately labelled controlled socket fault. |
| `03-windows-6b61676/report.json` | PASS; nine native Windows x64 cases consuming the identical Ubuntu Host/CLI/SDK bytes. Includes M3 C runtime, safe stdio files, unsafe pipe rollback, old frozen header/state, Node CLI regular files, explicit unsupported synchronous output pipes, and eval usage exit 2. No Windows compile or broad platform matrix claim. |
| `03-oracle-6b61676/report.json` | PASS; two matches against fixed original Node v24.21.0 on Linux x64: unchanged pure ESM value/error-shape/causal assertions and uncaught TypeError exit/diagnostic presence. Uses public `run --compat=node`, identical raw fixtures and empty regular stdin; no fixture wrapper. Full messages and Node APIs outside the bootstrap are not claimed. |
| `03-closed-stdin-green/report.json` | PASS; real closed inherited stdin is refused with `IO_ERROR`, exit 1 and bounded diagnostics. The private relay is not silently mapped as application stdin. |

The engine and loop commands use the existing `dev.py check-fast --profile
engine|loop --supplier-report .../03-sdk-6b61676/sdk-build.json --supplier-dir
.../03-sdk-6b61676/artifacts --output-dir NEW_PATH` entry sequentially. Full argv,
cwd, identities, stdout/stderr and exit facts are in their raw records.

The outside consumer records all ZIP members and exact compiler/loader/input
identities, retains the actual consumer/fault APEs, compares public input bytes
before/after, and records removal of its temporary checkout. Its regular-file
and unsafe-pipe checks verify Host original flags and usability after close or
failed creation. Actual Linux PTY tests retain full termios/flags before/after
and raw logs. The socket wrapper probe is labelled `controlled_probe=true`; it
checks actual EMFILE domain/value, complete factory rollback and a fresh Runtime.
It is not OS backend acceptance or a private allocation-count test.

The package C runtime additionally covers copied configuration/default limits,
short and zero buffers, bounded diagnostic truncation, independent ABI/tails and
unknown flags, owner/WRONG_THREAD, callback BUSY across all three drive entry
points, Node eval before/after launch, finite host/native waits, one accepted
start including failure, path limits and JS RangeError/unsupported codes, engine
heap refusal, stop, repeated close, and a physically held worker whose CLOSED
Runtime remains BUSY for destroy. Another Runtime is used while that worker is
retained; userdata lives through the actual quiescence barrier.

Oracle provenance independently binds final source snapshot, recipe, SDK/CLI and
loader, plus ticket 01's pinned-signature acquisition receipt. Initial raw npm
inputs remain ticket 02's separate evidence; no Commander/Clack product execution
is claimed here.

## Red observations retained

- `03-public-header-red-green/`: public C initially failed on missing M3 types
  and operations, then compiled after the independent header was added.
- `03-engine-03/`: M3 C and 43 selected cases passed; Node CLI failed with
  ABI_MISMATCH because the Host endpoint output PODs lacked initialization. The
  fix is covered by `03-engine-04/` and final supplied-byte checks.
- `03-path-red/`: configured public path budget was bypassed; the public C
  failure is retained before raw/canonical path enforcement.
- `03-start-red*`: accepted missing entry returned 14 and a second application
  returned 0; final C tests now require BAD_STATE for that second start.
- `03-closed-stdin-red/`: the missing inherited route produced an interrupt
  control failure. The final route-identity/diagnostic fix has its own green
  report above.
- Initial restricted WSL visibility and Windows-absolute linked-worktree
  `.git` pointer failures remain in early logs. The authorized worktree pointer
  was made relative for Windows/WSL; no global Git or mount settings changed.

## Historical pending fix and retained limits

At the `6b61676` handoff, ordinary APP_FINISHED cleanup was incomplete:
`execution.c`/`modules.c` stop processes but only shut down the loop on a core
termination. Keepalive/timer/native acceptance or retention can therefore remain
until explicit close. That behavior is superseded by the separately frozen
`0e0bc66` fix, its old-SDK red/new-SDK green public tests and managed/native
barrier evidence. See [initial review fixes](initial-review-fixes.md); those new
results do not rewrite this historical supply. The initial Spec review identified
no additional independent direct requirement within 01–03.

Node natural completion/hooks, wider Node builtins/format/resolver/identity
semantics and Stream/TTY JS objects remain their assigned later tickets.
Synchronous Windows pipe attach remains explicitly unsupported in this slice;
regular routes pass and the failure is not silently ignored. macOS, native Linux
ARM64, ARM64 64K, five-platform matrix, formal soak/long tests, strict final
consumer and full M3 acceptance are not_run here. Existing M1/M2 historical
evidence and deferred release/CI scope are unchanged. No CI, push or PR was made.
