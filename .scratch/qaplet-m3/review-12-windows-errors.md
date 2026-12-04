# 12 Windows错误与SDK登记修复后的完整复审

2026-11-19：两轴正式报告均已返回后聚合。base `cdba1bf335f79a0d27cbc68800bb4f8161326b24`，head `94ab619945e805228ebe86c5095f0817f022ecf0`，产品 `1b9d1dfdc3782585981750d4db18f6abe96db676`。覆盖原12全票、所有修复及已接收26组合的29提交／169完整非journal变更文件，包括83处08说明压缩；本轮不是最后修复delta。

根与独立材料审计先完成两套packet并分别verify，再检查公共正文与分类后派发fresh两轴。根检查129种JSON自由叙述及公共Markdown／原生事实正文；独立检查308份新JSON并隔离带先前审查解释的routing-static说明，完整固定Git源码仍供两轴判断。whole issue Comments、根聚合和另一轴结论排除；Spec独有12份固定base/head相同要求前缀，Standards无票据前缀。各轴只收到自身第三轮报告及适用探针。故意损坏JSON／0xff源码fixture保留原字节。

目录 `out/qaplet-m3/reviews/12-format-url-1b9d1df-94ab619/`。Standards packet SHA `b9113420a0145d3fa9b0e61a6ced8199a3c27d9f9af8d5b1f138dc5122469ee4`，Spec SHA `5dbf32ae88fabfc2e6f9a56e55be92c97963d02b0406dedfe6c8ba8644219cde`；两审查者再次验证各自材料。Standards启动时读取的review指南已逐字证明与packet相同，无其他轴／聚合泄漏。原报告、旧发现、7b失败和更早执行身份均保持。本聚合在两轴之外。

## Standards

# Standards

Reviewed the full fixed `cdba1bf335f79a0d27cbc68800bb4f8161326b24...94ab619945e805228ebe86c5095f0817f022ecf0` packet: 29 commits and 169 complete changed non-journal paths, including original ticket 12, all repairs and accepted ticket 26 integration. Independent packet verification passed for 16,881 context snapshots, payload hashes, membership and audience boundaries. Packet SHA-256: `b9113420a0145d3fa9b0e61a6ced8199a3c27d9f9af8d5b1f138dc5122469ee4`.

**Findings: 0 documented-standard breaches; 0 remaining actionable baseline smells.** All twelve Fowler heuristics were considered as judgments, subject to repository overrides; tooling-enforced style is excluded.

The prior P3 Repeated Switches finding is closed. `scripts/sdk.py` now supplies parser choices, specialized module selection, fixture arguments, output policy and dispatch from `CONSUMERS`. The table retains the general/example/fault routes and each existing consumer's fixture signature.

The full compiler/store changes preserve the documented boundaries in ADR 0005–0012 and `docs/development/node-module-formats.md`: exact FunctionBody compilation, typed syntax/resource classification, captured private URL services, distinct configuration/resolver/job owners and Node-only policy. Engine-owned rejection candidates are charged before publication and retired without user jobs. Initialization/shutdown remain paired with synchronous files.

Source reservations precede opens; only actual successful opens increment handle metrics. Failed closes retain uncertain ownership and the first cleanup diagnostic. Windows source-open status is captured before accounting/cleanup, translated through shared Node identity, and kept separate from native errno history. Bounded realpath storage performs recoverable quota admission and owner GC retry; allocator NULL remains fatal, while OS ENOMEM follows the specific module-format contract as an ordinary file error.

Under `docs/agents/review.md` and `docs/development/sdk.md`, managed CLOSED, owner handoff, physical completion/join and native quiescence remain separate. The held-executor negative case retains operation/data capacity and BUSY destroy through CLOSED; uncertain-close cases likewise refuse retirement. No zero-count assertion substitutes for those barriers.

Capability/type additions and the 83 path/URL prose edits preserve declared provenance, limits and platform qualifications. Historical failures retain their original source/recipe identity. This is static review plus packet-integrity verification: no new builds, product probes, execution grades or platform acceptance are claimed; supplied byte audits are not semantic proof.

## Spec

Spec review: no findings. Independently reverified the Spec packet for `cdba1bf335f79a0d27cbc68800bb4f8161326b24...94ab619945e805228ebe86c5095f0817f022ecf0`: 29 commits and all 169 changed nonjournal Git files, including original ticket 12, every repair, and accepted ticket 26 integration. Reviewed the supplied byte-preserving diff, including its intentional invalid-UTF-8 fixtures, against the fixed requirements, parent specification, design, coverage, ADRs and public contracts.

No missing/partial requirement, unasked behavior, or incorrectly implemented requirement was identified within this ticket's declared scope. Review covered B08/B09/B20/B22 and relevant B07/B21: request-kind and main format selection, leading-dot filenames, exact canonical targets and complete query/fragment identities; five real FunctionBody bindings, exact body boundary, typed compiler provenance, unregistered ESM syntax candidates and no execution retry; layered configuration/load/link/evaluation caching; BOM handling and raw-source quotas; rejection candidate roots, GC ownership and legacy isolation.

The previous Windows permission finding is repaired. Source-open Win32 provenance is captured before bookkeeping/cleanup, normalized Node identity is separate from retained native errno, and actual ACL/sharing evidence is distinct from controlled Win32 5/32/8 probes. Explicit tracked realpath storage preserves recoverable quota/OS ENOMEM errors and fatal actual allocation refusal. Owner GC runs outside the mutex and preserves live CJS/Buffer ownership.

Also checked shared reserved-versus-actual handle admission and peaks; paired module/FS initialization and shutdown; uncertain close retention; stop, CLOSED, owner handoff, physical executor join and native quiescence as separate barriers, including a held-executor negative case. SDK consumer dispatch/catalog and capability/type union remain intact. All 83 Path/URL prose compressions preserve their prior meaning. Controlled URL/getter differences were assessed individually.

Inspected supplied current `1b9d1df` evidence: both CLI catalogs, public C consumers, actual OS cases, configuration/job mutation Oracle runs, and full SDK catalogs (Linux 235 pass; Windows 234 pass plus one optional symlink privilege block). These executions were not independently rerun. Intermediate `7b5150d` regressions, transport failures, historical input regressions, unrun formal platforms and endurance gates retain their original identities and limits; this review does not promote them or declare parent M3 complete.

## 分轴结论与后续

Standards：0 documented-standard breaches、0 actionable Fowler smells；原SDK消费者登记P3关闭。Spec：0 findings；原真实Windows读取拒绝P2关闭。报告SHA256分别为 `3d32d9224006c16b497bb49fd6f95389680c43c92c4157d24bbecc8c6744dd98`、`5fc639a50e8683c43d657ef423fc84d727f3ca248c495209920da41255e0b983`。

本轮核对原生错误捕获与JS归一化分离、显式realpath Native缓冲、可恢复OS ENOMEM／已知额度与真实allocator NULL的区别、owner GC回收重检、精确UTF8 literal恢复和消费者描述表。两轴静态审查不冒称新执行；现有1b公开／包外C／完整目录执行保持自己的生产者。7b回收与literal错误失败继续封存，native probe与旧引擎回归范围分别保留。

交fresh merger进行根合入／字节／状态／适用入口核对后接收12。本聚合本身不把Execution改为completed；父M3、正式平台／64K／耐久／严格证据未完成。13／14／15／16／19待12真正接收后按原DAG领取。
