# 09 independent review fixes and combined ordinary supply

Execution state: implemented_pending_review. Status remains ready-for-agent. No root acceptance or ticket10 unblock is issued here. The Standards and Spec first-review originals remain separately scoped in `out/qaplet-m3/09-review-handoff-7f1cd9f/`; their root aggregate is [review-09](review-09.md).

## Implementation and integration

The isolated branch `codex/qaplet-m3-09-review-fix` starts from accepted integration e474fc502d2148782ac258558e0d917cf0554b21, merges the unaccepted candidate 7f1cd9f476eea52a6b88d51b8672bf38b69ef19e in mechanical merge 2f3a5bc, and incorporates latest integration 18875d91e67f98ef6c0b18d7a7cf7e9eb86d4cc6. Both abort and buffer runtime initialization, source units, SDK fixtures/types/consumers and matrix declarations are retained; the combined capability header is regenerated. Accepted05/06/11 responsibility and the eager cached EventEmitter constructor/shared soft default remain present. Full ticket07 process implementation is absent.

Fix d7553b3 converts slice/subarray start once, combines a pending UTF16 high surrogate and trailing byte into one final decoding error, returns an empty Buffer before inspecting an empty concat list's supplied length, restores intrinsic typed-source copy bounds, and accepts function-valued decode options. Typed-source behavior follows the actual fixed Node source and executions: nonpositive/non-number own lengths are empty, positive values below its default half-pool use the declared target size with intrinsic TypedArray.set bounds, and large/NaN/Infinity constructor branches use intrinsic typed-source size. Qaplet still uses unpooled cleared storage; a larger target's Node uninitialized tail is not asserted equivalent.

The same commit plus 7a9583c cover codec encode/encodeInto/decode methods, fatal/ignoreBOM/stream options, readonly encoding/fatal/ignoreBOM properties, and both selected label profiles. Delivered methods/options/properties and the label union come from matrix declarations; closed provider checks reject missing or drifting records and verify the actual JS label table. Seven capability contract tests, including mutation cases for all twelve codec records, passed. Runtime JS/embed and types/header generation checks pass. No generic registry, private-field assertion, allocation-count assertion, fail-at-N fixture or full error-message equality was introduced.

The original five red reviewer fixtures and raw logs remain unchanged. Committed copies preserve their bodies with repository LF normalization; the final frozen regression suite adds conversion/error ordering, empty concat ignored argument classes, typed-source small/large/NaN/Infinity/array-like distinctions, UTF16 streaming/fatal reset, function stream getters, and selected label aliases. `09-review-fix-red-frozen/report.json` records six Oracle exits0 and six old frozen d957 SDK exits1. Each final product/Oracle pair uses identical fixture bytes and fixed ordinary flags. Separate `09-review-fix-original-{linux,windows}/` also executes the five byte-exact original CRLF reviewer fixtures successfully on the new SDK and original Node.

## Frozen ordinary supplier

Product source is **7a9583ca657e3d290b9b492ce340e400dff6848e**; every product and fixture edit was committed before supply. Main `out/qaplet-m3/09-review-fix-sdk-7a9583c-2/` contains successful ordinary Ubuntu workflow, clean inner producer, before/after frozen inventory and supplied artifacts. The main and own-worktree dev.py/dev_execution.py entry bytes are identical. The actual successful outer call uses main/scripts/dev.py with --repo main, this full source-ref, a new main output directory, and --temp-root /tmp. The inner frozen source/scripts/sdk.py builds the exact combined source with explicit main physical quickjs/toolchain/helper/build caches.

The first own-entry/--repo-main attempt is retained in `09-review-fix-sdk-7a9583c/workflow.json`: outer imports selected the new validator but preflight selected old main source, so it stopped before compilation for missing main/src/node_buffer.js. It is an entry-context failure, not product failure or a supplier. No build guard was changed. The successful outer preflight validates its own main scope; exact frozen inner sources establish combined product provenance.

| Identity | SHA256 |
| --- | --- |
| Combined ordinary recipe, 275 inputs | 02b759ce73ab09f1ffc584b54a963776132627f0750ed04a76657fdb22b23b71 |
| SDK aggregate, 198 components | a3b9207a0ed81ecbb27232fe3616dc6e1d880df87ead13538f0e3370c22db9ff |
| Sealed SDK ZIP | 64589058e4140f5a90d8ebb12ffe45f2f5e8a6586c255d8aebf1ebe89bd573b3 |
| Static public archive | 8c81b009932284795b21c77010b8f8fedf44eb87383ae37cbbde08d5c5e2aaa9 |
| CLI, same on both hosts | 62bb2cc6790e1a7c3f84ac54dcbb3fb5ccb6c8ca20768d10064c9364690a48ba |
| Host, same on both hosts | b292b541e72ff2a4efe8121bcbeec7448aa66d587a90507a7431b31836ef54f4 |
| Unchanged public header/POD | 7c8041a0fc7b94ff9d5fd73e2ade05e542937b6342abd63d3bf929d2f131515d |
| Package-only Buffer C source | d2f863129499e5b1bc1e3be8ee169aa048e55e5ef55f632001c06fccf8c7138d |
| New package-only Buffer C APE | 18e75693c9f5afdddf116cb2566551fd7a3fa41c2a2414512d432f8a0bf5b789 |

Both the implementer's `09-review-fix-source-inventory.json` and independent root read-only `09-review-fix-root-byte-audit.json` prove all 275 own raw/Git/frozen recipe bytes match. The root audit also rehashes all 764 frozen snapshot files. The source inventory preserves the initial protected-document audit mistake: this Windows worktree checked those docs out with CRLF, while main/Git/frozen use LF. Git/main parent spec and design bytes are unchanged, and the worktree difference is exactly recorded CRLF; no protected file was edited. The distribution records 227 exact delivered members. The accepted pinned c58b87d1 engine input, ordered observer overlay, original old source and physical cache ownership are not modified during this fix.

## Actual matched executions

All paths below are main out/qaplet-m3. Native Windows executions use normal-user regular-file process handles; unsupported sandbox pre-main empty-output route failures from older attempts retain their original scope. Ubuntu supplies every binary; Windows executes identical supplied bytes. No Windows compilation occurs.

| Original report prefix | Ubuntu | Native Windows |
| --- | --- | --- |
| 09-review-fix-{linux,windows}-cli | 15/15 fixed-Node public fixtures | 15/15 same frozen fixtures |
| 09-review-fix-original-{linux,windows} | 5/5 original byte-exact reviewer fixtures | 5/5 same originals |
| 09-review-fix-buffer-{c,windows} | 1/1 sealed package-only public C | 1/1 same C APE/backing fixture |
| 09-review-fix-abort-{c,windows} | 9 ordinary public C + 5 separately labeled controlled GC | same 9+5 |
| 09-review-fix-events-{c,windows} | 28/28 existing cases | 29/29 including Windows native-handle case |
| 09-review-fix-cjs-{c,windows} | 4/4 existing cases | 4/4 same C APEs/fixtures |
| 09-review-fix-extras-{linux,windows} | 2 locked-Node constructor cases + 1 low-quota shared EE/ET CJS-first C + 1 codec static query checking 12 records | same4 |
| 09-review-fix-check-engine-{linux,windows} | 45/45, actual 1,000 lifecycle cycles; public C compile-only pass | 45/45, actual 1,000 cycles; public C compile not applicable |
| 09-review-fix-check-loop-{linux,windows} | 68/68, actual 1,000 lifecycle cycles; public C compile-only pass | 68/68, actual 1,000 cycles; public C compile not applicable |

The accepted-module combinations use existing sealed consumer entrypoints and their public fixtures. The Events held-TLS controlled probe observes CLOSED with owned data/operation/helper capacity still retained, zero-wait timeout and destroy BUSY before real exit/join; only actual quiescence permits destruction. Low-native warning admission and shared EE/ET hard limits remain recoverable operation refusals. CJS uncertain-fclose intentionally has native_cleanup_complete=false and destroy BUSY; its PASS verifies retained ownership, never successful cleanup. Separate controlled allocation/engine-GC records keep their markers and do not become ordinary platform evidence. Root-provided shared-budget fixture bytes are unchanged. No actual 1000-cycle result is synthesized or inferred from compilation.

The final original Oracle executables remain main .cache/node-oracle/v24.21.0/executables/{linux-x64/node,win-x64/node.exe}, SHA256 7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c and ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32. Ordinary flags stay --require-module, --no-addons, --unhandled-rejections=throw. No npm input was required by this subset.

## Retained errors, evidence and limits

`09-review-fix-red/` and intermediate edges-red directories retain fixture-development errors: a historical half-pool assumption, an unsafe-tail zero expectation and a PowerShell stdin encoding mistake. Fixed Node source extraction and actual branch results remain in the own worktree out/09-oracle-explore; corrected final frozen six-case red and new-product green remain separate. The unchanged first-review five-case red originals are not relabeled. Older d957's first loop 67/68 failure, exact-case replay and subsequent 68/68 full attempt remain the older source's records; this fix's fresh two-host 68/68 does not explain or erase its unidentified failed conjunction.

The neutral exact file index `out/qaplet-m3/09-review-fix-evidence-index.json` binds 18 passing execution groups, 1801 raw files, 529 reference files and 14 supplied artifact identities, including failures and separately marked controlled probes. Existing09 validation/input-promotion narratives stay aggregate; this document is aggregate. Prior Standards findings go only to Standards context; prior Spec findings go only to Spec context. The root dispatches fresh packet reviewers after this handoff.

Public POD, parent/design Git/main bytes and previously accepted components retain their contracts. The matrix remains partial/not_run where appropriate; historical supplies retain their original source/recipe scope. New engine/loop reports keep evidence_verified/cross_verified/full_verified/release_ready false. Other OS/CPUs, actual ARM64 64K, durability, formal M3/Cross/Full/release and npm acceptance remain unrun or separate. No CI, push, PR, cached-engine edit, main product mutation, acceptance or worktree cleanup was performed.
