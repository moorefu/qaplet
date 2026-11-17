# Ticket 11 original fixed298 CJS local evidence

This historical receipt is superseded for final implementation handoff by
[validation-11-final.md](validation-11-final.md). Its identities and observations
remain specific to source298 and the documentation-only handoff `02401aa`.
Later native-scan, uncertain-close and root-dirname corrections are not silently
relabelled as part of its original results.

This is a pre-review implementation handoff, not acceptance of the parent M3
specification. The confirmed Q5/Q47/Q53 seams were used: public file CLI,
package-only public C, and unchanged original fixtures on fixed Node Oracle.
Independent Standards/Spec review and root acceptance remain pending. The
implementation audit notes in `11-implementation-audit.md` are not resolved by
the passing execution receipts below.

## Fixed identities and integration

- Accepted starting integration: `63cc7d82e2a51ab5ff95e9d11b642fbf609e3782`.
- Shared resource prefactor merged: `e7eed9d73e0dec85f313a768ed37a3aa0079ecc5`.
- Final product/recipe source: `298614c6a8204ab4be51fc47a6b075b8a304c889`.
- At the historical documentation handoff `02401aa`, integration merges through
  `13b94a1` contained documentation only relative to source298. The product diff
  from298 was empty then, and actual recipe-file hashes matched its supplier.
  This is not a statement about the later corrected source.
- Branch/worktree: `codex/qaplet-m3-11`, main physical
  `.cache/worktrees/qaplet-m3-11`. The relative `.git` pointer is
  `gitdir: ../../../.git/worktrees/qaplet-m3-11`; the admin backlink was retained.

Ubuntu supplied all product and consumer executable bytes. Commands used
per-process `core.autocrlf=input`, no inherited `GIT_DIR`, and the repository-root
physical `.cache/`. Windows execution used the normal-user elevated-tool context;
restricted-context startup timeouts remain separate failed observations.

| Input/artifact | SHA256 |
| --- | --- |
| Unified input id | `f07f23c64bfcfb4a92722723e3e673213534a6fa81e690c401bd9fa10e0fd178` |
| SDK recipe | `5d9d526f56a7ec45db79dc9ddc3622d94bcb6e8417e6ca7c4317604323e826b2` |
| SDK ZIP | `e1a9dbbfc264545e834adfbeb62903b0289c5d936c0f66ceb7bcfdf2dfae538d` |
| Static SDK archive | `6a8194e4c4a7f2de1c888b56b0b95dde55adfb86f88c0b3865717ea64d9d75fb` |
| Supplied CLI | `e90a3ddf7076bafe33fc2204330c996c9d316fcfe1ee4eb263f068aed2e2755d` |
| Outside-source public C consumer | `e8a671ea9c0cbaa3c6183c7db372ad85d5656a8ab3c9f864b312de8e8eade045` |
| Outside-source controlled allocator consumer | `ef6c3a9885821d4d737ad841182e4f2286ec2a84953a5ea7296c530c2f962fd7` |

## Implemented interface and ownership

`src/cjs.c/h` owns the Node-only explicit `.cjs` slice: native canonical file
keys, exact relative `.cjs` require, actual function wrappers, root/child
metadata, partial cycle exports, ordinary failure retry, mutable execution cache,
bare builtin shadows and `node:` bypass. There is no added Module constructor,
default ESM export, `require.resolve`, `createRequire`, package search or ESM/CJS
bridge. General format/source-decoding work remains ticket 12; package resolution
is ticket 13 and interoperation is ticket 14.

`node:module` uses one real provider facade so its two implemented members retain
identity across CJS and ESM. The CJS facade is a plain partial object; Oracle's
Module constructor shape is an explicit difference. Already-bound ESM members
survive ordinary CJS cache replacement. Legacy frozen ESM registry behavior is
unchanged and covered by the final engine regression profile.

CJS records retire through actual Module-object finalization. Escaped require
closures and held parent/children objects retain their records. Raw source is
reserved before allocation/read and remains charged until freed. Engine-held
functions, objects and bytecode retain their real engine-heap charges after raw
source retirement; cache deletion is not a blanket release or ESM unload.
Source files consume the shared native-handle quota during their actual open
period. Source/module/native/heap/resolver admission and the existing active
execution ledger apply to recursive require and retries.

Positive exact-file resolver aliases are independent from execution cache and
the old ESM aliases. Initial misses are not cached. Cached files still return
exports after unlink; deleting execution cache then reaches open and reports the
actual ENOENT fields. Aliases use the public resolver count/byte capacities and
native total. FIFO eviction considers only aliases whose cache/module ownership
has retired. Ticket 13 extends this concrete resolver owner.

Resolver current/peak counters live in private Runtime POD mirrors copied under
the mutex by `qaplet_get_instance_capabilities`. Queries never dereference a live
or freed CJS state pointer. Public resource POD layouts were not enlarged. Close
releases JS roots and alias storage, then actual engine finalizers retire CJS
records while the owner still exists. Legacy disposal subtracts its own records
and source instead of zeroing counters owned by late finalizers.

## Final execution receipts

Paths below are relative to the main checkout unless explicitly worktree-local.

| Evidence | Result and actual scope |
| --- | --- |
| `out/qaplet-m3/11-sdk-298614c/workflow.json`, `sdk-build.json`, `source-snapshot.json` | PASS: independent committed Ubuntu supplier; exact source/recipe/input identities and raw compile/audit logs |
| `out/qaplet-m3/11-consumer-298614c/report.json` | PASS: sealed SDK C compiled outside source, using only delivered public header/archive and fixture bytes; ordinary C plus separately labelled controlled calloc case |
| `out/qaplet-m3/11-consumer-298614c-win/report.json` | PASS: same Ubuntu-compiled ordinary/controlled consumer bytes executed on Windows; raw commands/stdout/stderr preserved |
| `out/qaplet-m3/11-same-byte-298614c.json` | PASS: independent artifact digest equality check between Linux compile/audit receipt, Windows receipt and current consumer files; this receipt makes no execution claim itself |
| `out/qaplet-m3/11-oracle-298614c-linux/report.json`, `receipt.json` | PASS: five unchanged original JS cases on Linux fixed Node and supplied CLI; actual loader, CLI, suite/runner and supplier identities recorded |
| `out/qaplet-m3/11-oracle-298614c-win/report.json`, `receipt.json` | PASS: same five unchanged cases on Windows fixed Node and the identical supplied CLI bytes |
| `out/qaplet-m3/11-pipe-298614c-win/report.json` | PASS rejection only: actual synchronous Windows pipes remain unsupported for this CLI route; regular-file matches do not claim pipe support |
| Worktree `out/engine-11-298614c/workflow.json`, `selected-sdk.json` | PASS: 45 selected engine/legacy/Node-entry/capability regression cases against final supplied bytes, including frozen legacy module policy/cache behavior |
| Worktree `out/check-11-88d397e/workflow.json` | PASS on its own earlier source: documented Ubuntu native-filesystem `make check`, 517 contracts, 246 explicit environment/input skips, and actual bootstrap. This is not relabelled as a 298 source run. Final source adds only the separately built/tested source reservation/post-GC check fix. |

The public C consumer checks actual ordinary source and SyntaxError repair in one
application; initial missing file then creation; cached unlink then ENOENT open;
held escaped-require/source/module ownership; low source, cache, module, native,
heap and resolver count/byte capacities; recovery from quantitative prechecks;
stop/deadline and actual allocation first cause; foreign/CLOSED/short-buffer
copied JSON queries; 1,024 finite-heap fresh CJS create/run/close/quiesce/destroy
cycles per executed host with a public warmup storage envelope; and a real
worker still executing at close. That negative keeps destroy BUSY until actual
worker exit/join and quiescence. Zero module/source/engine assertions are made
only after engine teardown, independently of worker retirement.

The five differential cases cover wrapper/root metadata, cycles and export
replacement, cache read/injection/replacement/deletion and builtin shadowing,
ordinary retry with successful dependency/side effects retained, and already-bound
ESM builtin identity. Companion inputs are explicit contained original bytes with
source/before/after identities. Harness captures are siblings outside fixture
cwd; outputs declared in `files` remain observations, not companion inputs.
Per-case regular-file stdio is explicit and applies identically to both sides;
default pipe capture remains available. Runner contracts cover malformed/traversal/
absolute/duplicate/colliding inputs, byte preservation, missing execution,
timeout and output-limit failure. Supervisor failure never claims product cleanup.

Both Oracle executions use original Node v24.21.0 with `--require-module`,
`--no-addons`, `--unhandled-rejections=throw`. Linux binary SHA256 is
`7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c`;
Windows is `ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32`.
Archive/executable identities and actual flags are in the raw reports. Signature
acquisition/reverification was not repeated by ticket 11; the reports preserve
that status instead of inventing a new verification. No npm package is an input
to these cases, and product execution does not call Node/npm.

## Earlier observations and unrun scope

Earlier supplier identities `e3c2245`, `5f9aa05`, `45beb27`, `88d397e` and their
original raw outputs remain under the corresponding `out/qaplet-m3/11-*` paths.
The first tracer exposed an actual teardown assertion, fixed before final
acceptance. A long-path byte-budget case was rejected by the real Windows OS
before reaching the intended quota; it was replaced with a public measured
resolver baseline and a short real filename. A consumer invocation lacking an
explicit native loader is retained as blocked, not as a product run.

Direct-pipe Oracle mismatches and restricted Windows startup timeouts remain
failed observations of those routes. The regular-file old04 `.cjs` baseline in
`out/qaplet-m3/11-baseline-04-files` rejects the wrapper fixture; final298 passes.
No earlier pipeline refusal is treated as proof of a CJS feature failure.

macOS, native ARM64, actual ARM64 64K, full-platform Node combinations, formal
mixed-resource/full/soak gates and M3 parent completion are not_run here. No CI,
push, PR, dependency fetch, compiler change, cache relocation or SDK rebuild on
Windows occurred. Capability entries remain partial with no fabricated verified
platform claim. Frozen raw source and recipe identities must remain distinct
from later documentation/review commits.
