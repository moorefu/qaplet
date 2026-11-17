# 05 shared Node resource prefactor

This is a partial ticket 05 handoff for tickets 06/09. EventEmitter behavior,
mixed listener accounting, and Buffer backing behavior are not accepted here.
The parent spec, triage label, ABI 1 structures, and supported builtin set remain
unchanged. The public CLI/package-only C seams are the already confirmed
Q5/Q47/Q53 seams; no private-field or allocation-count tests were introduced.

Accepted integration base: `63cc7d82e2a51ab5ff95e9d11b642fbf609e3782`.
Resource source plus final public C fixture: `e7eed9d73e0dec85f313a768ed37a3aa0079ecc5`.
The worktree ancestry was checked before claiming 05; its `.git` pointer uses
`gitdir: ../../../.git/worktrees/qaplet-m3-05`, leaving the admin backlink intact.
Ubuntu-only supplier commands use per-process `core.autocrlf=input`, no inherited
`GIT_DIR`, and the main checkout's physical `.cache/`.

## Interface and ownership

The existing `qaplet_m3_limits/config/snapshot` layouts, initializers, enum values,
and symbols stay unchanged. The independent `qaplet_node_resource_limits` and
`qaplet_node_resource_snapshot` layouts are frozen additions. All-zero initialized
capacity fields and NULL resource input select the B22 finite defaults. The new
factory accepts an optional independent M2 diagnostic and preserves incomplete
native rollback duties. Existing M3 factories use the same normalized defaults.

Upper bounds intersect rather than becoming reservations. A small backing cap
with the default single-Buffer cap, or per-object listeners above the total cap,
is valid. Node resource defaults do not reject an old factory's one-byte engine
heap before it takes its established MEMORY_LIMIT path. Counts fit collection
indexes and pointer storage; bytes fit PTRDIFF_MAX. No listener table/backing pool
is preallocated, and capacity queries do not imply future callable support.

`src/node_resources.h` supplies concrete listener and backing reserve/retire
functions. They take their own short Runtime mutex and must never be called
while that mutex is already held. Feature code allocates or invokes JS only
outside it. Per-object registration counts remain feature owned. When dispatch
copies callback references into an engine-charged snapshot, an unlinked listener
record retires immediately; snapshot references are not invented extra listener
records. A genuinely retained native record remains charged until retirement.
Backings are charged once per actual identity and retire only after their final
physical owner; 09 supplies that implementation. No blanket cleanup reset is
allowed. Every feature gets concrete init/shutdown/dispose functions.

Both public getters are allocation-free POD copies under the Runtime mutex,
ordinary-thread safe through CLOSED, UNSUPPORTED on legacy instances, and BUSY
without output/diagnostic mutation during HostNotify. Size/version/zero-tail
validation precedes every copy. The intrinsic limit helper defines an own code
property, avoiding inherited setters; its public poisoned-prototype feature test
belongs to the subsequent EventEmitter budget slice.

## Red, corrections, and intermediate observations

All paths below are relative to the 05 worktree unless explicitly named.

- `out/node-resources-red/stderr.log`: public test compile against accepted04
  SDK fails with unknown public Node resource types/initializers. The direct
  compiler invocation returned 1. The first wrapper printed the same errors but
  obscured that exit through shell-variable marshalling; the second invocation
  preserves the compiler exit directly.
- `out/05-resource-sdk-189302c/`: first fixed-source SDK build passed. Its public
  consumer compiled outside source, but the framework execution was blocked
  because the invocation omitted the required explicit distributed loader.
  `out/05-resource-consumer-189302c/report.json` preserves that blocked attempt.
- Direct execution of that first compiled consumer found a fixture mistake:
  attempting to unregister HostNotify. The immutable public hook contract does
  not allow unregister; `a0d3b0b` keeps hook/userdata alive through quiescence and
  destruction. A later audit found legacy cleanup must close/destroy without
  the M2-only quiesce call; `e7eed9d` fixes that fixture assumption.
- `f554218` defines ERR_QAPLET_LIMIT as an own property and its independent SDK
  supply passed at `out/05-resource-sdk-f554218/`. These original bytes are not
  relabeled as final e7eed9d evidence.
- A corrected outside-source ordinary C application was compiled in
  `/tmp/qaplet-resource-c-20261118a` using only the supplied189 public header and
  archive plus standard system headers. Direct execution via the pinned
  distributed Linux loader returned 0 and the public pass marker. This is an
  intermediate consumer observation, not final sealed-package acceptance.
- Final e7eed9d supplier and packaged/native consumption evidence are recorded
  below when complete. Unexecuted platforms and full feature gates remain
  not_run; this prefactor does not claim EventEmitter/Buffer support.

## Final exact-source results

Frozen e7eed9d supplier: `out/05-resource-sdk-e7eed9d/workflow.json` and
`sdk-build.json`, both pass. The supplier reports clean fixed-source input and
root physical cache `/mnt/d/Workspace/dairn/qaplet/.cache`.

| Identity | SHA-256 |
| --- | --- |
| SDK recipe | `1a88b1933d8f56ad392330ab9a4c1cd8ce8479b4f48e5514dbd6e77e1bfce8c4` |
| SDK | `d0713da284039e696833f160844e5a6eb9d3ad0fcb5bdb53a2e018505001808e` |
| Sealed ZIP | `956866cc17f571b4eaffa3778614b680df90757ac93b31ac3436dcef153b32c2` |

Supplier command (Ubuntu):

```sh
env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.autocrlf GIT_CONFIG_VALUE_0=input \
  python3 scripts/dev.py build-sdk \
  --source-ref e7eed9d73e0dec85f313a768ed37a3aa0079ecc5 \
  --output-dir out/05-resource-sdk-e7eed9d --timeout 1800
```

The final package-only consumer command uses `scripts/sdk.py
node-resources-consume` with that supplier, its `artifacts/qaplet-host.com`,
fresh `out/05-resource-consumer-e7eed9d/`, and the explicit pinned official
`ape-x86_64.elf` loader directory. The packaged C fixture passed with exit 0 and
empty stderr. `out/05-resource-consumer-e7eed9d/report.json` is pass, including
post-execution sealed-package/input/toolchain checks. Its host is actual Ubuntu
Linux x86_64, page size 4096. Compilation occurred in the outside-source
`/tmp/qaplet-sdk-consumer-_2sg0zes` using only the extracted public include
directory/archive. Extracted input snapshots, compiler/linker/audit commands,
actual loader identity, raw stdout/stderr, and the original packer diagnostic
are retained in that report's evidence directory.

The consumer APE SHA-256 is
`9a4739dd1e2c08d198f391e9b971d22b7732c871b855877e16db5abf9d436a3e`
(2,897,563 bytes). Native Windows AMD64 10.0.22000 consumed exactly these bytes,
without compilation, under the normal user context:
`out/05-resource-windows-e7eed9d-user/report.json` is pass, exit 0, no timeout,
empty stderr, matching before/after digest, and public cleanup assertions passed.
The native receipt binds the exact supplier report and preserves raw logs.

An initial restricted-process Windows run timed out at 120 seconds before output;
`out/05-resource-windows-e7eed9d/report.json` preserves fail/cleanup=false. A
separate public-call diagnostic variant also stalled before its first main
checkpoint in that context. The diagnostic lived only under `out/` and was
explicitly terminated; no debug instrumentation entered product source.
The accepted04 CLI's `--version` reproduced the same symptom with a five-second
loop (`out/05-resource-windows-old-startup/report.json`). Switching only to the
normal user execution context made the same accepted CLI print the expected
version in 0.012 seconds (`out/05-resource-windows-old-startup-user/report.json`),
then made the exact resource consumer pass. No compiler, mount, global setting,
SDK byte, or product code was changed to obtain that outcome. The restricted
context failure is not relabeled as product success or generalized to Windows.

The C consumer verifies every newly declared finite default, independent copied
overrides, redundant per-object caps above the shared total, smaller backing cap
with default Buffer cap, unknown ABI/tail/short-structure rejection without
partial writes, count/byte overflow rejection, foreign OPEN/CLOSED queries,
HostNotify BUSY/output-and-diagnostic preservation, legacy UNSUPPORTED behavior,
both old factories, one-byte engine MEMORY_LIMIT, and close/quiesce/destroy.
These are public configuration/query/cleanup checks only. Actual listener and
backing capacity use, poisoned-prototype limit errors, stop/FAILED listener
release, fixed Oracle EventEmitter behavior and mixed 05/06 accounting remain
obligations of the feature slices; no private ledger tests substitute for them.
