# 06 EventTarget and Abort validation

Ticket 06 implements declared Node-mode globals through the already confirmed Q5/Q47/Q53 seams: unchanged public file CLI fixtures and a sealed-package, outside-source pure C application. The independent resource factory/getters from 05 remain the public budget interface. No new seam interview, Node timer globals, invented `node:abort`, or EventTarget exports from `node:events` are introduced.

## Source and responsibility

The isolated branch `codex/qaplet-m3-06` was created from accepted integration `63cc7d82e2a51ab5ff95e9d11b642fbf609e3782`; ancestry was checked. It consumes the independently supplied resource prefactor `e7eed9d73e0dec85f313a768ed37a3aa0079ecc5`, actual EventEmitter/warning ownership source `01617ea4b793cad89b851e5c069dac46b02a6368`, and required warning auxiliary-admission correction `6d885a8013cf81dc5ce21fac631e968a70cf8d64`. The isolated known/uncertain handle-room fix `baf0eab246b79ffc8ac7e63c53195253fb73e325` is preserved. Latest accepted integration documentation `5dec743` was merged before handoff.

Product candidate `c87361439a1798174e6173c877477683bedc2938` passed the ordinary CLI differential and relevant existing regression profiles. Final candidate `6e362cf842ac289560c74e2471288cc3d7cd5a4b` changes only the new public C fixture to observe deferred listener errors during the owner drive, rather than incorrectly expecting an error from synchronous entry. Each report stays bound to its actual source and recipe; earlier receipts are not relabelled as final-source runs.

`src/node_abort.c/.h` owns actual native-class target state, listener tickets, observed-signal roots, and unreferenced generic timer tokens. `src/node_abort.js` owns the Event/Target/Signal algorithms. Actual-object private fields/native marked state replace rooted WeakMap values, whose pinned-engine marking can retain a key through callback/reason cycles. The state outlives engine finalizers; explicit shutdown precedes timer disposal, and state disposal follows engine destruction. No generic init registry was added.

The shared listener ledger charges user registrations and applicable private signal-option/composite algorithms. Duplicate/preaborted registrations consume no extra quota; failed compound acceptance rolls back its reservation; genuine unlink retires the registration immediately while traversal-held JS references remain heap charged. Callback delivery and all JS property access remain owner-only. `stop`, exception termination, real FAILED, and `close` release retained native responsibilities without invoking user cleanup listeners. Existing drive `IDLE` is not application finalization: live registrations remain charged until their actual unlink or explicit close.

The authorized shared soft-default follow-up adds one private owner-only Runtime number initialized to 10 and concrete warning get/set helpers. The existing validated EventEmitter accessor uses it; EventTarget captures it at construction, and AbortSignal starts at 0. Legal 0/Infinity and distinct Runtime defaults are covered separately from immutable hard listener caps. No public ABI layout, constructor cache, or additional builtin export is added; later CJS constructor sharing remains integration work.

## Inputs, commands, and ordinary evidence

All paths below are under the main checkout `out/qaplet-m3/`. SDK/APE builds run only on Ubuntu, using locked reusable inputs in the main physical `.cache/`; Windows consumes identical supplied bytes in the explicitly authorized ordinary-user execution context. Per-process `core.autocrlf=input` is used. Each supplier retains source snapshot, recipe, complete package manifest, SDK/archive/APE SHA-256, compiler/link commands and raw logs; each consumer retains its sealed extraction, exact public C source/header/archive identities and executable audits. Oracle reports bind the raw fixture, fixed original Node executable, acquisition/input lock and actual flags. No npm input is used by this ticket.

- `06-red-fixed-profile/red.json`: first public red, original fixed Node succeeds while accepted 04 supplier rejects the same raw EventTarget fixture (missing global). Earlier flagless ad-hoc observations remain exploratory.
- `06-sdk-c873614/workflow.json` and `sdk-build.json`: frozen Ubuntu supplier PASS for the implementation candidate.
- `06-cli-c873614/differential.json`: all 10 ordinary unchanged fixtures match original Node on Ubuntu x86_64.
- `06-cli-windows-c873614/differential.json`: the same 10 fixtures match original Windows Node, using identical Ubuntu-supplied CLI bytes. The retained launcher changes only supported OS stdio routing to actual regular files, never fixture contents. Its command/fixture/CLI/raw-output identities are retained alongside every product observation.
- `06-engine-c873614-lf/local-check.json`: 45 existing engine-profile cases PASS, including actual 1000-cycle create/close/destroy lifecycle.
- `06-loop-c873614-lf/local-check.json`: 68 existing loop-profile cases PASS, including the same lifecycle contract. These are targeted local runs, not the full M3 platform/soak gate.
- `06-sdk-6e362cf/workflow.json` and `sdk-build.json`: final frozen supplier PASS.
- `06-cli-6e362cf/differential.json` and `06-cli-windows-6e362cf/differential.json`: final-source ordinary differential PASS, 10/10 unchanged cases on each host.
- `06-public-c-6e362cf/report.json`: final sealed-package C PASS, nine ordinary public cases plus one separately labelled controlled-engine GC case on Ubuntu x86_64.
- `06-windows-6e362cf/report.json`: the identical audited Ubuntu-built public and controlled C APE bytes PASS all corresponding cases on Windows x86_64; before/after artifact hashes match. This preserves the controlled scope of the GC case rather than counting it as an ordinary platform feature.
- `06-final-inputs.json`: compact SHA-256 receipt index for final source/recipe/SDK/ZIP/archive/header/public C source/CLI/two consumer APEs, original Node Linux/Windows executables and flags, and the retained reports. Its SHA-256 is `52a095b3cef14a27ad030ddc057ec150c854e317086fe7b257c9e9605f3340f7`.

The ordinary Oracle command is `scripts/node_oracle.py run --suite tests/fixtures/node-oracle/abort-suite.json --cache MAIN/.cache/node-oracle/v24.21.0 --target linux-x64|win-x64 --product-inputs INPUTS --product-command JSON --report REPORT`. The locked original profile is `--require-module --no-addons --unhandled-rejections=throw`; all ten cases use identical raw fixture bytes at both endpoints. Contracts compare public completion, error name/code/identity in the fixture, warning presence and event ordering, not exact warning/stack prose or timing thresholds.

The sealed public C entry is `scripts/sdk.py node-abort-consume --build-report SUPPLIER/sdk-build.json --artifact SUPPLIER/artifacts/qaplet-host.com --loader-dir LOCKED_TOOLCHAIN/bin --output-dir CONSUMER/artifacts --report CONSUMER/report.json`, with explicit main-root source/toolchain/helper/build cache arguments. It compiles only delivered `qaplet.h` and `libqaplet.a` outside the product source tree. Windows invokes the resulting audited fat APE files without rebuilding them.

## Public behavior and lifecycle coverage

The CLI fixtures cover Event construction/properties, capture identity, duplicate suppression, once-before-callback, recursive dispatch rejection, live mutation ordering, callback receiver/object handleEvent, passive cancellation, propagation, initEvent and error descriptors. Abort fixtures cover default DOMException/name/code, exact explicit reason identity, duplicate abort, preaborted signal options, synchronous/transitive any state and event ordering, stable onabort position/raw getter, and deferred listener exceptions that leave remaining synchronous callbacks observable.

Package-only C exercises per-object 2/shared 3 limits, duplicate/preaborted no-op admission, signal-option rollback, independent EE+ET joint totals, once-time unlink, poisoned RangeError.prototype.code setters, continued OPEN state after catchable refusal, and per-Runtime default isolation. Its real referenced generic C timer holds the application while `AbortSignal.timeout` and `any` deliver on the owner. During the timeout callback the provider slot remains counted and rejects an additional timer; after physical retirement the same allocation is accepted. No fake JS timer global or endpoint-specific fixture wrapper is used to obtain an ordinary differential timing result.

Terminal cases verify stop suppresses later listeners/Host effects, close handles a pending entry with listeners/timer, ordinary listener failure finishes the application without FAILED core state, and actual engine-memory exhaustion preserves its MEMORY_LIMIT first cause even after a subsequent stop request. Every successful public C case closes twice, observes zero remaining listeners/backings/timers/engine bytes/modules, reaches QUIESCENT and destroys. Abort does not claim to undo prior external side effects or prove a syscall has exited.

## Controlled probes and retained unsuccessful attempts

- `06-controlled-gc-red-83-c/report.json`: reproduced the old rooted-WeakMap retention red using public WeakRefs/allocation pressure and a separately linked engine-job GC wrapper. The failing old artifact is immutable; no cleanup success is claimed for it.
- The final controlled GC consumer is separately marked `controlled-engine-gc`, not ordinary platform evidence. It invokes the pinned engine GC before public engine jobs through a linker wrapper; it does not inspect Qaplet private fields or assert allocation counts. Public liveness observations cover reason===signal, Event/target/callback cycles, signal-option source/owner retention, any weak sources/observed result, unobserved/observed timeouts, and Node's onabort placeholder retention. Intentional observed roots remain charged until real release or close.
- `06-oracle-controlled-retention/report.json`: original Node probes with the actual additional `--expose-gc` flag, copied unchanged sources, raw logs and executable hashes. They are explicitly controlled engine exploration, not locked ordinary differential evidence.
- `06-oracle-timeout-probe/report.json`: separately labelled original-Node timing exploration; package-only C proves actual product owner delivery.
- `06-public-c-ownership-42902e4/report.json`: historical harness failures expected zero counters at drive IDLE and FAILED for Stop. The corrections preserve the established public lifecycle contract rather than changing product completion behavior.
- `06-public-c-c873614/report.json`: 9/10 cases pass, including mixed totals and controlled GC; the sole new exception harness failed because `run_entry` correctly returned 0 before its deferred owner-drive error. Final fixture source corrects that observation boundary.
- `06-engine-c873614/` and `06-loop-c873614/`: entrypoint recipe refusal before product execution, caused by a few working-copy final CRLF bytes. Files were normalized only after their LF hashes matched the committed supplier; the `-lf` reports above are the actual successful runs.
- Other earlier blocked/mistaken runner or metadata attempts remain with their original reports and raw logs. In particular restricted Windows execution hangs are retained separately from normal-user supplied-byte validation and are not diagnosed as a product failure.

## Capability and scope

The capability schema/validator now accepts an explicit `global` selector. Generated declarations describe the five actual globals and installed methods; AbortSignal construction remains private/illegal. Static rows remain partial/not_run for unrun platforms, with controlled GC marked separately. Event timestamp uses the Runtime's monotonic creation epoch, rather than Node's process epoch. Legacy DOMException constants and undeclared Node event helper exports remain absent. The generator preserves implementation JS bytes in C using standard escaped question marks; both JS and generated header are recipe inputs and `embed_node_abort.py --check` runs in preflight.

Preflight and all six capability negative/drift contracts pass. No CI, push, PR, five-host result, real 64K execution, npm compatibility result, full soak, or release acceptance is claimed. The parent owns final aggregate review/integration and later constructor-sharing glue.

Final recipe SHA-256: `6e5c75982ebc9217eb4bc99d02443e77bf3be69ef041eac35ea39aed0c534126`.
SDK identity: `c3b33f634a258021ccbab8b648ebeaa063bc312680d75545402a1406f38b36f6`.
Sealed ZIP: `85b73f2f4394b69fab73c9607a5c4d32ea1f17e0070ccc5928c542ee14bca913`.
CLI: `433cf2e8a468a0e6c961352f1c32874438d2b9398bf66ee60e82937d0fca0d61`.
Public C APE: `2dcb2b69ef26b09bf27f30f0f05e2e54dfdc6d0c6eae582a585a1453b1306f9a`.
Controlled GC APE: `7190e52aab2a12b993802d1c215d93ea62c53e227d28d6fa0909f262945ffffa`.
The final CLI and `libqaplet.a` bytes exactly equal c873614; the C source/recipe changed only its deferred-error assertion. Existing c873614 engine/loop reports remain explicitly labelled with their actual supplier identity.
