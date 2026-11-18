# 06 independent review fixes and combined validation

Fresh implementation uses isolated branch `codex/qaplet-m3-06-review-fix`, created from the clean original handoff `31f5d007a86740821bea3034655b4149d435ba74`. The original worktree and [original validation](validation-06.md) remain unchanged. Merge `e5a2b79` incorporates accepted integration `8551e92600ac1e297330ac8b94cdc366c73067cc`: the actual 05 aggregate warning-data reservation/queue/owned-write retirement, 11 CJS component and supervision correction, all source/case catalogs and known-plus-uncertain native-handle admission remain present. Capability/type and embedded JS headers were regenerated with their concrete generators; no generated header was manually resolved.

## Review corrections

P1: an EventTarget signal-option cancellation binding now counts as an actual observer of its source signal and activates composite following. Admission remains compound and rollback-safe: the target registration, source binding, and composite source links each retain their actual listener ticket only after acceptance; failure unwinds through the same removal path. Owner removal recomputes source observation. The target registration strongly holds its signal; source-to-target and composite source/dependent relationships remain weak. No new public field or allocation-count assertion is introduced.

P2: completing a composite removes its own links and root without unconditionally clearing every source root. Existing source unlinking recomputes that source's remaining actual observers, so an independent timeout abort listener continues to retain its signal until real abort, last observer removal, or terminal shutdown. The existing controlled corpus still verifies collection of unobserved timeout/composite/cyclic objects and actual release after abort/removal, rather than turning every relationship into a strong root. Generic native timer ref counts, callback-held slots and physical retirement, core first cause and stop/close delivery suppression are unchanged.

The advisory P3 is addressed by descriptive `ABORT_*` operations in JS and C, argument/result contracts beside the concrete C enum, and `abort_operation_dispatch`. There is no generic initialization registry or speculative dispatch framework.

07 supplied its concrete eager per-Runtime EventEmitter constructor/value prefactor `4c8afe39667488057d3ec960febcefe5f64ae87b` plus corrected public fixture delta `a561a10`, consumed as `0a09dce` and `da16dfc`. ESM, CJS and the value helper use the same cached constructor; primitive capture occurs before user code. Existing shared native warning-default get/set accessors are preserved once, with one factory initialization to 10. EventTarget captures the current value, AbortSignal remains 0, and constructor creation does not reset it. This is only the shared engineering prefactor, not full ticket 07 process functionality or acceptance.

## TDD and immutable supplier

The already confirmed Q5/Q47/Q53 seams are unchanged: public file CLI and sealed-package outside-source pure C; controlled GC remains separately labelled. New regression fixtures are exact original review-probe bytes.

- `out/qaplet-m3/06-review-red-option/report.json`: fixed original Windows Node succeeds, old `6e362cf` supplied CLI fails the same raw `composite-option.mjs` with the remaining work callback. Narrow fix `c24532d` then passes both endpoints in `06-review-green-option-c24532d/report.json`; its own intermediate supplier is `06-review-sdk-option-c24532d` and retains only that source scope.
- `out/qaplet-m3/06-review-red-timeout/composite-timeout-retention-results.json`: original Node with explicit additional `--expose-gc` succeeds; old supplied controlled-GC C bytes fail the independent timeout weak-reference assertion. Minimal fix `8aef07b` removes the unilateral source-root clearing. Its final public C green is retained below, not relabelled as an ordinary GC-supported platform feature.

Final product source is `da16dfc2f2283b83d2867cf6e12d6fd264c4c68e`. Main-matching `scripts/dev.py build-sdk --repo MAIN --source-ref FULL_SHA --output-dir NEW_MAIN_OUT` ran on Ubuntu with main physical `.cache/` and per-process `core.autocrlf=input`. Supplier `out/qaplet-m3/06-review-sdk-da16dfc/{workflow.json,sdk-build.json,source-snapshot.json}` is PASS, retains the immutable snapshot and all compile/link/input/audit logs, and all 241 recipe files match the isolated worktree's raw bytes. No 09 engine input was consumed. Public POD/header remains frozen.

Recipe SHA-256: `59d4b5096c1c9b003cc9e2462b309ee033b4142918daa65fdbb103b181a19a8a`.
SDK identity: `e6f39b4c6f9e6860f4431b696cc7faead16d1a304864b3b7826439d7a49259bd`.
The final receipt index `out/qaplet-m3/06-review-da16dfc-inputs.json` binds SDK ZIP, CLI, archive/header/C sources, audited consumer binaries, fixed Oracle executables/flags and all reports. Old component receipts retain their original source identities.

## Actual combined execution

All following paths are in the main checkout's `out/qaplet-m3/`, except explicitly labelled worktree-local development checks. SDK and all C binaries were built only on Ubuntu. Windows runs the identical audited bytes with normal-user execution and actual regular-file stdio; before/after identities are retained. The retained external helper `06-review-run-supplied.py` changes only harness stream routing for Windows native invocations and never JS fixture bytes. C consumers use delivered public header/archive outside either product checkout, with no private Qaplet headers/fields, fail-at-N allocator assumptions or full-message comparisons.

| Final-source report | Actual result and scope |
| --- | --- |
| `06-review-abort-c-da16dfc/report.json` | Ubuntu PASS: nine ordinary public C cases and two explicitly controlled-engine GC cases |
| `06-review-abort-windows-da16dfc/report.json` | Same supplied C bytes PASS all 11 cases on native Windows |
| `06-review-events-c-da16dfc/report.json` | Ubuntu PASS: 28 existing/new 05 C/CLI cases |
| `06-review-events-windows-da16dfc/report.json` | Windows PASS: 29 cases including native-handle limit 3 |
| `06-review-cjs-c-da16dfc/report.json` and Windows counterpart | Four CJS public/controlled cases PASS per host |
| `06-review-oracle-{linux,windows}-da16dfc/{abort,events,cjs,constructors}.json` | Locked ordinary differential PASS per host: 11 Abort, 12 Events, five CJS and two unchanged constructor fixtures |
| `06-cjs-shared-budget-da16dfc/{linux,windows}/report.json` | Root-provided public C lower-cap CJS-first EE/ET shared-budget proof PASS with the same raw fixture and C bytes |
| Both `events-differences.json` | Two exact declared unsupported mismatches each, retained as mismatch/nonzero |
| `06-review-gc-oracle-{linux,windows}-da16dfc/report.json` | Three original-Node `--expose-gc` probes PASS per host, explicitly outside locked ordinary differential |
| Own worktree `out/06-review-final-engine-da16dfc/local-check.json` | PASS: existing 45 runtime cases, actual 1000-cycle public lifecycle, public C compile |
| Own worktree `out/06-review-final-loop-da16dfc/local-check.json` | PASS: existing 68 runtime cases, actual 1000-cycle public lifecycle, public C compile |

Abort cases retain all old listener-quota/default/isolation/once/signal-option rollback, shared EE+ET totals, owner timeout delivery, stop/close/real engine-memory first cause and listener-exception behavior. The root-provided CJS-first fixture independently proves cached CJS/ESM default/named identity, distinct ET/EE contracts, shared hard refusal, removal and reuse under the delivered C Host's lower limits; it is a product budget case, not a Node budget differential. The ordinary C referenced timer holds real timeout delivery and proves a provider slot is still charged within its callback and available only after physical retirement. Controlled GC reruns the complete old signal/target/callback cycles, weak source versus live owner retention, observed/unobserved timeout/composite and onabort-placeholder corpus, plus the exact new independent-timeout regression. Original-Node liveness/onabort exploration is rerun with its explicit extra GC flag; it is not silently included in ordinary compatibility evidence.

05 negatives preserve low native-storage, aggregate warning operation-data, one-I/O admission/queueing and Windows native-handle 3 behavior. The held-TLS helper probe observes CLOSED while owned data, operation and helper capacity remain retained, zero-wait quiesce reports timeout and destroy is BUSY; only actual executor exit/join permits quiescent destruction. 11 separately controlled allocation/realpath first-cause cases pass. Its failed-close case intentionally retains uncertain source/stdio/process shared quota, records `native_cleanup_complete=false` and expects destroy BUSY; its PASS means correct retained responsibility, never successful cleanup.

Existing six capability drift/negative contracts pass on Ubuntu (`out/06-review-capabilities-8aef07b/` in the own worktree). Matching-source preflight and raw/source/header/recipe checks pass. Development reports keep evidence/cross/full/release flags false. The isolated worktree's absolute Windows `.git` pointer was verified against its exact admin target, then changed only there to the equivalent relative pointer for both hosts; no global Git or WSL settings changed.

Status remains ready-for-agent with execution pending independent re-review and root acceptance. This record is aggregate-only in the unique review contexts; original `validation-06.md` and parent spec/design stay unchanged. No CI, push, PR, input-cache mutation, worktree cleanup, full 07, five-host/actual-64K/soak or release acceptance is claimed.
