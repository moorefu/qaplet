# Ticket 09: Buffer, text codecs and actual backing ownership

The implementation is frozen at product source
`d9577e23080cfdf0724bf3b9849d2f2e101bb107`, including accepted Events/CJS
integration `98323ef` and integration ancestor `213edf5`. The later integration
`074506e` contributes only the explicit *.cjs LF checkout policy; the post-merge
recipe check is recorded below. This record distinguishes development tracers, selected
engine input validation and ordinary supplied-product acceptance. The declared
ticket09 implementation and local vertical validation are ready for independent
review; this record does not issue independent review or full M3 acceptance.
Parent M3, ticket 10 numeric methods, other platforms,
actual ARM64 64K, durability and release gates remain separate.

## Behavior and ownership

`src/node_buffer.c/.js` implement alloc/from/allocUnsafe, byteLength/isBuffer/
isEncoding/concat, and toString/write/fill/copy/equals/compare/subarray/slice.
The codec covers UTF-8, UTF-16LE/UCS-2, ASCII, latin1/binary, hex, base64 and
base64url with their declared aliases. Encoding counts before allocating, writes
complete UTF-8/UTF-16 units within its destination, and handles Oracle-defined
malformed/truncated inputs. Fill constructs a stable prefix in the actual target
and expands it with captured TypedArray.set; overlapping patterns and a full
backing quota need no additional backing or untracked scratch allocation.

One concrete cached module object supplies ESM default and CJS require exports;
the initial named/global Buffer is the same constructor. Bare require.cache
injection and node: prefix bypass follow the existing explicit CJS dispatcher.
There is no synchronous arbitrary ESM evaluation or generic provider registry.
Actual missing numeric methods retain their natural TypeError shape.

Global TextEncoder supports encode/encodeInto. TextDecoder supports UTF-8 and
UTF-16LE labels, streaming, malformed input replacement/fatal errors and BOM
handling. Fatal stream errors reset the decoder. Primitive/string-conversion
rules and relevant error class/code fields are checked against the fixed Oracle.
Methods capture the actual intrinsics before user JS; mutable global helpers are
not looked up for internal decoding, view validation or backing mutation.

The single Buffer/default managed-backing/engine limits remain 8/16/64 MiB.
Ordinary ArrayBuffer storage uses the explicitly versioned engine observer, not
a Buffer wrapper finalizer, WeakMap key lifetime or a raw address retirement
guess. The observer owns one bounded SDK metadata record, reports actual retained
inner allocator payload, follows successful transfer ownership and retires only
after storage free. Shrinking byteLength does not discharge retained capacity.
The owner Runtime remains alive through engine finalization and no blanket
counter reset is used at stop or close.

Fixed, resizable, transferable and growable shared inputs are implemented.
Runtime SAB callbacks allocate their actual maximum storage through the same
bounded engine allocator, track actual duplicate/free references in their own
allocation header, and retire only the last actual allocation owner. Exact
allocation membership is verified before adoption. Arbitrary externally owned
storage is rejected rather than exempted from accounting. Cross-Runtime sharing
through private engine APIs is not a public SDK capability.

Native guards capture resize/transfer/transferToFixedLength, complete user
numeric conversion, re-read the actual backing and precheck physical growth.
Admission is checked before and after conversion. Known quantitative refusals
are catchable RangeError/ERR_QAPLET_LIMIT and preserve the Runtime. One locked
acceptance point prechecks both backing capacity and the new record's known
native metadata, allocates/counts that record without an unlock gap, and reserves
backing before private construction. JS/engine allocation occurs outside the
mutex. Failed private construction releases actual storage before withdrawing
the reservation. Already adopted aliases need no new metadata. Actual engine
or calloc refusal permanently latches the original core failure.
Observers and snapshot updates run no JS/engine allocation under the Runtime
mutex. The existing self-locking native/backing interfaces retain their
contracts; only the concrete joint acceptance uses private locked helpers.

TextEncoder output remains subject to shared backing and engine/native totals;
it is a Uint8Array and does not inherit the single Buffer limit. A low public
Buffer=8/backing=16 configuration accepts a twelve-byte encoded output while
retaining the output's .buffer responsibility until its last reference drops.

`allocUnsafe` clears storage. Buffer allocations are unpooled: observable slab
byteOffset/byteLength and slab-transfer protection differ from Node's pooled
allocation behavior. The legacy numeric constructor also clears and
does not emit Node's deprecated-constructor warning; these are declared safety/
compatibility differences, not verified uninitialized-memory behavior.

`compat/matrix.json` and its generator include the actual partial provider,
globals, cases and absence of future numeric methods. Generated declarations
are shipped in `types/node-buffer.d.ts`, referenced by the existing module type
entry. No entry is promoted to verified or all-platform execution by these local
results. Existing public Qaplet POD layouts and enum values are unchanged.

## Engine input boundary

See [the scoped promotion record](09-input-promotion.md) and the preserved main
`out/qaplet-m3/09-input/` originals. Upstream Commit/Tree/VERSION remain fixed.
The ordered third patch is `62b60a0fa687d8a15dda56c2ad504bdb5d6a36c3271476c172feda8619ced613`;
patchset is `b41422f0a5e074c7a4d0bb08afe5f8bc2ac239bc8565514f04a531a1ae20043b`;
engine compatibility is `5ca3f7ea484238e8fa07babcfb28979c384ea64d86676cd932ca6a63c607258f`.
The old cache was not edited. Root independently materialized and verified the
new main `.cache/quickjs/<commit>-b41422f0a5e074c7/source` from the locked Git
objects before applying ordered overlays.

The selected candidate remains preserved. Root promoted only canonical state
after the recorded system-C and same-byte Ubuntu/Windows APE engine probes,
input/toolchain identity checks and scoped legacy runs. The final canonical LF
SHA is `c58b87d1a1e79c0a226236ab1618058d8f8a0a35ae293eacccdcbd54cf8f4080`;
input_id is `1fb84fe2700ecd0c97403a71bde8d0a7ce20e30458975b28963652deab1ead3a`.
Those controlled reports remain controlled; the legacy Windows profile retains
its recorded pipe-route refusal and optional privilege gap.

## Public validation scope

The unchanged file fixtures and package-only C seam follow Q5/Q47/Q53. Oracle is
the original locked Node v24.21.0 with `--require-module --no-addons
--unhandled-rejections=throw`. Linux/Windows executable and original archive
identities are kept separately from product identities. Acquisition/signature
scope remains the original ticket 01 record.

`scripts/node_buffer_acceptance.py` uses actual regular files for stdin/stdout/
stderr and preserves raw bytes, argv, exit status and timeout state. The nine
fixtures cover construction/copy/sharing/default identity, text methods,
TextEncoder/Decoder, error fields, mutable backing/late coercion, 169 literal
encoding inputs with 1,014 bounded writes and 91 decodes, captured intrinsics,
CJS/ESM/cache identity, and copy coercion/negative/nonfinite indices plus
DataView/multibyte typed-array targets and detachment. `scripts/node_buffer_oracle_cases.mjs` generated only
the literal corpus with the fixed original Oracle; the resulting fixture runs
unchanged on both products. Missing-target execution is never inferred.

The C consumer uses only the sealed public include directory/archive and is
compiled outside the source. Its checks use copied public snapshots and actual
capacity relationships, not private Qaplet fields or allocator counts. Cases
retain only .buffer, a narrow view or a sibling, verify one shared charge and
physical recovery, cover resize/transfer/zero and SAB maximum
storage, fill at the full quota, and compare stop-time retained capacity against
the earlier public checkpoint. It also tests reusable metadata-budget refusal, alias admission at that
exhausted budget, original first-cause preservation after actual heap
exhaustion and actual CLOSED retirement.

The native metadata fixture derives a low total from a public creation snapshot
and lowers the existing M2 operation/process capacities to a valid intersection;
it expects RangeError/ERR_QAPLET_LIMIT, OPEN with no termination reason, and
recovery after actual release. The original 2dc SDK and its metadata-memory
expectation were wrong at this seam; they remain preserved, superseded evidence,
not B22 acceptance. The separate twelve-MiB engine heap case permits a first
eight-MiB Buffer but actually refuses the second, permanently retaining
MEMORY_LIMIT after a later stop request. No fail-at-N behavior is used. The
engine-specific observer probe is a
separate scoped input test and is not ordinary Buffer acceptance.

## Preserved development results and failures

Paths beginning `out/qaplet-m3/` are in the main workspace. Short `out/09-*`
paths below are retained in the isolated `qaplet-m3-09` worktree.

- Initial `out/09-red-construction/` contains the wrong --node argument attempt
  and corrected --compat=node absence check. Its PowerShell diagnostic
  redirection is not raw differential evidence.
- `09-sdk-construction/` was refused for a generated capability digest based on
  CRLF bytes; `09-sdk-construction-lf/` was refused before build for a mistyped
  ref. `09-sdk-construction-lf2/` built source `428adde`, then the public run
  truthfully refused ordinary backing adoption: inner QuickJS arenas prevent
  exact adoption through the outer allocator alone. This drove the explicit
  observer patch; no cached engine was patched in place.
- `09-sdk-controlled-052244c/` is the selected candidate SDK with equal before/
  after source inventories. Its construction/errors/mutable files passed, but
  text fixtures were red for an extra two-byte UTF-8 continuation. Exact byte
  diagnosis remains `out/09-text-diagnosis/`.
- `09-consumer-controlled-052244c/` retains the original sealed consumer compile
  refusal for the incorrect public enum spelling NUMBER; it was corrected to
  DOUBLE. `09-c-consumer-controlled-57dc371/` and same-byte Windows
  `out/09-controlled-windows-public-c/` pass their original public C scope.
- Explicit development-only relinks `09-provider-relink-f9cc287/`,
  `09-provider-relink-c33d76d/`, `09-provider-relink-c3bbc5c/`,
  `09-provider-relink-6cf185f/` and `09-provider-relink-2dc41cf/` retain fixed
  provider/header/CLI source, original archive/headers/helpers, object and map
  identities and proof that the archive's old node_buffer.o was not selected.
  They are not ordinary suppliers and do not update their original metadata.
- Red traces retain full-quota fill, fatal-stream recovery, object-input,
  captured-intrinsic and text-conversion findings. An initial fatal/fill fixture
  incorrectly expected alloc(0) to validate fill; its Oracle failure remains
  `out/09-fatal-fill-arguments-red/`, and the fixture was corrected to the actual
  zero-allocation behavior.
- `09-c-consumer-controlled-c3bbc5c/` retains the invalid low-native-total
  configuration attempt (existing M2 default operation data exceeded that
  total). Corrected `09-c-consumer-controlled-6cf185f/` passed its then-current
  expectation for metadata exhaustion and stop during numeric conversion. The
  metadata expectation is now explicitly superseded: a known public native
  quota must be a recoverable operation refusal, not a permanent allocation
  failure. Its stop test remains its own unchanged scope. The earlier Linux Oracle path typo is an unexecuted attempt under
  `out/09-controlled-linux-f9cc287/`; corrected `-2/` is the actual passing run.
- Ordinary combined `09-sdk-combined-37f1a6d/` passes supply. Native Windows
  `out/09-combined-identity-37f1a6d/` passes its explicit identity/construction/
  mutable/text/corpus subset; later argument refinements do not relabel that
  supplier as final-source acceptance.
- The final development tracer `out/09-all-public-controlled-2dc41cf/` passes
  all eight raw public fixtures against the fixed Windows Oracle. Ordinary
  final acceptance must use the subsequent complete supplied SDK, not this
  development artifact.

## B22 metadata correction and replacement validation

The independent root review identified that the first implementation reserved
backing and then let the generic SDK allocator latch a known native-metadata
quota refusal. Public-C red commit `ba6f5d8` was compiled against the untouched
ordinary `2dc41cf` sealed archive, using only its public include directory.
`out/qaplet-m3/09-metadata-red-ba6f5d8/report.json` records FAIL with public code
11/lifecycle 3/cause 11. This proves the incorrect permanent outcome; it is not
relabelled as an actual system calloc failure.

Commits `5a18046` and `5f61759` implement the joint acceptance above and extend
public fixtures. The explicit development relink
`out/qaplet-m3/09-provider-relink-5f61759/` records original 2dc archive/header/
helper identities, frozen source, before/after inventories, all three replacement
objects and both architecture link maps. It proves that old node_buffer,
node_resources and modules archive members were not selected and that the
Runtime layout is identical. Its original supplier metadata remains unchanged;
it is a development tracer, not ordinary supply.

`out/qaplet-m3/09-metadata-green-5f61759/report.json` and
`out/qaplet-m3/09-full-c-green-5f61759/report.json` pass their controlled public-C
scopes. The same full C APE plus all nine raw fixtures pass native Windows in
isolated `out/09-metadata-cli-green-native-5f61759/report.json` against the fixed
Oracle. The earlier sandbox attempt is retained under
`out/09-metadata-cli-green-5f61759/` with an interrupted record: both supplied APE
and locked Node repeatedly timed out there. This does not replace actual
normal-user execution or alter host settings.

The first copy-edge fixture tried transferring Node's protected pooled
Buffer.from backing. That Oracle refusal was a fixture error; the corrected
fixture uses a normal explicit ArrayBuffer on both products. Original red and
corrected raw runs remain in `out/09-copy-edges-red/` and the development green
reports. The unpooled observable difference is declared in the capability
matrix rather than asserted as Oracle-equivalent slab behavior.

The first replacement ordinary supplier `out/qaplet-m3/09-sdk-083d0f6/` and
outside-source public C `out/qaplet-m3/09-consumer-083d0f6/` pass. Its nine file
fixtures pass in `09-linux-083d0f6/`; isolated engine/loop profiles at
`out/09-check-{engine,loop}-083d0f6/` execute 45/68 runtime cases successfully.
These remain that source's scope. A final concrete receiver-ordering concern
then revealed that a guarded invalid receiver could invoke valueOf before its
intrinsic TypeError. The committed mutable fixture `0064f6f` passes the fixed
Oracle and fails this old APE in isolated
`out/09-mutable-receiver-red-0064f6f/`. Direct inherited-pipe attempts on Windows
were unsupported and do not count as behavioral evidence; the recorded red
runner uses regular files.

Fix `d9577e2` captures the real ArrayBuffer.prototype.resizable getter in each
native guard's engine-held function data. It checks ordinary ArrayBuffer brand
and fixed-resize rejection before user conversion, then preserves the distinct
detached-transfer/resizable conversion order. No public/private Runtime layout
grows. The same mutable fixture covers ordinary/shared/wrong/fixed and detached
fixed/resizable receivers. Explicit development relink
`09-provider-relink-d9577e2/` and isolated
`out/09-receiver-green-d9577e2/report.json` pass all nine public fixtures.

## Final ordinary supplier and consumers

All paths in this table are relative to the main workspace unless explicitly
prefixed with the isolated worktree path.

| Actual execution | Result and exact original |
| --- | --- |
| Ubuntu fixed-source supplier | PASS `out/qaplet-m3/09-sdk-d9577e2/{workflow.json,sdk-build.json,source-snapshot.json}`; immutable source before/after matches |
| Ubuntu public file CLI / original Node | PASS 9/9, `out/qaplet-m3/09-linux-d9577e2/report.json`; regular-file raw stdin/stdout/stderr retained beside it |
| Ubuntu sealed SDK public C | PASS `out/qaplet-m3/09-consumer-d9577e2/report.json`; only the extracted public include/archive, outside source `/tmp/qaplet-sdk-consumer-lbt50bb6` |
| Native Windows public CLI / original Node and supplied C | PASS 10/10, `out/qaplet-m3/09-windows-d9577e2/report.json`; same CLI SHA and same C APE SHA as Ubuntu, regular-file raw bytes |
| Targeted old engine regression | PASS 45 runtime cases, isolated `out/09-check-engine-d9577e2/{workflow.json,local-check.json,selected-sdk.json}`; actual 1,000 public lifecycle cycles; public C smoke is compile-only |
| First targeted old loop regression | FAIL 67/68, isolated `out/09-check-loop-d9577e2/`; `qaplet-host.m2-wait-concurrent` failed the existing sdk_wait.c:138 conjunction |
| Exact supplied failed wait case replay | PASS once, isolated `out/09-wait-replay-d9577e2/`; no rebuilding or test change |
| New targeted loop profile attempt | PASS 68 runtime cases, isolated `out/09-check-loop-d9577e2-replay/`; actual 1,000 public lifecycle cycles; first failure remains failed |
| Original Oracle/archive audit | PASS `out/qaplet-m3/09-final-oracle-inputs/report.json`; original Linux/Windows archive members exactly match executable bytes; input identity scope independent of product source |

The first loop assertion combines pthread_join, the producer's public operation
success flag and an elapsed interval. Its diagnostic does not identify the
failed conjunct. The producer observes public snapshot.driving before its
sixty-ms release gate, so a guessed gate/owner start race is not claimed as the
cause. The unchanged supplied case and one new complete loop attempt pass; no
root cause, contract relaxation or erased failure is asserted. These profiles
remain development checks, with evidence_verified/cross_verified/full_verified/
release_ready false. They do not become formal M3/Full/64K gates.

Both final post-merge profiles compare the actual current recipe with the
supplier and record `14fbbea0d657bc4d4deb68f53b089fae42eaf13e49d6b417c66fabec0aca3822`.
This proves that the latest integration's *.cjs checkout policy and handoff
metadata do not alter the supplied product recipe. Preflight also passed in
isolated `out/09-preflight-083d0f6.json`; later targeted entries run their own
preflight and actual recipe checks.

| Frozen input/artifact | SHA-256 |
| --- | --- |
| SDK recipe | `14fbbea0d657bc4d4deb68f53b089fae42eaf13e49d6b417c66fabec0aca3822` |
| Sealed SDK ZIP | `c1ee90cf5069b03099fedda95c97b46fa5f62c00baebc4c278f42acd88e50ea0` |
| Static SDK archive | `e6284894eb42a61960fdb0771a3fa766718984b18db337f1db4e0c0ac72ac296` |
| qaplet.com | `5bf556704a11b4a0284a325905f8320972bd2fc218116e496b9a39f44326facd` |
| qaplet-host.com | `3bb951d69028e0033471e94d10f7d3a8b500a9e34d6c3ec5cc65790afde52713` |
| Package-only C source | `d2f863129499e5b1bc1e3be8ee169aa048e55e5ef55f632001c06fccf8c7138d` |
| Package-only C APE | `5e9a5bbec6cf5a57a12a1fdb96999685b22d6f59723d89d757baa2a2c1b3d052` |
| Original Linux Node executable | `7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c` |
| Original Windows Node executable | `ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32` |

The actual executable paths are main
`.cache/node-oracle/v24.21.0/executables/{linux-x64/node,win-x64/node.exe}`.
Original archives remain main `.cache/node-oracle/v24.21.0/`, bound to
`toolchains/node-oracle.lock.json` and the retained SHASUMS. Original signature/
acquisition verification remains ticket01 scope; this local audit checks
unchanged archives and exact members rather than claiming a new download or
signature verification. No npm package was needed for this declared Buffer/text
subset; npm application acceptance remains tickets40/41.

The supplier ran the matching main entry with explicit `--repo`, full
`--source-ref d9577e23080cfdf0724bf3b9849d2f2e101bb107`, a new main output path
and `--temp-root /tmp`. Its inner frozen `source/scripts/sdk.py` performed the
build with explicit main caches. The package-only application ran that frozen
`scripts/sdk.py node-buffer-consume --build-report ../sdk-build.json --artifact
../artifacts/qaplet-host.com`, explicit main source/toolchain/helper caches,
actual native loader and a new output/report directory. The differential runner
used the frozen `source/scripts/node_buffer_acceptance.py`; actual argv,
compiler/loader/packer identities, source inventories, ZIP-member identities,
map/import audits and raw paths are in the originals above. No dev relink object
appears in these ordinary links.

## Handoff and limits

The worktree `.cache/worktrees/qaplet-m3-09` and its `out/` are retained for root
handoff/cleanup, as are all main `out/qaplet-m3/09-*` suppliers/consumers and
failed attempts. The outside-source consumer and exact extracted inputs are
recorded/retained by the consumer report. Reusable caches remain only under the
physical main `.cache/`; no cached engine or compiler was modified in place.
The earlier CJS-only line-ending refusal and exact LF normalization audit remain
isolated `out/09-eol-audit.json` and `out/09-check-{engine,loop}/`; their matching
successful runs retain the distinct `-lf` output names.

The review manifest labels this document and the input-promotion narrative
aggregate. Actual original raw reports are neutral common references; the
input-lock standards document is standards/reference. File-backed evidence paths
are relative to the main workspace for root's packet builder. No axis review
findings are supplied to the other axis.

Matrix/provider status remains partial because future numeric methods and the
rest of the Node surface are absent. Declared safety/unpooled differences remain
explicit. macOS, other CPUs, Windows ARM64, actual ARM64 64K, durability, formal
Cross/Full/release and official M3 gates remain not_run/partial. Building an
ARM64 slice and auditing it does not claim execution on an ARM64 host. Independent
Standards/Spec review is pending root dispatch. No CI, push, PR, global
environment, mount or compiler configuration was changed.
