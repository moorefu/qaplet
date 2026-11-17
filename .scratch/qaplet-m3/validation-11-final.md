# Ticket 11 corrected CJS implementation handoff

Product/recipe source is `3b49aac5e8e264bd666d0115feec3d688e673fa3`. Integration
`13b94a1` is already in its ancestry. This is local implementation evidence for
independent review; root acceptance, later combined builtin integration and the
parent M3 completion gates remain separate.

The original source298 evidence is preserved in [validation-11.md](validation-11.md).
Nothing below changes those historical source/recipe/artifact identities.

## Corrected first-contact ownership

The CJS interface and ownership described by the original handoff remain:
explicit `.cjs` files, exact relative require, real wrappers and module metadata,
pre-execution mutable cache, cycles/ordinary retry, builtin shadow/node bypass,
separate frozen legacy ESM, class-finalized native/raw-source ownership, shared
active ledger, and bounded positive exact-file resolver aliases.

Input-sized parent/children/alias/held-record scans now check execution budgets.
The public finite-budget C case enters a parent self-cycle with a high declared
module cap and finite heap. It must observe DEADLINE_EXCEEDED rather than defer
the check until an eventual heap failure. The old298 public negative is retained
at main `out/qaplet-m3/11-native-red/report.json`; the earlier narrow parent probe
also remains under `out/qaplet-m3/11-parent-cycle*`.

Private `qaplet_native_handles_room_locked(r, needed)` is isolated in commit
`baf0eab246b79ffc8ac7e63c53195253fb73e325`. Overflow-safe subtraction charges both
known and uncertain ownership. CJS, existing stdio/pipe/TTY/helper admissions,
process preflight/private-fd duplication, and unpublished loop socket setup use
the shared check. Public counter meanings and layouts are unchanged. CJS's first
failed close records cleanup reason, actual ERRNO domain and code atomically;
later failures preserve that first cleanup cause.

The separately labelled controlled fclose case retains actual FILEs, fills the
public64 handle quota using known+uncertain counts, and checks CJS/stdio/process
refusals through public APIs. It checks ERRNO/EINTR, ordinary core OPEN, then
CLOSED with zero module/source/engine storage, quiesce's existing IO_ERROR and
non-quiescent result, and destroy BUSY. Harness physical release of its retained
FILEs does not authorize clearing SDK uncertainty. This passing negative case
explicitly records `native_cleanup_complete=false`; process exit is not reported
as successful SDK retirement.

Root dirname metadata preserves `/` and native `/D/` separators. An owned POSIX
chroot case uses identical original entry/companion bytes for fixed Node and
public CLI at `/entry.cjs`. It checks both root entry and dependency metadata.
The old cea CLI fails while Node passes; corrected3b passes both. Captures are
outside each root. Node and exact host libraries exist only in the Oracle root;
the product root contains no Node/npm. This is a privileged controlled root-path
fixture, not an ordinary-user permission or sandbox claim. Windows drive-root
execution remains not_run; its narrow source branch was corrected without
writing to a real Windows drive root.

## Exact final inputs

Ubuntu built the SDK and all supplied consumers. Windows only consumed their
bytes in the normal-user tool context. Build commands used per-process
`core.autocrlf=input`, no inherited `GIT_DIR`, and main physical `.cache/`.
Actual recipe-file hashes were rechecked against the final supplier with no
mismatches. No public header/ABI expansion was introduced by these corrections.

| Identity | SHA256 |
| --- | --- |
| Unified input | `f07f23c64bfcfb4a92722723e3e673213534a6fa81e690c401bd9fa10e0fd178` |
| Recipe | `5242e07b4f88b6c66b1ae4da8b2e049f4e5cc25f636a68374aa32cf9a47cbb8d` |
| SDK ZIP | `7a6aa7e374bd198b28ee147075692cda08a117837ebef021d17e4ce8313fd210` |
| Static archive | `1e73941bb4eb200ad3d8cbf5335a5bb888940fbd308cc2ed58cb39f56b1be546` |
| CLI | `6757239b3975abdcc51ee35a54fa40782dee3fce55cd8587d3fad61354d9b205` |
| Outside-source ordinary C | `1234fda61fcdcfcff9767712962e5509329c737d491c81ef0afcef581e8ad35a` |
| Outside-source controlled calloc | `5a5e7306d883aada065451a1a8a0bea78ef41509fe82da74d0a5c78ed54fafd9` |
| Outside-source controlled fclose | `61b063aa5a3c15409ac9eb31de91f5b21a253632106241ca4eaebb700367dbb4` |

## Actual receipts

Paths are main-checkout relative unless marked worktree-local. Reports retain
actual commands, raw stdout/stderr, source/suite/fixture/companion hashes, SDK and
executable identities. The Windows consumer driver checks all three executable
hashes against the Ubuntu compile/audit receipt before executing them.

| Receipt | Result and scope |
| --- | --- |
| `out/qaplet-m3/11-sdk-3b49aac/workflow.json`, `sdk-build.json`, `source-snapshot.json` | PASS: frozen Ubuntu supplier |
| `out/qaplet-m3/11-consumer-3b49aac/report.json` | PASS: sealed SDK compiled outside source; ordinary C, controlled calloc, controlled fclose cases separated |
| `out/qaplet-m3/11-consumer-3b49aac-win/report.json` | PASS: all three identical Ubuntu-compiled consumer artifacts on Windows; close-negative cleanup remains incomplete by design |
| `out/qaplet-m3/11-oracle-3b49aac-linux/report.json`, `receipt.json` | PASS: five unchanged original CJS cases, fixed Linux Node and supplied CLI, explicit regular-file stdio |
| `out/qaplet-m3/11-oracle-3b49aac-win/report.json`, `receipt.json` | PASS: same five original cases on Windows and identical CLI bytes |
| `out/qaplet-m3/11-root-cea451d-red/report.json` | Expected red: Node0/old product1 for the unchanged root metadata fixture |
| `out/qaplet-m3/11-root-3b49aac/report.json` | PASS: Node0/corrected product0 in controlled owned POSIX roots, exact copied libraries/assets and before/after fixture identities |
| `out/qaplet-m3/11-pipe-3b49aac-win/report.json` | PASS rejection only: actual synchronous Windows pipe route remains unsupported; regular-file success does not promote pipe support |
| Worktree `out/engine-11-3b49aac/workflow.json`, `selected-sdk.json` | PASS: 45 final supplied engine/legacy/Node-entry/capability cases |
| Worktree `out/all-11-cea451d/workflow.json`, `selected-sdk.json` | PASS on its own earlier corrected native-admission source:156 engine/loop/work/process/TTY-contract catalog cases; not relabelled as3b execution or actual M3 terminal coverage |
| Worktree `out/check-11-cea451d/workflow.json` | PASS on cea: documented native-filesystem check,517 contracts,246 explicit skips, actual bootstrap; not relabelled as3b |

The final ordinary C consumer includes actual file/SyntaxError repair, missing
then creation, cached unlink then ENOENT fields, held escaped require ownership,
low source/cache/module/native/heap/resolver limits, recovery from prechecks,
stop/deadline/real allocation first cause, short/foreign/CLOSED copied queries,
1,024 finite-heap fresh application lifecycles per executed host, and a worker
still executing at close followed by actual exit/join/quiescence. Root/source
and native worker cleanup barriers remain independent.

The fixed Oracle is original Node v24.21.0 with `--require-module --no-addons
--unhandled-rejections=throw`. Linux binary is
`7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c`;
Windows is `ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32`.
The reports retain archive identity and un-repeated signature verification status.
No npm input or product Node/npm runtime dependency was introduced.

One f32 native-filesystem check is retained as failed at
worktree `out/check-11-f32a1d3`: an unchanged reuse-contract path failed its time
guard. Its cause was not established; no CI/freshness-policy change or claim of
an environment diagnosis was made. The later cea check passed. Older restricted
Windows startup failures, direct-pipe mismatches and blocked missing-loader
invocations also retain their original unsuccessful scopes.

Capability/type claims remain partial and expose only callable implemented APIs.
Package search/format decoding/ESM bridges remain their own tickets. Root will
separately fix and revalidate combined events-provider integration with05; this
component's evidence does not claim that future combined source. macOS, native
ARM64, actual64K, formal full-platform combinations/soak and parent M3 completion
are not_run here. No CI, push, PR, dependency fetch, compiler change, cache
relocation or Windows build was performed.
