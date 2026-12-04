# 08 独立审查与修复记录

2026-11-18：完整候选 `04438ce2cdbad47f6ff1746447c9bf4bd1889ec8`，固定基线 `2f3aa6dcb85437e51e3ef543d0053d1022b14214`；实际测试产品 `e91626e2d75b0843e3ab57f6d544d2552425178a`。Standards／Spec 主 packet 分别生成并验证后才派发；Spec 工作流补充 packet 仅含同一固定头的四份规范性开发文档，也在交付前生成并验证。3dec 文档提交的未封存准备材料在最终044交接前已标为 superseded，未派发。

以下两份独立报告均返回后才汇总。08 仍 `in_progress`、未合入／验收，父 M3 与未实跑平台仍未完成。报告和原件位于 `out/qaplet-m3/reviews/08-path-url-e91626e-04438ce/`；source／recipe／SDK 身份保留原范围，不重签旧结果。

## Standards

# Standards review

Reviewed fixed range `2f3aa6dcb85437e51e3ef543d0053d1022b14214...04438ce2cdbad47f6ff1746447c9bf4bd1889ec8` using only the verified Standards packet and fixed-head product sources.

Documented-standard violations: **0 findings**.

Heuristic findings: **1**.

- **[P3] Duplicated Code — judgement heuristic:** `scripts/node_url_bundle.py:8` and `src/node_url_intrinsics.js:120` independently enumerate the same private global set: `GLOBALS=['Object','Array','String',…,'parseInt','isNaN']` versus `for(const name of ['Object','Array','String',…,'parseInt','isNaN'])globals[name]=snapshot(globalThis[name]);`. The generator uses its list to emit every factory's destructured bindings, while the prelude uses its own list to populate those bindings. Adding a private intrinsic therefore requires synchronized edits in two languages; omitting one can give the derived core an undefined binding. Emit the snapshot loop from the generator's existing `GLOBALS` list so the two operations share one source. This is a maintainability judgement, not a demonstrated current behavioral defect or a hard repository-rule violation.

All twelve requested Fowler heuristics were considered. No additional actionable smell was established. Preserved upstream algorithms, generated artifacts, compatibility branding/coercion wrappers, private parser graph access, and self-contained public fixtures were treated according to the repository's documented boundaries rather than flagged for their intentional structure.

This was a static review; no build or execution result is claimed. Native ownership assertions were checked against their respective CLOSED and quiescence barriers, without treating them as physical executor-join evidence.

## Spec

Spec review: 1 finding (P2).

Fixed comparison: `2f3aa6dcb85437e51e3ef543d0053d1022b14214...04438ce2cdbad47f6ff1746447c9bf4bd1889ec8`. Reviewed the verified Spec packet, verified workflow supplement, fixed-head sources, and retained execution records; no other-axis report was read.

- **[P2] Restore the existing Unicode CLI regression inputs.** At fixed head, `scripts/sdk.py:370` replaces `参数 空格` with `鍙傛暟 绌烘牸`, while `tests/fixtures/modules/cli-runtime.mjs:2` still requires the original exact argument. Therefore the supplied CLI catalog now expects exit 0 from a case that deterministically exits 1. The nearby `scripts/sdk.py:356` also replaces the original supplementary-plane `😀` input and expected output with BMP mojibake, silently removing that character-boundary coverage. These legacy-catalog edits are unrelated scope expansion for ticket08 and break preservation of existing validation. Relevant spec clauses: B01, “旧 M1/M2 创建行为…及既有文件 ESM/重复求值合同保留”; GX-12, “必要 QuickJS 补丁/recipe 显式版本化，不静默升级/删回归.” Restore both original Unicode literals and rerun the affected supplied public CLI cases.

  Verified with the unchanged fixed-head fixture and the exact supplied `e91626e` APE (`f7f52542…38c0`), using actual Windows regular-file stdin/stdout/stderr in the normal-user context. Original argument: exit 0. Candidate catalog argument extracted directly from fixed-head Python AST: exit 1, `qaplet: code=7 application argv differs`. Both executions completed and were reaped. Commands, byte identities, and raw logs are retained in sibling `spec-probes/confirmed.json` and its stream files.

No additional confirmed missing/partial ticket08 requirement or Path/URL behavioral defect was found. The controlled held-helper negative case retains operation/data/helper ownership through CLOSED, rejects destruction before actual exit, and releases after quiescence. Unrun formal platforms remain unrun. Additional fixed-Oracle/public product edge assertions passed; earlier restricted-context APE timeouts remain preserved and are not semantic failures or cleanup proofs.

## 后续处理

由 fresh 修复实施者在独立工作树中处理两项：恢复固定基线中两处原始 Unicode 输入／预期并实跑受影响旧 CLI 用例；让私有 global snapshot 与工厂 binding 的名字来自同一既有事实源，避免更改已选全局集合或公共语义。保留原版反例、旧失败、受限路由 timeout 与全部原始身份；新 source／recipe 显式冻结、供给并作适用定向验证，之后生成并验证各轴新材料，分别提供本轴先前报告。原版 Node 的 exhausted iterator 追加后恢复行为已由独立调查确认，不作为产品缺陷修改。

Standards：0 硬性违规、1 项 P3 判断性发现。Spec：1 项 P2 发现。两轴保持各自结论，不跨轴重排。

## 完整修复复审

2026-11-18：fresh 修复候选 `866c6e196c4a4519bcdaf59722e68871a81b1e60`；实际冻结源 `95aca890ecea71c9477e86ca624a0cc311e494f4`，Ubuntu 供给配方 `bcc7be4a26a26cb023cc8615cd95e0446cd231de9bd4d00c92689be3ba731c27`。新完整两轴 packet 在 `out/qaplet-m3/reviews/08-path-url-95aca89-866c6e1/` 分别生成并验证后才派发；每轴只携带本轴先前报告，规范性开发工作流文档共同提供，不包含聚合／另一轴正文。下文在两份有效新报告均返回后追加。

修复包括恢复原始 Unicode 两行、从既有 GLOBALS 发出 snapshot 和 binding、修正新增 URL 动态 recipe 的跨平台路径排序；457 项 path/hash/size 的严格有序比较未放宽。新供给上的两端 CLI2 和严格配方／329 分发项／300 SDK 成员通过。CLI、公开头、两架构库和 C 夹具字节与 e916 对应原件一致；派生元数据／manifest 和包含 __FILE__ 诊断路径的聚合 Host 保持新身份，旧 Host 执行不重签。开发专用 Linux Acorn 重生成拒绝原 Windows pin 的失败保留，不改变 pin；Ubuntu SDK 的离线验证／构建与该尝试各有范围。

中立索引 `out/qaplet-m3/08-review-fix/evidence-index.json` SHA256 `c01cccbf073280abbca50b3f154d612217f2fcff4810ff750a64f6d1fd92a192` 保留 19 份新报告与 27 份此前范围。根独立核验 `08-root-index-verification-review-fix.json` 重核 13,332 次引用、9,366 个唯一文件、109 个 canonical 引擎文件，以及 5 份原 e916 SDK 输入每份 300 成员；没有未解析项。根源码审计 457 配方／966 快照精确匹配。合入前仍需 fresh merger 验证实际主线字节和预检。

### Standards

# Standards review

Reviewed fixed range `2f3aa6dcb85437e51e3ef543d0053d1022b14214...866c6e196c4a4519bcdaf59722e68871a81b1e60` using the independently verified Standards packet, its normative snapshots and fixed-head product sources. Opposite-axis and aggregate conclusions were excluded.

Documented-standard violations: **0 findings**.

Actionable heuristic findings: **0 findings**. All twelve requested Fowler heuristics were considered, with repository boundaries overriding heuristics and tooling-enforced checks excluded.

The prior **[P3] Duplicated Code** finding is closed. `scripts/node_url_bundle.py:8,45–54` now uses the same `GLOBALS` constant for runtime snapshots and every factory's bindings; `src/node_url_intrinsics.js` no longer independently enumerates that set. An independent fixed-head probe confirmed the emitted capture prefix and all 17 factory bindings, regenerated the URL header bytes exactly, and checked adapter hashes. URL bundle/header and Path header remain byte-identical to `e91626e`. The SDK recipe now orders repository-relative path components consistently across hosts.

The full Path/URL addition and dependent private codec changes were reviewed, including explicit option getter semantics, capability/type declarations, preserved upstream inputs, private graph ownership, finite-budget boundaries and separated controlled probes. Independent fixed-head input checks verified 57 archive/SRI, metadata, retained upstream, provenance and notice identities.

Lifetime assertions retain their actual barriers: CLOSED establishes engine-graph release; the new C consumer queries native zero counts after quiescence. Existing held-worker negative coverage continues to require running=1, operations=1 and data_bytes=2, repeated timeout and BUSY destroy; owner handoff, executor join and native quiescence remain distinct.

This is a static Standards review with bounded byte-identity probes, not a product execution or build result. Probe receipts are in the sibling `standards-probes/` directory.

### Spec

Spec review: 0 findings.

Fixed comparison: `2f3aa6dcb85437e51e3ef543d0053d1022b14214...866c6e196c4a4519bcdaf59722e68871a81b1e60`. Reviewed only the verified Spec packet, its filtered diff, fixed-head product sources and retained execution inputs/receipts. No other-axis or aggregate report was read.

No confirmed missing/partial ticket08 requirement, unauthorized scope expansion, or incorrect implementation was found across Path methods/styles, current-instance views, WHATWG constructors/accessors/query iteration, file helpers, identities/types, UTF-8/error boundaries, finite quotas, graph collection and applicable ownership/retirement. The shared codec changes preserve the explicit-options contract, including volatile decoder getters, while protecting private/default state.

The previous P2 is resolved: fixed-head AST literals exactly restore `参数 空格` and supplementary-plane `😀`; retained fresh final CLI executions on both Windows and Linux pass both affected catalog cases, with regular-file streams, no timeout and completed reaping. An independent read-only comparison found all 457 producer recipe rows byte-identical to fixed-head Git blobs. The case-sensitive relative `path.parts` ordering preserves Linux order, passes the complete ordered-array guard on both hosts, and leaves the product's exact recipe comparison intact. Complete SDK/package checks pass on both hosts.

The byte bridge establishes identical CLI, public header and both architecture libraries to e916. Earlier runtime/consumer executions retain their actual e916 source and recipe; the changed aggregate Host is not relabelled. The retained `11-package-c` executions on both hosts exercise the sealed held-executor negative: CLOSED releases engine state, zero-wait quiesce remains nonquiescent and destroy remains BUSY until release; subsequent actual quiescence permits destruction. These barriers remain distinct.

Controlled intrinsic/GC/heap evidence remains separate from ordinary public CLI, sealed C and real OS evidence. The preserved Linux developer-generator pin refusal is not promoted to success. Unrun formal platforms and later-ticket functionality remain outside this component conclusion.

Standards：0 硬性违规、0 可行动启发式发现，原 P3 关闭。Spec：0 发现，原 P2 关闭。08 进入合入核验，尚未由此标记 completed；父 M3、未实跑平台／实际 64K／耐久及旧 M2／发布欠项继续独立保留。
