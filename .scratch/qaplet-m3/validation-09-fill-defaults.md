# 09 fill default and overload repair

Execution state: implemented_pending_review. Status remains ready-for-agent. Independent root re-review and acceptance are pending. This is aggregate implementation/evidence material, excluded from both review axes.

The fresh `codex/qaplet-m3-09-fill-defaults` worktree starts at integration `46a1638c2abb2fedb96bdbf24ea9ef7559bbd653` and merges unaccepted candidate `4113039ac33bba9f37689a25eb9b4a0ede742c61`. Mechanical pre-fix union base is `ab8476d077e4c89f785e90d31630bf0a457df599`. Accepted05/06/11, root aggregate and the inherited review-context union remain intact. The prior implementation worktree stays read-only. Full ticket07 process implementation and ticket10 numeric methods remain absent.

## Oracle flow and public regression

Before editing product code, the implementer read the actual pinned v24.21.0 executable's embedded `buffer` `_fill` and `internal/util` normalization, plus [v24.21.0 native Fill](https://github.com/nodejs/node/blob/v24.21.0/src/node_buffer.cc#L595). Main `out/qaplet-m3/09-fill-node-model/` retains extracted JS and a 448-row exploratory result matrix from that executable. This exploratory script is not a public acceptance fixture. It compares zero/three-byte receivers, 14 value kinds and 16 overload/range/encoding branches, including primitive/wrapped/object BigInt, numeric objects, ordinary numbers/null/Symbol, string/empty/invalid hex, Buffer/empty Buffer/Uint16Array/DataView.

| Node branch | Public behavior retained by the repair |
| --- | --- |
| String value with undefined or string offset | Reinterpret offset as encoding and reset both bounds; supplied end/fourth encoding are ignored. |
| String value with string end | Reinterpret end as encoding and use full receiver end. |
| String encoding | Normalize before bounds checks; null/undefined/empty are UTF-8; unknown string is ERR_UNKNOWN_ENCODING, unrecognized non-string is ERR_INVALID_ARG_TYPE. Object label length is tested without numeric coercion, and matching lengths can invoke string conversion. |
| Non-string value | Encoding is ignored and string bounds remain invalid bounds. |
| Undefined offset for non-string value | Set both bounds to the receiver range, ignoring supplied end; even a zero-length receiver reaches numeric conversion. Primitive/wrapped/custom BigInt and Symbol throw ordinary TypeError without code. |
| Explicit offset | Validate number/integer/nonnegative/MAX_SAFE_INTEGER and explicit end within receiver length. An empty/reversed valid range returns the receiver before value conversion or pattern validation. |
| Nonempty fill | Non-view/non-string values convert once with number hint before fill writes; arbitrary ArrayBufferViews supply their raw byte span; invalid empty decoded/view patterns throw ERR_INVALID_ARG_VALUE. |
| Empty Buffer.alloc | Skip fill conversion as before. |

Initial frozen product **e53d3adf41d7f51209cfb5fb091470c4e01da6f1** implements that flow in the selected fill method and refreshes its generated embed. Final frozen product **9e7cb304b3d19b77394fa8f15757e19b1fa16399** corrects only the new ownership fixture's baseline expectation; runtime source is identical to e53. Managed backing, stable-prefix doubling/memmove, captured immutable intrinsics and actual storage-owner retirement remain intact. The selected change adds no native/resource/engine/POD/input-lock changes or allocation bypass.

Three assertion-only public fixtures (`fill-defaults`, `fill-overloads`, `fill-side-effects`) first passed unchanged on pinned Node and failed on the prior da31 APE; exact pre-fix fixture bytes and raw regular-file output are retained in `out/qaplet-m3/09-fill-red/`. The exact 981-byte reviewer default original is freshly reproduced in `09-fill-red-default/` (Node exit0, prior APE exit1), alongside its unchanged original review records. The earlier original 317-byte BigInt tracer remains preserved under `09-bigint-red/`. Public tests distinguish writes performed by user coercion from fill's own writes, assert single conversion and original thrown-value preservation, check errors by class/code only, and exercise intrinsic tampering and raw/overlapping typed-view patterns.

The sealed package-only public C consumer source remains unchanged. Its new backing fixture observes temporary user-created backing while conversion runs, checks capacity only after actual unwind/last-owner release, then reuses the quota. An explicit empty offset proves the allocating coercion is skipped. A view pattern fills at the full public quota without extra backing. No private fields, allocation counts, fail-at-N controls, reset counters or early frees are introduced.

## Frozen supply and validation

All product and fixture files were committed before each ordinary Ubuntu supply. The first main `out/qaplet-m3/09-fill-sdk-e53d3ad/` supplied a passing 19-case CLI corpus, eight original replays and frozen consistency checks on both hosts, but its sealed C report `09-fill-buffer-c/report.json` is **failed**. The proven main `scripts/dev.py --repo main --source-ref FULL_SHA --temp-root /tmp` route is repeated with final frozen source9e7 and a new `09-fill-sdk-9e7cb30/` output. Each frozen inner supplier uses explicit main physical caches. Only the new worktree's verified Git pointer was made relative for cross-host access; backlink/config/global state and cached QuickJS source remain unchanged. An initial PowerShell quoting attempt for that pointer helper did not execute; the verified helper then changed only the own pointer.

The first C failure was an incorrect fixture assumption, not a product retirement failure. A live `Buffer.alloc(0)` owns retained allocator backing. The diagnostic-only public C consumer observed actual16 while the mistaken fixture expected8: live empty receiver plus the user's eight-byte temporary. `out/qaplet-m3/09-fill-diagnostic/proof.json` retains a two-line public snapshot minimization observing the empty receiver's actual8-byte baseline on this host and an unchanged sealed C APE passing the corrected full fixture. This observation is not a portable assertion that every empty Buffer occupies8 bytes. Final backing.mjs reads `retainedEmpty=check()` and asserts that actual copied snapshot baseline plus the temporary during coercion; it checks zero only after the whole wrapper returns and its last owners unwind. No runtime/allocator/accounting/free code changes. The initial failed C evidence, diagnostic source/logs, corrected diagnostic fixture and both supplier identities remain separate; diagnostic instrumentation exists only under the marked `out/.../09-fill-diagnostic` location.

Final `09-fill-final-source-audit.json` proves all279 recipe inputs match own raw bytes, the frozen source commit and the supplier's exact digest; all770 frozen snapshot files are rehashed. Exactly seven recipe files differ from prior da31: node_buffer.js, its generated embed, the fixture runner, backing.mjs and three new public fixtures. Native/resource/engine/input/overlay/public-POD source bytes, capability/type declarations and the sealed C consumer source remain identical. From e53 to9e7, only backing.mjs differs in recipe files. The CLI APE and static archive are byte-identical between those suppliers; the supplied host APE has a new independently recorded identity.

| Final identity | SHA256 |
| --- | --- |
| Recipe,279 files | 8832b30a9b25d30589f777c7f2bcc9621f444c22649a56fcc3ba8613c64662f1 |
| SDK aggregate | 9683f6650ee17651572358e568ee70b351c6216a40d65656bec20a336d370654 |
| CLI APE, both hosts | 1b661bd9c8012a31256445630a76caa4181f84f09367c9ebdea5083e1286c0ff |
| Supplied host APE | 72b1a718489dc9836eeb2398b21df291ed462e6498fb64dc84cbf25d3cb7429f |
| Static archive | 6619e80c4b355f9afe1d934212744033588eb47df815d3381e3f12aefb9c8a36 |
| Sealed SDK ZIP | 47dae85c92862411132945a8efef02f2f5e47ed6f9d34b06f7f46428ef8a3a60 |
| Public header/POD, unchanged | 7c8041a0fc7b94ff9d5fd73e2ade05e542937b6342abd63d3bf929d2f131515d |
| Sealed public C source, unchanged | d2f863129499e5b1bc1e3be8ee169aa048e55e5ef55f632001c06fccf8c7138d |
| Final public C APE, both hosts | 8d37223de2e541328cb9d3d274d3c07d45b00a8d647913d3e8c384d622f718f1 |

| Final main out/qaplet-m3 reports | Ubuntu22.04/WSL x64 | Native Windows x64 |
| --- | --- | --- |
| 09-fill-final-cli-{linux,windows} | 19/19 frozen public Buffer files | 19/19 identical files |
| 09-fill-final-originals-{linux,windows} | 7 byte-exact reviewer originals plus original317-byte tracer | same8/8 |
| 09-fill-final-checks-{linux,windows} | preflight/embed/types/capability consistency and seven capability contract tests | same checks |
| 09-fill-final-buffer-c / 09-fill-final-buffer-windows | unchanged sealed public C consumer, corrected backing fixture, quota recovery/OOM-first-cause/stop/metadata/physical retirement | same C APE and fixture |

All executables are built on Ubuntu; Windows uses actual regular-file handles against supplied bytes. Fixed Oracle executables and flags are unchanged, and no npm input is needed. No product/fixture edit occurs after the final9e7 freeze/supply. The final consumer follows the exact prior successful invocation with explicit build-report, supplied host artifact, locked loader-dir, all main physical caches and fresh output paths.

No claims are made for unrun targets, ARM64/64K, durability, formal M3/Cross/Full/release or CI. Older 7a broad combination evidence (`09-review-fix-evidence-index.json`) retains its own source/recipe scope: both hosts'05/06/11 public cases and separately marked ownership negatives, engine45/loop68 with actual1000 cycles each. These are not executions of da31, e53 or9e7. The historical d957 loop failure remains failed and unexplained. This JS-only selected fill repair does not automatically repeat unrelated broad profiles; the native/source byte audit plus complete Buffer/ownership validation establishes its stated scope.

The inherited review-context manifest is preserved but not refreshed by this implementer. Root must generate and verify fresh axis packets after handoff; this aggregate and other `.scratch` aggregate snapshot bodies stay excluded from common references. Each axis receives only its own latest prior report. No packet-readiness or independent-review claim is made here.

The neutral final `out/qaplet-m3/09-fill-evidence-index.json` binds eight passing execution groups,3098 retained raw files,1455 rehashed referenced files,770 final snapshot identities and seven final artifact identities. It also binds the initial e53 supplier's own770 snapshot identities/four artifact identities and its failed C report without promoting them to final-source results. `09-fill-index-verification.json` recursively rehashes all6117 identity records (4931 unique paths), passing against index SHA256 `6755c98857b0f8f1c5b821eb4f86345762f71d3203d332f06d1b2225f3ec80f8`. Relative final source/input paths resolve against the final frozen supplier; prior scopes retain explicit supplier identities. The earlier original317-byte and new981-byte regressions and all pre-fix fixture bytes are mechanically bound by `09-fill-final-source-audit.json`.

Before handoff, merging latest integration `46a1638c2abb2fedb96bdbf24ea9ef7559bbd653` reports already up to date. Later handoff-only issue/aggregate Markdown is outside the frozen product recipe. No acceptance, CI, push, PR, main product mutation, global-state change or cleanup occurs.
