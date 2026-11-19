# 19 完整候选独立两轴审查

Classification: aggregate。仅在fresh两轴报告均返回后聚合，全文不进入任一轴common材料。

固定base／merge-base `c1030f3861253de1c1e509ec2ec46c8bc2e32652`，完整head `a4ed4be8510159cd26616fcef3bfc9075d2fc33c`，普通产品 `5da9ce3e14384cfb288400edf20ccfcaa36e2eaa`。审查覆盖15条commit及74份完整非journal变更，八补丁与实际完整quickjs.c/h均随包提供，而非末次delta或mutable cache。

packet位于 `out/qaplet-m3/reviews/19-exit-c103-a4ed/{standards,spec}`；准备者和root均分别verify PASS，正文／audience确认后才build和dispatch。Standards packet SHA `2e5f829aa474f477cdbc80a77f1efa34e60457208dc3faecf993696ccebd87f6`，Spec `6d66d2fc3fb19880b16e0a63b59fd5d4d920211a00e31899609623671aa5c0d3`，完整diff两者相同 `0649dcf129d6383ba45251902c4d5cc44b203a332221cbd01302e7811fce01ca`。

报告SHA依次为 `d64ce713bbe71a1f8bff04ad8bec04244c9cca234be4658f63d1274e04ff5277`、`9cd163c0c9ed2745dd6e536569fe52ab2e96f0cb77deda8c4a490956b8b75bc3`。21份固定norm均base=head；Spec只读Comments-free原始19需求prefix。原始状态／weak红／cleanup=false及缺失reaped元数据的真实边界保留，不以模板字段补成功。

## Standards

Standards review: c1030f3861253de1c1e509ec2ec46c8bc2e32652...a4ed4be8510159cd26616fcef3bfc9075d2fc33c

Documented-standard breaches: none found.

[P3] Duplicated Code - heuristic judgment, not a documented-rule violation. `src/js_async.c:41`, `src/js_io.c:44`, `src/node_checkpoints.c:95`, and `src/work.c:512-514` repeat the same exception-admission/capture/classification policy. The changed hunk in js_async reads `if(!qaplet_execution_check(r) && !r->node_exit_requested && !r->execution_code){qaplet_capture_exception(r,exception);r->execution_code=qaplet_module_exception_code(r,exception);}`; the other paths repeat it with only variable spelling changed. Adding the exit condition at every adapter makes future changes to this shared policy require coordinated edits across unrelated resource modules. Extract an owner-side execution helper that checks the core/application/previous-error conditions and captures/classifies an already-obtained exception; keep each adapter's value ownership and delivery bookkeeping local. This is a maintenance recommendation, not evidence that current termination is incorrect.

Scope: fresh Standards-only static review of the complete 15-commit, 74-file nonjournal diff, applicable frozen repository rules, full surrounding runtime/test contexts, and the actual compiled QuickJS input snapshots, including overlays 0006-0008. No opposite-axis conclusions or prior ticket-19 reports were read. ADR 0005/0007/0008/0010/0011/0012 and review.md's distinct completion/ownership barriers were checked; the held-executor consumer retains charged work and BUSY destroy until release and quiescence.

Verification: packet verification passed. An independent read-only identity probe passed all eight patch hashes, the ordered manifest identity, and actual compiled quickjs.c/h against the source lock. No additional product execution, compilation, or broad validation was performed; these static findings confer no new SDK, platform, timing, or cleanup execution grade.

## Spec

SPEC review: 0 findings.

Reviewed the verified SPEC packet for the full c1030f3861253de1c1e509ec2ec46c8bc2e32652...a4ed4be8510159cd26616fcef3bfc9075d2fc33c range (15 commits, 74 changed nonjournal files), against the unchanged ticket 19 requirement prefix, parent specification/design/coverage, and applicable lifecycle and error contracts.

- Missing or partial requirements: no actionable ticket 19 omission identified. Dedicated irreversible propagation covers synchronous, nested, async/Promise, callback and job boundaries; application exit, core cause, root settlement and native retirement remain distinct. The public C held-executor assertions retain capacity and BUSY before actual release and require quiescence before destruction.
- Unasked behavior or scope creep: none identified. Necessary engine patches, input/recipe locks, CLI result mapping, capability/type additions and focused consumers support this increment. Natural completion, exception-event recovery, Node timer completion, precise active accounting and formal platform gates retain their separate responsibilities.
- Implemented-looking but incorrect requirements: none identified in the inspected source, actual compiled quickjs.c/h inputs, and supplied input-bound CLI/Oracle and sealed public C records. Pure-JS backing observations and separately identified weakening probes substantiate propagation sensitivity; actual allocator NULL remains separate from quota refusal. Cleanup claims were checked against consumer barriers rather than inferred from process exit.

Additional execution: two fresh public CLI fixtures compared the exact supplied Qaplet bytes with fixed original Windows Node v24.21.0 after a caught throwing exit listener, followed by an unrelated uncaught error. Both returned 43; explicitly resetting exitCode to 0 made both return 0. All four bounded executions used regular-file stdio, cleared the four Node environment variables, and were actually waited/reaped without timeout. Evidence: spec-probes/report.json. This was no rebuild, timing validation, broad regression rerun or formal M3/platform certification.

## 处置

Standards：0 documented breaches，1项非阻断P3 Duplicated Code heuristic；Spec：0 findings。各轴独立，未合并排名。交fresh修整上下文收拢owner-side callback exception admission/capture/classification，适配器继续拥有其JSValue和交付资源；完成后以新的完整base/head生成／verify独立两包，再fresh完整两轴复审。当前19不合入、不接收，Execution保持in_progress，Status及原DAG不变。

Spec新增实际执行仅四次Windows公开CLI／固定Node对照（caught exit-listener throw后其他uncaught error，及显式reset exitCode），不是新SDK、计时、广回归或正式平台认证。Standards仅静态及只读输入身份校验；原SDK／weak probe／M0定向成绩仍保留各自source／recipe／平台身份。父M3、43–48正式门禁与其他票未由此完成。
