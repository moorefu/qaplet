# 13 完整候选独立两轴审查

Classification: aggregate。两轴报告均已返回后聚合；本记录不进入任一轴common材料。

固定base `d0894724caf0a3be14c4358f6aff297fb2866005`，完整head `d01326a8cea01aeb8e975c64dd65972a959390df`，产品 `2b983749233ff3f93ed5128bfc898da3d6a0b1de`。范围为17条commit与221份完整非journal变更，不是末次修复delta。两包均先由准备者与root独立verify PASS，再交fresh上下文；packet目录为 `out/qaplet-m3/reviews/13-package-d089-d013/{standards,spec}`。

Standards packet SHA `db2ad2aa893d178723dc3c3ea7a1d653e9afd89739622d738820f1c6bc7c1331`；Spec packet SHA `63124b569dc99c8c506e56e061fe5292b8307398e3070ada03be7c0dce7deab2`。报告原件SHA分别为 `19f6ea35e8b020478807b54dbf1d6b19b57a4c550aaa1a44a743615223ec1f04` 与 `afc14a2e9f110a801ba96c2910538f86217446e715974db17988b3a1a1dce044`。root在派发前实际读所选自然文本与完整变更MD，逐字核对14份未变规范MD和14份需求prefix，已记录独立隔离收据。

## Standards

# Standards review — ticket 13

Fixed range: `d0894724caf0a3be14c4358f6aff297fb2866005...d01326a8cea01aeb8e975c64dd65972a959390df`.

Packet verification passed; `packet.json` SHA-256: `db2ad2aa893d178723dc3c3ea7a1d653e9afd89739622d738820f1c6bc7c1331`. Review used only this Standards packet. No additional CONTRIBUTING/CODING_STANDARDS source was present in its mappings.

Documented-standard breaches: **0**. Checked captured AGENTS/domain rules, ADR 0005–0012, development/SDK/Oracle/input-lock guidance and changed module-format documentation. No tooling-enforced style findings.

Fowler judgement findings: **3**, all nonblocking P3 maintenance recommendations:

1. **Primitive Obsession** — `src/node_package_resolver.c:168–231,275–292`. Target traversal returns domain states as integers; the hunk branches on `result==0||result==4||result==-2`, while callers separately interpret `result==3`. Null, unmatched, invalid target, redirect and fatal failure have materially different fallback behavior. Introduce a private named result enum and use it consistently across `target`, `mapping` and `resolve_once`; this makes those distinctions reviewable without decoding numeric conventions.

2. **Duplicated Code** — `src/node_package_resolver.c:142` and `src/node_module_store.c:164`. Both newly added hunks normalize Windows backslashes and rewrite a drive prefix using the same shape: `if(out[1]==':'){char drive=out[0];out[0]='/';out[1]=toupper(...)}`. Put this private native-path conversion in their shared module-store owner, so host-spelling changes cannot drift between package targets and createRequire bases.

3. **Speculative Generality** — `src/node_package_resolver.c:168–169,212,262–292`. `target(...,unsigned depth,...)` immediately discards `(void)depth`, but `mapping` threads it through and `resolve_once` manufactures `depth+1`. Remove the unused parameter/local and associated plumbing; the implemented traversal is iterative and has no depth policy.

Static/execution scope: static ownership and admission review found no blocker. `tests/native/sdk_node_package.c:95–96` preserves charged work and WAIT_TIMEOUT/BUSY while the executor is held; its finish helper requires quiescence before destroy. Captured Linux/Windows package C reports record 16 passing cases each, including held/stop/fault; CLI reports record 10 each. These are inspected supplied results, not fresh executions. Windows file-symlink coverage remains explicitly not run for missing privilege. No builds, reruns or code changes were performed.

## Spec

Spec: 2 findings.

- **[P1] Preserve successful ESM package selections.** Spec B09 (`contexts/.scratch/qaplet-m3/spec.md:297`) requires “不改变已选模块身份或固定元数据”. In `contexts/src/modules.c:325–349`, every bare request runs package selection before consulting aliases, which are keyed by the selected URL rather than caller/specifier. With a module package whose `main` is `a`, import first selects `a.js`; creating an extensionless `a` and importing the same package again selects/evaluates a different module. The already published ESM namespace therefore changes without an ESM reset. Retain the successful caller/specifier resolution separately from the canonical job registry. Independent Windows probe `spec-probes/esm-positive-product-user/raw.stderr` reports “ESM selected identity changed”; fixed Node retains the original namespace and exits 0 (its expected DEP0151 warning remains recorded).

- **[P2] Normalize CJS lookup paths before filesystem search.** Spec B08 (`contexts/.scratch/qaplet-m3/spec.md:287`) requires “require 提供 Node 文件/扩展/目录搜索”. `contexts/src/node_package_resolver.c:268–271` joins the caller directory and relative request, then `file()` (`:81–89`) stats that unnormalized spelling. `require('./missing/../value.cjs')` consequently fails when `missing` does not exist, although `value.cjs` exists: Node lexically resolves the dot segments and loads it. Normalize the lookup path before file/extension/directory probing. Independent Windows probe `spec-probes/relative-dot-product-user/raw.stderr` records MODULE_RESOLVE/exit 1; the identical fixed-Node driver exits 0.

Scope: verified Spec packet for d0894724…d01326a8; findings follow frozen source and requirements. Execution independently confirms these two cases only, using the hash-checked supplied 2b98374 CLI and original Windows Node 24.21.0, three fixed flags, four cleared Node environment variables, regular-file stdio and bounded/reaped processes. Commands, identities and raw logs are in `spec-probes/report-user.json`. The initial sandbox APE attempt timed out and was reaped; it is not a behavior result. No broad build or platform gate was rerun. No additional scope-creep finding established.

## 处置

Standards：0 documented breaches，3项非阻断P3 judgement calls；Spec：2项，轴内最高P1。两轴不合并排名。交fresh修整上下文分别处理两个语义反例及三项维护建议；修整后重新固定完整base/head、生成并verify独立两包，再做fresh完整两轴复审。当前13不合入、不接收，Execution保持in_progress，Status及原DAG不变。

Spec自行实际复现仅Windows两个case；相同供应CLI SHA、原版Node24.21.0、三flags、四环境清理、三路常规文件与bounded实际reap均记录。`spec-probes/report-user.json` SHA `0dc91494183e200099476ebd1d9ac2cb95e4e8637745853af5ca756b3f24670d`；`execution-scope.json` SHA `439a4a3d0e6e77d7eec048bc3b3cbd361503f324bca7f0fe63e796a9581b82db`。初sandbox timeout原件保留且不作为行为成绩。Standards仅静态审查／原执行证据查阅；未新增平台／native quiescence／正式门禁声明。
