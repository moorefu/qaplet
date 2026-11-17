# Initial 01–03 review fixes and matching-source verification

2026-11-18. The product source is frozen at
`0e0bc66d879b1bb71b7040c90576f81f823ba992`, containing fix `c6a7527`,
the ticket 03 documentation handoff `c74366a`, and integration `6ffd8e2`.
The fix worktree confirmed ancestry from the reviewed `6b61676` source before
starting and merged the integration tip before handoff. This record covers the
initial three tickets; it does not close the parent M3 specification.

## Findings addressed

Both the ordinary entry-exception checkpoint and accepted startup-failure path
now call one owner-only managed cleanup operation. It cancels process/I/O and
work, retires timers and keepalives, and closes scheduling admission. Application
reason/exit code, core lifecycle/first cause, and native cleanup diagnostics
remain separate. Ordinary exceptions retain core OPEN, application exception
reason and exit code 1. The application cannot resume user JS or accept another
top-level entry after finalization.

The admission audit includes work handler registration/submission, process
spawn, stdio/TTY attachment and I/O operations, including lazy-pool paths. Existing
timer, keepalive, event and HostNotify guards remain effective. Status, result
copy/release and explicit close/quiesce/destroy remain available. Logical work
cancellation does not release a physically active worker's data or userdata.

The optional Standards P3 duplication is also addressed: a mutex-held resume
helper shares elapsed-pause calculation, saturated deadline addition and pause
reset between Host gaps and native waits. Suspension and clock-check sites keep
their previous behavior.

## Public red/green evidence

All durable raw results are under the main repository
`out/qaplet-m3/initial-review-fixes/`; the old `6b61676` originals remain unchanged.

| Original | Result and proof boundary |
| --- | --- |
| `red/report.json` | Both new package-only C cases fail against the sealed `6b61676` SDK: ordinary throw and accepted missing entry retain a timer after APP_FINISHED. Source was copied outside all checkouts and compiled against only the old package header/archive. |
| `green/report.json` | Both cases pass using only the sealed final package's source/header/archive/fixtures outside checkouts. After application failure, timer/keepalive counts are zero; new timer/keepalive/work/handler/I/O/process/event/entry submissions are refused; every drive entry refuses execution; retained cancelled work status/result copying/release work. |
| `cleanup-fault-red/report.json` | The separate controlled socket-close probe fails against the old SDK (exit 5: cleanup was not started). This is a deliberately injected native-boundary probe, not real OS coverage. |
| `cleanup-fault-green/report.json` | Controlled close uncertainty preserves the actual original JS exception diagnostic, exception reason/exit 1 and core OPEN/no first cause, while reporting cleanup CONTROL_FAILURE/errno EIO separately. Native uncertainty remains retained and destroy stays BUSY; `native_cleanup_complete=false` is intentional. |

The two real-work cases use one blocked native worker and a second queued task.
After finalization both are logically cancelled, with only the blocked task
reporting physical use. No timer callback runs. Close plus zero-wait quiesce is
not quiescent and destroy is BUSY while the worker remains blocked. Only after
the Host releases it does finite quiesce establish physical retirement and allow
destroy and userdata synchronization-object destruction. Temporary consumer
directories are removed; consumer APEs and raw compiler/driver logs are retained.

## Frozen Ubuntu supply

`sdk-0e0bc66/{workflow,sdk-build,source-snapshot}.json` records the immutable
Ubuntu snapshot, actual toolchain/QuickJS/helpers, compiler/link/audit commands,
SDK inventory and before/after source verification. The producer reports
`working_tree_dirty=false`. No source edits occurred during the build.

| Identity | SHA-256 |
| --- | --- |
| SDK recipe | `75b7cc40e822e89b4a224983e7a38f26e0157524fb557beecf4e1a3ab1585c52` |
| SDK ZIP | `0089e1e46ac87a50c0612dbb136a541a7b676f501ee405535c58e58b893f77af` |
| CLI | `84456d67e5f77418086fa6562abc4a90191878754ddfc86ac15ba86416c09351` |
| Contract Host | `bc458be722b5c4db29775c4ab3ed8c43d4ab55447235f5c690a0ef573569cd67` |

The actual supply entry was `scripts/dev.py build-sdk --repo
/mnt/d/Workspace/dairn/qaplet --source-ref
0e0bc66d879b1bb71b7040c90576f81f823ba992 --output-dir
/mnt/d/Workspace/dairn/qaplet/out/qaplet-m3/initial-review-fixes/sdk-0e0bc66`.
Reusable inputs/build caches stay in the main repository `.cache/`. Windows
consumes these identical bytes and does not build SDK distributions.

## Matching-source checks

| Original directory | Actual result and scope |
| --- | --- |
| `engine-0e0bc66/` | PASS: 44 selected supplied-SDK engine/CLI/example cases and ordinary C header compile. |
| `loop-0e0bc66/` | PASS: 67 selected supplied-SDK loop/owner/stop/close cases. These overlap the engine cases. |
| `public-0e0bc66/report.json` | PASS: six package-only C/real OS cases, including public runtime, regular stdio preservation, blocking-pipe rejection/rollback, actual Host and CLI PTY restoration; the socket failure is separately labelled controlled. |
| `windows-0e0bc66-native/report.json` | PASS: nine native Windows x64 cases on the final supplied Host/CLI/SDK, including both new failure paths through the public runtime contract. |
| `oracle-0e0bc66/report.json` | PASS: two identical raw bootstrap fixtures against fixed original Node v24.21.0, with source/recipe/SDK/CLI/loader identities and the pinned acquisition receipt. No fixture wrapper or wider API claim. |
| `closed-stdin-0e0bc66/report.json` | PASS: actually closed inherited stdin yields IO_ERROR and CLI exit 1. |
| `full-check-0e0bc66/` | PASS: Ubuntu native-filesystem `make check`, 507 tests with 239 normal dedicated platform/input skips. Explicit real Oracle/npm caches ran all eight Oracle and seven npm methods; skips do not claim those missing platform/input gates passed. |

The initial restricted Windows attempt (`windows-0e0bc66/report.json`) timed out
on `--facts` with no output and has unknown cleanup. The separate native-user
context retry passed all nine cases; the failed original is retained, not
relabelled as passing.

Fresh static delta reviews at the frozen source each report zero actionable
findings: main `out/qaplet-m3/reviews/fix-0e0bc66/{standards-report,spec-report}.md`.
Those reviews issue no extra execution results. Final docs-only commits retain
the product/SDK identity above.

Ticket 03's first-use resource criterion is now satisfied in this implemented
slice. Natural completion/hooks, later Node builtins/module semantics, full
platform matrix, ARM64 64K, soak and formal final acceptance retain their assigned
tickets and unexecuted scope. The initial Spec review identified no independent
extra direct requirement in 01–03, including no additional US013 defect; this
record does not expand identity/Oracle claims. No CI, push or PR was made.
