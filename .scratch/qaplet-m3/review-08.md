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
