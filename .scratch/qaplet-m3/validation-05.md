# 05 EventEmitter implementation and scoped validation

Ticket 05 implements the declared EventEmitter subset through public file CLI,
outside-package ordinary C, and unchanged raw fixed-Oracle fixtures. The triage
label and parent specification remain unchanged. This is scoped feature evidence,
not a Full/native-platform/64K/soak or release-ready result.

## Fixed source and implementation

The branch starts at accepted integration `63cc7d82e2a51ab5ff95e9d11b642fbf609e3782`.
The separately accepted resource prefactor is documented in
[validation-05-resources.md](validation-05-resources.md). Its public layouts remain
frozen. The latest accepted integration `13b94a1356c05d76e4fcdee35007538de330d2db`
was merged before the EventEmitter supplier.

- `4a4d09d` adds the concrete events provider and shared warning delivery.
- `5f6b53b` implements registration/removal/query, once recursion, prepend,
  meta-notification, error and soft-warning maximum behavior.
- `304a2bd` preflights actual native warning storage and transfers a separate
  whole payload allocation into ordinary IO, eliminating a second native copy.
- `b78bbe4` consumes 11's `baf0eab` conservative known-plus-uncertain handle
  admission fix. The common submit path preserves both that check and owned
  payload accounting.
- `f55738c` fixes cycle ownership, preserves classic/derived/plain/proxy
  receivers, packages public consumers, and matches intrinsic Error prototype
  identity against the fixed Oracle. `01617ea4b793cad89b851e5c069dac46b02a6368`
  includes the accepted integration merge and supplies the first full package.
- Supplemental public validation found a genuine auxiliary-capacity admission
  defect in that first package. `6d885a8013cf81dc5ce21fac631e968a70cf8d64`
  fixes it and supplies the final candidate. The original 016 package and its
  passing/failing observations remain separate originals.

The concrete implementation is `src/node_events.c/.h/.js`. A checked embedded
source header avoids runtime file lookup. `compat/matrix.json` and its generator
declare only real providers, constructor exports and implemented members; the
generated declarations omit unsupported functions/options. Module discovery
retains node:module's existing surface and adds the real events provider.

Each ordinary emitter is a native class object whose marked state and callbacks
belong to that object. Classic constructor calls use a nonconfigurable holder;
an ordinary Proxy shares the same owner. Process-static class IDs use pthread_once.
The Runtime's raw owner list is not a JS root. There is no Runtime-rooted WeakMap,
generic cleanup registry, per-feature factory, private-field test or allocation
count oracle. Dispatch copies callback references into engine-charged snapshots;
unlinking retires the registration immediately, while copied JS references remain
engine charged. Native shutdown releases state without calling removeListener,
listener callbacks, Promise cleanup or other user JS.

The shared `node_warnings` function accepts intrinsic warning values plus safe
text, never reads user getters or stringifies user objects, and follows the actual
configured stderr route (IGNORE remains ignored). Queue metadata and one payload
are native-total charged; text/IO subcaps and native metadata are preflighted.
The first owned write now passes the common IO operation, handle and helper
admission before the listener is accepted. BUSY can queue behind a real accepted
write on the same endpoint. IO admission may dispatch ordinary HostNotify hints;
it executes no user JS or synchronous physical write. The helper waits for the
owner pump. On acceptance IO exclusively owns the whole payload through its
physical retirement barrier; a refused transfer leaves ownership with the queue.

Core close clears listener state and JS references. An in-flight file helper's
payload, operation and native ownership remain charged through actual thread
exit/join, even after CLOSED and engine storage zero. No blanket counter reset
stands in for retirement. An idle SDK drive remains the running application,
consistent with accepted 03; it does not release still-registered listeners.

## Preserved red/green observations

Development tracer builds reuse sealed input libraries and compile changed units
only on Ubuntu. They are explicitly not immutable suppliers or platform evidence.
Their logs live under the 05 worktree's `out/`.

- `node-resources-red/` and the accepted prefactor record preserve the public C
  red against accepted04. `ee-order-red/` shows node:events unsupported before
  a real provider. `events-dev/*-red.*` and corresponding `*-green.*` preserve
  sequential order, warning, removal, once, meta, error, maxima, intrinsic-call
  and construction tracers.
- The original warning implementation's low-native public C case returns actual
  MEMORY_LIMIT (11): `events-dev-old-warning/warning-native-red-confirmed.*`.
  The owned-payload fix rejects with intrinsic ERR_QAPLET_LIMIT, drains admitted
  warnings, and closes/quiesces/destroys:
  `events-dev/warning-native-green-confirmed.*`. A same-instance Host event then
  resumes the pending entry after real drain and accepts a new warning:
  `events-dev/warning-recovery.*`.
- The public cycle-pressure red is retained in `events-dev/gc.stderr.log` (entry
  JS_EXCEPTION), with the collector behavior localized against the pinned
  engine's `js_map_mark`: WeakMap values are marked strongly. Native object
  ownership passes the unchanged 6,000-cycle public allocation-pressure case;
  the final supplier repeats that engine-sensitive check separately.
- `events-dev/retirement.*` proves the separately controlled TLS exit barrier:
  CLOSED has zero engine/listeners but retained payload/operation/helper; zero
  quiesce remains pending and destroy BUSY; releasing the gate permits actual
  exit/join and zero operation-data before destruction.
- `events-dev-oracle/` preserves a development launcher Exec-format setup error
  and an initially wrong assertion about inherited Error.prototype instances.
  After using the explicit loader and the original Oracle's actual instanceof
  rule, `events-dev-oracle-fixed/report.json` has nine matches. These development
  attempts are not relabeled as sealed evidence.

The 016 supplemental ordinary C Native3 Windows red is outside the package and
uses only its supplied public header/archive. Sources and raw records are in
main `out/qaplet-m3/05-warning-handles.c`, `05-warning-handles.mjs` and
`05-warning-handles-01617ea-absolute/report.json`. Creation succeeds with three
publicly observed handles, but crossing the soft threshold wrongly accepts the
listener; the fixture detects that and entry returns JS_EXCEPTION. The first
relative-path MODULE_RESOLVE attempt remains at `05-warning-handles-01617ea/`.
Against the fix, the same public fixture passes with RangeError/code checked,
one retained listener and quiescent cleanup:
`05-warning-handles-fixed-absolute/report.json`. The fixed development catalog
also passes the shared operation-cap refusal, real same-stderr BUSY/drain and
held-helper close cases (`events-dev-complete-admission/report.json`, 21 cases).

## Immutable supplier and consumer results

All main paths below start at repository-root `out/qaplet-m3/`. Worktree-local
regression paths are explicitly marked. Every SDK was built on Ubuntu with main
physical `.cache/`, per-process core.autocrlf=input and no inherited GIT_DIR.
Native Windows consumes the supplied bytes with normal user credentials; no
Windows compiler or SDK build is used. The earlier restricted-context startup
failures remain in the prefactor record, not platform success claims.

The immutable 016 run is retained as an earlier candidate:

| Receipt | Actual result |
| --- | --- |
| `05-sdk-01617ea/workflow.json`, `sdk-build.json` | PASS, frozen source 01617ea |
| `05-consumer-01617ea/report.json` | PASS, 19 external public C/CLI cases |
| `05-windows-01617ea/report.json` | PASS, identical supplied bytes, 19 cases |
| `05-oracle-01617ea/common.json` | PASS, nine fixed original Node matches |
| `05-oracle-windows-01617ea/common.json` | PASS, nine fixed original Node matches |
| Both Oracle `differences.json` | Two deliberate mismatches: missing async-resource export and rejected captureRejections true; neither is promoted to support |
| `05-observer-01617ea/report.json`, Windows counterpart | PASS, public dynamic missing-export SyntaxError and absent code, with unmodified sealed companion |
| 05 worktree `out/ee-engine-01617ea/` | PASS, 45 development replay cases plus public ordinary C compile |
| 05 worktree `out/ee-loop-01617ea/` | PASS, 68 development replay cases plus public ordinary C compile |
| 05 worktree `out/ee-tty-01617ea/` | PASS, 37 development replay cases plus public ordinary C compile |

Its recipe is `7937c9894afe9e5b8037818e2eacb46d5b6cbc0850fe6fcb669da6f27024a586`,
SDK `eec45798cc3aeaebadca6479a468147f845b7c99c1cb5c59978b3d7f278b786f`,
sealed ZIP `07628db4566c29faa988586cf986ddf9aaa2af2d57d2c6a6cdb918aff663b636`,
CLI `04d73404925577501670da84984489bb2da7a23e6cb0959036e8b42e3815d635`.
The sealed consumer compiles outside source at `/tmp/qaplet-sdk-consumer-hu8aj3c_`
with only SDK include/archive and standard system headers. Retained ZIP members,
compiler/linker/audit commands and original packer diagnostics are in its evidence
directory. Consumer hashes are `39eadd235aa4e305c9099f21b5bb56b27a6bec908c6d2ceefc9c76f002ee4372`
(events) and `579e929ba116026ef6b7587f632e5b36241273cbcbab58c95abe50b45733fe5b`
(controlled helper). These originals do not cover the later Native3 correction.

The final fixed-source run supersedes 016 for acceptance without changing its
original receipts:

| Receipt | Actual result |
| --- | --- |
| `05-sdk-6d885a8/workflow.json`, `sdk-build.json` | PASS, clean immutable source `6d885a8013cf81dc5ce21fac631e968a70cf8d64` |
| `05-consumer-6d885a8/report.json` | PASS, 21 sealed-package cases outside source |
| `05-windows-6d885a8/report.json` | PASS, 22 cases on identical supplied bytes, including Native3 ordinary rejection |
| `05-oracle-6d885a8/common.json` | PASS, nine raw fixed-Oracle matches on Ubuntu x64 |
| `05-oracle-windows-6d885a8/common.json` | PASS, nine raw fixed-Oracle matches on native Windows x64 |
| Both final Oracle `differences.json` | Two exact expected unsupported mismatches each, retained as mismatch/nonzero |
| `05-observer-6d885a8/report.json`, Windows counterpart | PASS, missing export is SyntaxError with absent code |
| 05 worktree `out/ee-engine-6d885a8/` | PASS, 45 actual development replay cases plus ordinary public C compile |
| 05 worktree `out/ee-loop-6d885a8/` | PASS, 68 actual development replay cases plus ordinary public C compile |
| 05 worktree `out/ee-tty-6d885a8/` | PASS, 37 actual development replay cases plus ordinary public C compile |

The final recipe is `f4bc345877b50772e2e9c83c1b681361a3be7f111455be7755aa1ffb3ad27a2a`,
SDK `c5467bf2a3f4d457ad8f8f8d1cdee2380d154d694ca6708ff55aca470a09e197`,
sealed ZIP `2da2a467f5fde1681338e8015cbb742dc4096cf32119ecb78f84cb37872ca757`,
CLI `8f7fda1b0533f2163c9a7f1ee3acb3a99b5af02ec4eaf9b5069c49eef124ea65`.
The final external consumer compiles in `/tmp/qaplet-sdk-consumer-7mmt7f2i`
against extracted SDK headers/archive only, retaining exact inputs before any
compiler/helper executes and verifying the package, locked source and toolchain
again afterwards. Its supplied consumer hashes are:

- events: `40e35ab29c4ff8cae7f5bfd5d1af272165ddddcb074ac2fdc4ff37b9eb33ed17`
  (2,921,705 bytes);
- controlled helper: `498ac8146d26bd9499765b7d46a6e554a6f995d6460718d0e0e3c4fb458c2d72`
  (2,920,724 bytes).

Both native hosts consume the same CLI/consumer byte identities. Windows records
before/after hashes, never compiles, and measures native x86_64/page size 4096.
Native3/operation-slot rejection, actual BUSY/queued drain, low-native recovery
and TLS physical retirement are separate cases. Engine allocation refusal/GC
cases and the held-helper probe remain individually labelled, not ordinary
platform support evidence. Public C assertions prove first cause, no JS cleanup
callbacks, CLOSED engine/listener release and retained native duties until the
real barrier. Generated capability/declaration CLI contracts also pass (six).

The frozen build command is the matching main entry:

```sh
env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.autocrlf GIT_CONFIG_VALUE_0=input \
  python3 scripts/dev.py build-sdk --repo /mnt/d/Workspace/dairn/qaplet \
  --source-ref 6d885a8013cf81dc5ce21fac631e968a70cf8d64 \
  --output-dir out/qaplet-m3/05-sdk-6d885a8 --timeout 1800
```

Its frozen `source/scripts/sdk.py node-events-consume` executes the package-only
consumer with explicit main-root QuickJS/toolchain/helper/build caches and pinned
distributed loader. `out/qaplet-m3/05-run-supplied.py` records normal-user Windows,
fixed original Oracle and companion observer commands; its exact helper copies,
argv, source/fixture/archive/binary identities and raw logs are retained in each
output directory. Replays use the existing linked-worktree `dev.py check-fast`
entry with explicit final supplier report/directory and distinct engine/loop/tty
output directories. They remain development-only and preserve false
evidence_verified/cross_verified/full_verified/release_ready flags.

## Scope and integration duties

Ordinary public cases cover defaults 256/4096, custom 2/3 caps, duplicate records,
0/Infinity warning maxima, caught precheck errors without core FAILED, poisoned
inherited RangeError.code setters, quota recovery during dispatch/once and after
real warning drain, stop and true allocation first-cause preservation, normal
close and no JS cleanup callbacks. GC pressure and actual allocator refusal are
engine-sensitive cases; TLS/helper exit is a separately labelled controlled
probe. None is substituted for native-platform evidence or private allocator
counts. Linux x64 and native Windows x64 actual page size is 4096; other targets,
ARM64/64K, long durability and release gates remain not_run/partial.

The fixed Oracle uses original Node v24.21.0 archives/executables and pinned
flags, verifies runtime/profile, preserves raw unchanged fixtures and stream
logs, and binds source/recipe/SDK/CLI/launcher identities. A recorded OS launcher
supplies supported real regular-file stdio and forwards raw bytes; it never
rewrites fixture source. Warning presence is compared explicitly; full warning
text, PID and stack wording are not asserted. Independent fixture assertions
check class/code/context/identity and partial orders rather than whole messages.
The two unsupported differences are named cases, not an allowlist hiding new
mismatches. Capability data remains partial/all-platform not_run, not verified
from unsupported negative cases or unexecuted targets.

The 06 joint EE/EventTarget total case, mutable EE default captured by newly
constructed EventTarget (AbortSignal default zero), and CJS/ESM constructor-value
cache are real shared integration duties. 06 owns the shared-default follow-up;
root will serialize its source and repeated recipe evidence. Root assigned the
concrete constructor-cache/dispatcher bridge to a separate fresh combined
integration task after 05/11 merges. No second constructor, fake Module default,
global registry or public ABI growth is introduced here. Existing standalone
evidence is not generalized to that later combined source.
