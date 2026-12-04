# 26 修复版完整独立复审

2026-11-19：两轴报告均收齐、摘要核对后聚合。本轮是完整feature diff复审，每轴仅附自己的前次报告；候选尚未接收，26继续in_progress。

- Base：`f4a39ed928b88e687559571203814c5b71870ffc`；head：`f592b0fcc7706015be8d9ac969aa81152b8437a3`。
- 测试产品：`fb0b6c41920be12a277c4b0fd0ab99b4d9ca7b26`；供应 `out/qaplet-m3/26-review-fix-sdk-01`；recipe `f7b5aac5fe35db1253cd18ba8bd5aab757d7af9ceb0b9ff9ece6779163a849d1`。
- 两份材料分别生成、验证后派给fresh上下文；`out/qaplet-m3/reviews/26-sync-files-fb0b6c4-f592b0f/dispatch.json`记录派发。原报告/probe、36903文件索引、31519旧原件及各自执行范围保留。
- Standards报告SHA256：`007179452d714c6dc242a73593a0c7a7db11dab37fd649ccea963c7fa6332b5f`。
- Spec报告SHA256：`1772c31d97844b09498a222e4689ef7f183f0f5fb21c6228682d82b450686288`。

## Standards

# Standards review

Fixed base: `f4a39ed928b88e687559571203814c5b71870ffc`.
Fixed head: `f592b0fcc7706015be8d9ac969aa81152b8437a3`.
Scope: whole feature diff, using only the Standards packet and permitted fixed-Git implementation context.

- **[P2] Clear the complete documented Oracle environment.** `scripts/node_files_acceptance.py:12` removes only `NODE_OPTIONS` and `NODE_PATH`. The rule in `docs/development/node-oracle.md:53–54` removes and records all four variables, also including `NODE_EXTRA_CA_CERTS` and `NODE_ICU_DATA`. Both omitted variables reach the original Node child. Consequently this standalone differential entry depends on ambient Node configuration despite declaring the fixed Oracle profile; certificate-loading diagnostics can also violate its empty-stderr assertion independently of product behavior. Remove all four variables and record their names in the receipt. This is a runner defect, not a claim that any retained execution actually had those variables set.

Static evidence: the fixed-head implementation above directly constructs the child environment. Actual controlled evidence: `standards-probes/environment.py` invokes that exact fixed-Git `run` function with a Python child and process-local sentinels. `environment-result.json` records the two expected removals and the two inherited sentinels. This probe executes neither Qaplet nor Node and proves no product compatibility or native cleanup result.

All twelve supplied Fowler heuristics were considered as judgments. No additional sufficiently substantive actionable smell was identified. Uncertain close retains native responsibility and BUSY; CLOSED and application completion are not treated as native quiescence. Capability declarations remain partial/not_run. No product files were changed; no product executions or builds were performed.

## Spec

Reviewed the complete feature diff from `f4a39ed928b88e687559571203814c5b71870ffc` through `f592b0fcc7706015be8d9ac969aa81152b8437a3`, using the verified Spec packet and fixed implementation sources. One wrong-implementation finding; no additional missing-requirement or scope-creep finding.

- **[P2] Translate numeric Windows open flags before native open.** Spec `.scratch/qaplet-m3/spec.md:352` requires “encoding、flag、mode”; `:23` specifies “使用固定原版 Node v24.21.0 对声明合同做同用例差分”. At fixed-head `src/node_files.c:42`, numeric flags are copied unchanged into the Cosmopolitan bitmask used by `open` at `:111`. Windows Node's numeric flag values differ from that POSIX bitmask. Consequently `openSync('numeric-flags.tmp', 0x101, 0o600)`—Windows `O_WRONLY | O_CREAT`—creates a writable file under the fixed Oracle, but the supplied product throws an OS operation error and creates nothing. Applications using valid numeric flags therefore cannot perform the promised file creation. Decode the platform Node flag values into the native flags; the same route also serves whole-file flag options. The identical assertion-only fixture `spec-probes/numeric-flags.mjs` passes Oracle (exit 0, final bytes `ok`) and fails product (exit 1, absent file). Identities, commands, all raw streams and actual reaps are in `spec-probes/report.json` and adjacent files. Execution used SHA-verified supplied fb0b6c4 CLI bytes, archive-verified original Node, all three fixed flags, cleared NODE_OPTIONS/NODE_PATH, regular-file stdin/stdout/stderr, and bounded normal-user native execution. This finding is Windows-specific.

Both prior Spec P2 findings are repaired: BigInt read-extent admission now includes the effective length, and whole-file numeric operands retain the signed-32-bit fd/path distinction. The retained current Linux/Windows public fixtures cover both repairs.

The separate C execution reports bind to the compiled consumers, public header, both supplied archives, producer and loader through `consumer-execution-binding.json`; their original compile-routing report remains blocked. Their uncertain-close case correctly retains cleanup=false, non-QUIESCENT and destroy BUSY through process exit. CLOSED and successful owner handoff were not treated as physical retirement. Earlier-source results and unrun platform/full-matrix gates retain their original scope.

## 后续

Standards：1项，最严重P2（Oracle环境规则）；本结论不声称旧实跑实际设置过遗漏变量。Spec：1项，最严重P2（Windows numeric flags映射）。首轮两项Spec问题本轮确认修复；不跨轴重排。

由另一fresh修复者在自有branch/worktree修复本轮全部发现，保留同原始公开反例及环境控制探针，冻结新输入并验收匹配供应。再生成/验证完整新head的两轴材料，每轴只提供自己的前次报告。此前聚合保持原字节，父M3和正式门禁不因局部成绩关闭。
