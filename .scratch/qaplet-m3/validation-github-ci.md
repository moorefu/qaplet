# M3 GitHub Actions 验收接入

2026-11-30，本地候选 `a8afd6a9a49b37b3f7716973c700daa8f0348c80` 以 `5a8d3df` 合入本地 M3 集成分支，接入独立的 GitHub Actions 验收工作流。Ubuntu 供应同一提交的 SDK ZIP、公开 APE、M0 探针、锁定的原生加载器和包外 Node 耐久 Host。五个 runner 以供应作业输出的 artifact ID 取回字节。各路线分别保留提交、recipe、SDK、实际平台、加载器、原始输出与判定。[工作流](../../.github/workflows/m3-acceptance.yml) · [运行范围](../../docs/development/ci.md#m3-分支验收)

固定 Node 的全部现有差分套件继续运行。作业用 Ubuntu 验签的原始档案，在目标上核对实际的 Node 和公开 CLI。原始文件、实际可执行文件和部分矩阵复核收据可按 artifact 重取。CJS NUL、Promise、旧 process 和慢管道 Console 等差异保留其实际状态。Linux／Windows 额外 10,000 次混合和一小时 OPEN 可通过手动输入选择，常规验收运行覆盖各平台的 1,000／100 门槛。

验收分支推送使用原生矩阵入口。手动长测入口需工作流进入默认分支后才可在 GitHub 触发。[GitHub 手动运行条件](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)

## 已取得的本地证据

- Ubuntu 验证了原版 Node v24.21.0 的发布签名和五份固定平台档案。[签名和原件摘要](../../out/m3-ci-local/frozen-workflow-20261130/oracle-acquire/acquisition.json)
- 本地组合使用 `48b9423` 封存 SDK 和历史身份的独立 M0 供件，验证原生加载器锚定和新 CI 启动入口。Ubuntu 启动、ESM 和 jobs 探针实际通过 17 项。新差分采集器实跑 19 套固定 Node 用例，16 套通过，另外三套保留旧 process、CJS NUL 和 Promise constructor 的差异。严格重读核对到采集器已改变并拒绝将旧 `48b9423` 的 recipe 写成新验收。[启动](../../out/m3-ci-local/frozen-workflow-20261130/ubuntu-startup/startup.json) · [差分索引](../../out/m3-ci-local/frozen-workflow-20261130/ubuntu-oracle/oracle/index.json) · [严格重读](../../out/m3-ci-local/frozen-workflow-20261130/ubuntu-oracle-strict-recheck/matrix.json)
- 旧模式 SDK 独立入口实跑 `48b9423`。Ubuntu 通过 229 项。Windows 原 C 盘运行通过 227 项，模块身份随后用已核对的 151 项 D 盘 ZIP 成员补验通过。可选符号链接用例保留权限阻断记录。[Ubuntu](../../out/qaplet-m3/44-ci-legacy-5753a61/ubuntu-frozen-retained.json) · [Windows 原始](../../out/qaplet-m3/44-ci-legacy-5753a61/windows-frozen-retained.json) · [Windows 模块重放](../../out/qaplet-m3/44-ci-legacy-5753a61/windows-frozen-module-relocation/report.json)
- 修复 stock Host 错误转发 `--m3-execfile-*` 的问题。只重编译定向宿主，使用供件的冻结归档和已核对的公开源。相同 Ubuntu 构建宿主通过三项 Ubuntu 和两项 Windows 实跑，Windows 消费原封装 PE 子程序。[Ubuntu](../../out/qaplet-m3/44-ci-legacy-5753a61/linux-stock-dispatch/report.json) · [Windows](../../out/qaplet-m3/44-ci-legacy-5753a61/windows-stock-dispatch/report.json)
- 为 Darwin 新增原生 CPU／Rosetta、Mach-O 加载器、私有进程组清退和 XNU 描述符／线程观察。两架构的包外 Host 在 Ubuntu 可编译。既有 `48b9423` 和 `e559ef4` Linux／Windows Full 原件均通过当前读取器复核。真实 Darwin 与 Linux ARM64 运行仍待 GitHub 执行。
- Ubuntu 固定候选合同套件执行 591 项，340 项通过、251 项跳过、零失败。[测试原件](../../out/m3-ci-local/contracts-a8afd6a.log) · [主要两轴材料](../../out/m3-ci-local/review-9f88f32/) · [定向复审](../../out/m3-ci-local/review-a8afd6a/)

## 尚待执行

正式证据需来自同一新提交。候选修改了 SDK 相关 recipe 输入，新的 GitHub 供应需要实际构建。旧封存 SDK 的本地结果保留原提交。独立公开分支的推送等待确认，尚未取得 hosted run。第 43、44 票继续跟踪三个原生目标的实跑，以及终端、子进程、原版应用和历史专项的剩余合同。第 47、48 票继续等待上游证据。
