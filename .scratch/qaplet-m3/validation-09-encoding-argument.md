# 09 fill encoding argument repair

Execution state: implemented_pending_review. Status remains ready-for-agent. Independent root re-review and acceptance are pending. This is aggregate implementation/evidence material, excluded from both review axes.

The fresh `codex/qaplet-m3-09-encoding-argument` worktree starts at integration `da3d1fcfc2f36d42a74a7098dd33115f2f161de5` and merges unaccepted candidate `12fa42bc745b701266a88341f4a6240f02632d4d`. Mechanical pre-fix union base is `8891de43d1ed06d73d1e4be8ac8ae0a75e8c2c59`. Accepted05/06/11, latest root aggregate and the inherited review-context union remain intact. The previous worktree remains read-only; main product files are untouched.

## Pinned model and public regression

The implementer read actual pinned v24.21.0 `_fill` and `normalizeEncoding` JavaScript, [native Fill](https://github.com/nodejs/node/blob/v24.21.0/src/node_buffer.cc#L595) and [ParseEncoding](https://github.com/nodejs/node/blob/v24.21.0/src/api/encoding.cc). Main `out/qaplet-m3/09-encoding-node-model/` retains the two native files and copies of the prior executable-extracted JavaScript model. The prior448-row exploratory matrix remains prior exploratory evidence; it did not distinguish native encoding parsing.

JavaScript normalization validates encoding before bounds and selects the single-character numeric shortcuts. Native string-pattern fill receives the original encoding argument; `ParseEncoding` accepts primitive strings and returns its UTF-8 default for non-strings without another conversion. Accordingly a boxed/custom/function encoding normalized as hex fills `ab` using UTF-8. A single character normalized as latin1 still takes the JavaScript byte shortcut. ASCII/UTF-8 shortcuts apply only to ASCII code units; non-ASCII strings reach native pattern encoding.

Frozen product `037c22c11e97a54a1ee4ca93e2b87ce0ced7ead5` preserves these separate roles in the existing fill method and refreshes its generated embed. The overload/bounds/coercion flow, raw ArrayBufferView patterns and stable-prefix/memmove expansion remain intact. The exact production change is JavaScript plus its embed; no native/resource/engine/input/POD or ownership/admission/OOM-first-cause changes occur.

New assertion-only `fill-encoding-argument.mjs` crosses primitive/boxed/custom/function encodings for UTF-8, hex, latin1, UTF-16LE, base64 and ASCII; single non-ASCII and multiple-character strings; latin1/binary and ASCII shortcuts; default/string overload/explicit offsets/empty ranges; class/code errors, original thrown values, conversion order and no second conversion. Its literals distinguish native fallback from JS shortcut bytes. The fixture first passes pinned Node and fails the previous9e7 supplied APE. Exact fixture bytes, executable/Oracle identities and regular-file logs remain under `out/qaplet-m3/09-encoding-red/`. The unchanged434-byte reviewer encoding original is included among nine exact originals in final both-host replay. No console, private fields, allocation counts, fail-at-N or complete error messages are required.

## Frozen ordinary supply and validation

All product/fixture changes are committed before the new ordinary Ubuntu supply `out/qaplet-m3/09-encoding-sdk-037c22c/`. The supplier uses main `scripts/dev.py --repo main --source-ref FULL_SHA --temp-root /tmp` and explicit main physical caches. It does not change cached QuickJS source, compiler/cache layout, global settings or Git backlinks. Windows consumes the same supplied bytes through the normal-user regular-file route. There are no product/fixture edits after supply.

`09-encoding-source-audit.json` verifies all280 recipe files against own raw bytes, Git and frozen source, and all772 snapshot files. Relative to the previous279-input9e7 recipe, exactly four files change: node_buffer.js, its generated embed, the ordinary fixture runner and the new fixture. Native/resource/engine/input/public-POD bytes, existing backing fixture, capability/types and sealed C source remain identical. Root independently records the same280/772 byte audit in `09-encoding-root-byte-audit.json`; this is neutral byte evidence, not review or acceptance.

| Identity | SHA256 |
| --- | --- |
| Recipe,280 files | f0434c96b278d3ba10100ef97df29f38211b1c12b8f0c499d4b0b09d38b83f84 |
| SDK aggregate | 5c7f9a1f693781f77cc6a56ea13b40b0a39b141168a5567c21ba227742e04f18 |
| CLI APE, both hosts | 17f14aa4dbb7eedab940a56dc61be7b724b6a3036e54f4f9395addc920605969 |
| Supplied host APE | 21280a2c56b65f8990347be8deb81499f0ffdfaf915a7d2375e8e2f6a538976b |
| Static archive | 72905efa71e03340895c5f9b43d68c6cf4ae569d6ea8c1f78f0acf1746290ed2 |
| Sealed SDK ZIP | 83e0d3afe21e624fd16f9a2c2014dd8b8d31e7b1b62e2c1416f29c7989bed01c |
| Public header/POD, unchanged | 7c8041a0fc7b94ff9d5fd73e2ade05e542937b6342abd63d3bf929d2f131515d |
| Sealed public C source, unchanged | d2f863129499e5b1bc1e3be8ee169aa048e55e5ef55f632001c06fccf8c7138d |
| Public C APE, both hosts | dd216b54bff9f9e7090922bb8ec2c9abbb746445d9de023cf760b3829b2d53b7 |

| Final main out/qaplet-m3 reports | Ubuntu22.04/WSL x64 | Native Windows x64 |
| --- | --- | --- |
| 09-encoding-cli-{linux,windows} | 20/20 frozen public Buffer files | same20/20 |
| 09-encoding-originals-{linux,windows} | nine exact reviewer/tracer originals | same9/9 |
| 09-encoding-frozen-checks-{linux,windows} | preflight/embed/types/capabilities and seven capability contract tests | same checks |
| 09-encoding-buffer-c / 09-encoding-buffer-windows | sealed package-only public C consumer and unchanged backing fixture | same C APE/fixture |

The sealed consumer repeats the proven full invocation with explicit build-report, supplied host artifact, locked loader-dir, main physical caches and fresh output/report. It observes actual live empty-owner baseline/temporary backing, zero only after wrapper unwind, quota recovery, view filling at full quota, OOM first cause and physical retirement. Its source uses public C and copied resource snapshots; no counters are reset or owners released early.

The initial `09-encoding-checks-{linux,windows}` groups ran six capability tests in main checkout because the inherited out-only helper uses caller cwd for unittest. Those runs remain main-scope checks, not the final candidate contract suite. The same immutable helper is rerun with frozen supplier source as Windows workdir / WSL `--cd`; final groups run all seven candidate tests. `09-encoding-invocation-receipts.json` binds actual context/report/helper bytes. This out-only invocation correction does not require product re-supply.

The first out-only index producer fails before writing an index because it resolves a recipe_delta.before relative path against the new supplier. Its immutable helper and separate error/correction receipt remain retained. Separate v2/v3 producers index explicit current identities and resolve deleted temporary producer paths against retained package-only inputs and locked toolchain bytes, checking each hash. No executable, source, fixture or execution result is rewritten. Final `09-encoding-evidence-index.json` binds eight final execution groups,1595 retained raw files,1501 referenced files,772 snapshot identities and seven artifact identities. `09-encoding-index-verification.json` rehashes all5913 identity records (2674 unique paths), with zero unresolved report paths, against index SHA256 `2b6c9069d845e71c8eb79670cdc021d636783325934c00b841aba6ccc2e29ad4`.

The prior `09-fill-evidence-index.json` and its verification receipt remain bound under their original9e7 scope, preserving e53's failed fixture expectation and diagnostic proof. Older7a05/06/11/engine45/loop68 results are not new executions; the unexplained failed d957 loop remains failed. This pure-JS repair repeats complete Buffer/ownership validation without automatically repeating unrelated broad profiles. No unrun target, ARM64/64K, durability, formal M3/Cross/Full/release or CI claim is made.

Latest integration da3d1fc is merged before handoff (already up to date). Handoff-only Markdown is outside the product recipe. Root must generate and verify fresh per-axis packets: inherited review-context preparation is stale, this aggregate and other scratch narrative bodies stay excluded from common, and each axis receives only its latest valid report. There is no packet-readiness, independent-review, acceptance, push, PR or cleanup claim.
