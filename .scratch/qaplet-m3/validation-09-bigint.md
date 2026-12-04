# 09 BigInt fill repair and narrow ordinary validation

Execution state: implemented_pending_review. Status remains ready-for-agent. This aggregate records implementation and evidence scope; independent review and root acceptance remain pending.

The fresh `codex/qaplet-m3-09-bigint-fix` worktree starts at integration e798844f2d6593c85d3c1591ce60d29507c6ef67 and merges prior unaccepted repaired candidate 7c4edeb39fb46dd15bcab85fa86a83c1d3f7bbe4. It preserves accepted05/06/11, the latest root review aggregate and review-context union. The earlier implementation worktree is read-only throughout this repair. Full ticket07 process implementation remains absent.

## Behavior and public tests

The remaining Spec P2 is explicit `Number(value)` accepting primitive BigInt, wrapped BigInt and objects returning BigInt in Buffer.fill, inherited by Buffer.alloc's fill. Product **da31d6adf3c242117cdb3b7e4f08d810b36adc61** replaces that conversion with unary `+value`, invoking ECMAScript ToNumber semantics, and removes the unused Number capture. No other runtime behavior is changed. The generated embedded source is refreshed.

Public CLI tests assert ordinary TypeError with undefined code for primitive/wrapped/custom BigInt, one numeric-hint conversion, unchanged destination bytes, single numeric-object conversion, valid numeric values, and recovery. The existing sealed package-only public C consumer source is unchanged. Its backing fixture now observes eight bytes owned during a custom failing fill conversion, checks zero after the throwing wrapper's actual function-unwind boundary, and reuses the same low public quota after each primitive/wrapped/custom rejection. It uses existing public snapshots, with no private fields, fake resets, allocation counts, fail-at-N checks, cap changes or full-message assertions.

The first primitive tracer fixture was executed before the implementation edit: `out/qaplet-m3/09-bigint-red/report.json` records old 7a APE exit1 and fixed Node exit0. Its exact original 317 bytes are retained as `fill-bigint-original.mjs`, SHA256 e42c7be8733a7f3b96711ee2e3e6fc2dcc70e077908d43eb4c8ff39e52af8513; the report's original live fixture path subsequently received the expanded regression. The earlier reviewer `spec-probes/fill-bigint*` originals remain unchanged.

## Frozen supplier and byte audit

All product and fixture edits were committed before supply. Main `out/qaplet-m3/09-bigint-sdk-da31d6a/` contains the successful ordinary Ubuntu producer, frozen inner source, source inventories and supplied artifacts. The successful route is main/scripts/dev.py with --repo main, the full frozen source-ref, a fresh output directory and --temp-root /tmp. Its inner frozen scripts/sdk.py uses explicit main physical caches. The outer preflight retains its own main scope; exact frozen-source checks verify the combined implementation.

| Identity | SHA256 |
| --- | --- |
| Ordinary recipe, 276 inputs | 925a681c6e861008975144e673ba0775a7fe84c82a6cee1492d3efc648f6291c |
| SDK aggregate, 199 components | 866940c204a54ab99a17aef748d4540dd00c78668fa300c89c732912473d2d5c |
| Sealed SDK ZIP | c6f8e2093296e3a73775c43b21617d47968b50932362e7752a5a357ce2e109f6 |
| Static public archive | 966106241e2fd76469f80bd0ca2274374ae4b6865c178bf98a2f74e0d068a874 |
| Same-byte CLI on both hosts | 5c0ce5c223c1fc442e0b9731e60b3d8aad9f3587ac8e499571ca507f75e13091 |
| Supplied host | 98ba80b3d0e9f127b3cd1ac3bec250e61b0d2dd155bfac93ad2a9daa34ab6db8 |
| Unchanged public header/POD | 7c8041a0fc7b94ff9d5fd73e2ade05e542937b6342abd63d3bf929d2f131515d |
| Unchanged sealed Buffer C source | d2f863129499e5b1bc1e3be8ee169aa048e55e5ef55f632001c06fccf8c7138d |
| New same-byte Buffer C APE | 4eb4a42bb984d6e244afc2f08be7f2cdea5f41b542a1c4216827fcb830a0d719 |

`out/qaplet-m3/09-bigint-source-audit.json` proves all 276 worktree raw/Git/frozen recipe files match and rehashes all 766 frozen snapshot files. The exact five recipe deltas from 7a are node_buffer.js, its generated header, node_buffer_acceptance.py, backing.mjs and new fill-bigint.mjs. Every native/resource/engine source, input lock, overlay and public header is byte-identical. Parent spec/design Git bytes are unchanged; this Windows worktree's raw Markdown copies retain their recorded CRLF-only differences. No cached engine source, build guard or global configuration is edited.

## Actual executions and retained scope

All paths are under main out/qaplet-m3. Ubuntu builds every binary; native Windows consumes the identical supplied bytes with actual regular-file handles. Both fixed Oracle executables and --require-module --no-addons --unhandled-rejections=throw flags are unchanged from the preceding supply. No npm input is needed.

| Reports | Ubuntu | Native Windows |
| --- | --- | --- |
| 09-bigint-cli-{linux,windows} | 16/16 frozen public Buffer fixtures | 16/16 identical fixture bytes |
| 09-bigint-originals-{linux,windows}-2 | 5 byte-exact prior reviewer originals plus original BigInt regression | same 6/6 |
| 09-bigint-checks-{linux,windows}-2 | frozen preflight/embed/types/capability checks; seven capability contract tests | same checks and seven tests |
| 09-bigint-buffer-c-3 / 09-bigint-buffer-windows | 1/1 unchanged sealed public C source linked to new SDK, new backing fixture | 1/1 identical C APE and fixture |

The neutral `out/qaplet-m3/09-bigint-evidence-index.json` binds eight passing execution groups, 2118 retained raw files, 1379 rehashed reference files and seven artifact identities. It preserves earlier helper executions and failed argument-route snapshots. The new source audit covers 276 recipe bytes and 766 frozen snapshot files; `before` recipe deltas retain their old 7a scope, rather than being resolved as new-source references. The successful sealed C route is exactly captured by `09-bigint-buffer-c-3/report.json` consumer_identity.invocation: frozen sdk.py node-buffer-consume with --build-report for the new supplier, --artifact pointing to its qaplet-host.com, explicit main physical source/toolchain/helper/build caches, the locked loader-dir, and fresh -3 output/report paths. Windows executes its produced C APE and copied fixture without compiling.

Older 7a combination results retain their exact source/recipe scope in validation-09-review-fix.md and out/qaplet-m3/09-review-fix-evidence-index.json: both hosts'05/06/11 public cases and separately marked ownership negatives, engine45/loop68 with actual1000 cycles, 18 groups/1801 raw/529 references/14 artifacts. They are not executions of da31d6a. This pure JS fill coercion change leaves the audited native/resource/engine inputs unchanged, so these unrelated profiles are not automatically repeated. The former d957 loop67 failure remains failed and unexplained. No older failure is erased or promoted by this repair.

Windows denied writes to the own worktree .git pointer, including the normal-user route; a verified WSL-only change makes its gitdir relative to this registered worktree. Backlinks, config and global Git settings remain untouched. An accidental duplicate supplier invocation refused the already-used output before compilation; the original producer completed successfully. Two C-consumer argument attempts stopped before compilation (missing build-report, then missing artifact); their evidence snapshots remain in 09-bigint-buffer-c and -2. The final -3 invocation uses the prior proven consumer arguments. Early validation helper identities were superseded by final-helper -2 reports, while their first execution outputs remain retained. These are routing records, not product failures.

Other hosts/CPUs, ARM64 64K, durability and formal M3/Cross/Full/release remain unrun or separate. No CI, push, PR, acceptance, main product mutation or worktree cleanup occurs. This aggregate and the prior aggregate narratives are excluded from axis review contexts; root prepares fresh independent packets and assigns each axis only its own prior reports.

Before handoff, `git merge --no-edit codex/qaplet-m3` reports already up to date at e798844f2d6593c85d3c1591ce60d29507c6ef67. Later handoff-only Markdown edits do not enter the frozen recipe or supplier.
