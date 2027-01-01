# PR #22 工作流迁移记录与 Windows 冻结试用

前半部分的作业、耗时和调用关系是迁移样本。日常调度见[现行 CI](ci.md)。手工核验三份冻结文件见 [Windows 试用](#pre-release-windows-verification)。

时间来自 [PR #22](https://github.com/moorefu/qaplet/pull/22) 最后一次 pull_request 事件。表中是原始 Job 执行秒数，同一行按列举顺序排列。它们包含初始化，允许并行，不是计费值或新版预测。旧主工作流墙钟 8,225 秒，所有入口合计 33 个实际执行作业，314.40 Runner 分钟。

|入口与主要 Job|#22 秒|消费者、价值和去向|
|---|---:|---|
|[m0.yml](https://github.com/moorefu/qaplet/actions/runs/50212645205) tier-plan、build、ci-efficiency|9 / 17 / 12|唯一 Push、PR、RC 标签和手动入口。保留 build 名称、完整差异和失败传播。ci_observation.py 只做观测。|
|fast、portable-build、offline-rebuild|未选 / 596 / 162|开发反馈或 Ubuntu 供件。后者提供 check、原件和 SDK，断网复建由 full-core 独立消费。|
|native-startup 五端|272 / 162 / 620 / 393 / 142|依次 Windows x64、Linux x64、macOS x64、macOS ARM64、Linux ARM64。直接消费 Ubuntu 供件，含 SDK、I/O、页面和终端。|
|page-plan、arm64-page-gaps、startup-matrix、full-core|9 / 1837 / 29 / 47|实测页大小决定 Guest。startup.py 与 sdk_guest.py 校验实际字节。Core 读取现有分发归档。|
|m3-acceptance.yml 的 m3-plan、oracle-inputs、supply|13 / 21 / 443|同一次调用或手动。m3_ci.py 签收供件身份，保留独立 Oracle。|
|native 五端|1327 / 1104 / 3296 / 2168 / 1088|顺序同上。与 startup 使用不同供件和功能合同，不能串行拼接或以短测代替。Integration 只跑定向供件。|
|pr-replay、m3-gate|4403 / 8|ci_m3_replay.py 和 evidence_m3_native_provider.py 核对原件。新 early-guest 与平台并行，汇总仍须核验。手动 extended-endurance 在此样本未选。|
|[foundation.yml](https://github.com/moorefu/qaplet/actions/runs/50212644849) x64、ARM64|211 / 247|改为调用或手动。make check 负责一次全套合同，ARM64 保留实机与本机编译相关测试。|
|[workflow-tools.yml](https://github.com/moorefu/qaplet/actions/runs/50212644789) workflow|28|删除。预检并入 tier-plan，test_workflow 系列由 make check 发现。|
|[svc-job.yml](https://github.com/moorefu/qaplet/actions/runs/50212644760) build、windows-job|34 / 21|Job Object 和进程回收。按计划调用或手动，svc_job.py 校验生产与消费分离。|
|[svc-scm.yml](https://github.com/moorefu/qaplet/actions/runs/50212644862) build、windows-scm|38 / 22|SCM ABI、真实注册及清理。按计划调用或手动，svc_scm.py 核对传输和清理。|
|[portable-preview.yml](https://github.com/moorefu/qaplet/actions/runs/50212644755) supply、offline|79 / 6|移除 PR 供件重建和分支特判。发行候选手动消费冻结原件，见下文。|
|acquire-nightly.yml download|未触发|仅手动留存上游包和收据。不得代替锁定获取。|

## 配方复核

删除预留规则改变了统一锁 recipes 中的 scripts/evidence.py，实际 6,628 字节，SHA-256 为 `6e009d8b986ae2223056421f5f085d72b4da0a015746af6cab73d0cd3722543e`。隔离 selected_pending_validation 候选先运行 input_lock.py audit --purpose probe 和 build_ape.py build --controlled-probe，Ubuntu x64 两份 Fat APE 构建审计与 17 个启动和引擎用例通过。仅更新该脚本配方的长度与摘要。旧发行的锁和原件需要使用各自受验提交读取。未改工具链、引擎、补丁、组件或来源选择。

## 调用关系

- 旧版 Push 启动五个工作流，面向 main 的普通 PR 额外启动一次预览工作流。Foundation、工具、SCM、Job 各自在 Runner 上重算。预留任务全部跳过，未占 Runner。
- 现在 Push 或 PR 只启动 Qaplet CI。tier-plan → 选中的产品供件与消费者、工程合同、Windows 专项 → build → 观测。非相关的常规 CLI 或文档改动不分配专项 Runner。工具链、共享构建输入和不明风险保守处理。
- 删除 ci-scope 复合动作及四个重复的分流入口。删除 m0-build-distribute、m0-native-pages、m0-qemu-page-gaps、svc-scm、svc-job 五个占位，真实职责对应 portable-build、native-startup、arm64-page-gaps 及两个活动专项。evidence.py 仅检查实际 bootstrap 入口。
- 文件名、原有制品名和历史读取器继续服务同提交回读、原始发行证据和本地复验。工作流直接维护，无需生成器。旧工作流显示名在 release_alpha.py 中仅供已有 SDK 证据辨认。变更前后的产品验证边界见 [CI 指南](ci.md)。
- 回退历史清理时同时还原调度、合同及 evidence.py 的配方记录，不单独回退动作或锁条目。

# Pre-release Windows verification

1. Use a reviewed Ubuntu packaging run in `moorefu/qaplet` at the candidate commit. Upload the actual single-file CLI (`qaplet.com`), Commander bundle (`commander.qjb`) and compiled APE (`my-app.com`) together via `actions/upload-artifact`. Select only these three files in one directory so each appears once at the artifact ZIP root. Retain their SHA-256 hashes and byte counts from the producer. No tag or publication is required.
2. From the upload record, select the artifact ID and ZIP digest. Check `gh api repos/moorefu/qaplet/actions/artifacts/ID` against the trusted run. Confirm `workflow_run.id`, `workflow_run.head_sha`, repository IDs, expiry, `digest` and `size_in_bytes`. Freeze the **Actions ZIP** identity and independent producer file identities in `docs/releases/v<VERSION>/trial.json`. Replace all sample IDs, lengths and placeholders with real values. Use lowercase hex without a digest prefix.

```json
{
  "version": "<VERSION>",
  "source_commit": "<40-hex candidate commit>",
  "run_id": 123,
  "artifact_id": 456,
  "archive": {"sha256": "<ZIP>", "size_bytes": 1},
  "files": {
    "qaplet.com": {"sha256": "<CLI>", "size_bytes": 1},
    "commander.qjb": {"sha256": "<QJB>", "size_bytes": 1},
    "my-app.com": {"sha256": "<APE>", "size_bytes": 1}
  }
}
```

3. Review and merge the manifest into `main`. Before expiry, choose **Actions → Release Verification → Run workflow → main**. Enter the manifest version (without `v` or build metadata) and full source commit. Only the dispatch SHA supplies workflow code and expectations. A replacement artifact requires a newly reviewed manifest.

The job checks the origin, ZIP and all three files before execution. Hosted Windows blocks external traffic per image, checks CLI version and ABI 1, recompiles the QJB for byte comparison and exercises both Commander launch paths. Retain the run URL and dispatch SHA. This trial grants no qualification or publication approval.

Offline tests use mocked API responses and synthetic ZIPs. Run `python -B -m unittest discover -s tests/contracts -p test_release_trial.py` from the repository root.
