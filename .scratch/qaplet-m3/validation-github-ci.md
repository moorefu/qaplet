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

## 首轮原生执行

2026-11-30，经用户确认，将 `c14a46e92de10f2e9b138cf235b7bedef0b04793` 推送到 `codex/m3-acceptance`。Ubuntu 的同提交 SDK 供应和五个平台的 Node v24.21.0 发布档案验签均通过。五个原生目标各通过 17 项启动探针与旧 SDK 目录，Windows 目录记录 229 项，其中 228 项为必需项。两种 macOS 架构通过实际继承写入者的进程组清退检查。[Actions 作业](https://github.com/moorefu/qaplet/actions/runs/46330139422) · [作业原件](../../out/m3-ci-remote/c14a46e/jobs-20261130-005643-073470.json)

| 原生目标 | 1,000 次生命周期 | 100 次混合资源 | GitHub 原件 ID |
| --- | --- | --- | --- |
| Linux x64 | 通过 | 通过 | `15338300034` |
| Linux ARM64 | 通过 | 通过 | `15338066275` |
| Windows x64 | 第 122 次销毁后超过资源基线 | 通过 | `15337762965` |
| macOS Intel | 完成 1,000 次，外层计时复核失败 | 完成 100 次，外层计时复核失败 | `15338072779` |
| macOS ARM64 | Host 启动返回 127 | Host 启动返回 127 | `15337178956` |

Windows 首轮 121 次销毁后均记录 149 个句柄和 7 个线程，第 122 次的失败原件保留。本机 Windows 消费同一 GitHub Host 和 fixture，通过 1,000 次及同一严格读取器。macOS Intel 的两次 Host 时间跨度分别为 217.573 和 22.728 秒，独立外层观测分别为 204.570 和 21.454 秒。macOS ARM64 的原始 loader 日志提示 Host 缺执行权限。[本地 Windows 严格复核](../../out/m3-ci-remote/c14a46e/local-windows-lifecycle-verified.json) · [七份 ZIP 的 SHA-256 保存收据](../../out/m3-ci-remote/c14a46e/artifacts-retained-20261130-005643-653668.json)

五个平台均收集并重读了 19 套固定 Node 差分，原件读取错误为零。全平台仍有旧 process identity、CJS NUL 和 Promise constructor 差异。两种 macOS 架构还有 `07-cwd-os-limit` 的原版 Node 字段断言失败，Windows 有 `31-console-pipe-pressure` 的原版 Node 回调顺序断言失败。每个平台仍有 339–348 个必需目录项未由这批差分路线计分。工作流和正式矩阵保留未通过状态。[原始产物与重读收据](../../out/m3-ci-remote/c14a46e/artifacts-retained-20261130-005643-653668.json)

同提交触发的 M0 Fast SDK 目录完成 241 项，其中 240 项通过，普通 Host 的 1,000 次生命周期通过。`qaplet-host.m3-cjs` 在 30 秒外层监控下失败。在 Ubuntu 复跑同一 Host 时，30 秒再次超时，180 秒监控下于 72.243 秒退出成功，符合预期 stdout 且 stderr 为空。原始 Fast ZIP `15338220327` 及两次复跑继续保留。[M0 Actions](https://github.com/moorefu/qaplet/actions/runs/46330139368) · [原件收据](../../out/m3-ci-remote/c14a46e/artifacts-retained-20261130-005947-591852.json)

## 修订后的原生复验

复验提交为 `0fb9b96bd5f8cd2ab2e86525c12636f73a15bbdf`。POSIX 消费端在核对供件字节后恢复缺失的 Host 执行权限，Intel macOS Host 使用 XNU 内核单调时间，Windows 基线失败时额外记录观测值。CJS 的 1,024 次循环使用 180 秒专用外层监控。Ubuntu 固定提交合同测试运行 593 项，342 项通过，251 项跳过，零失败。已推送到同一验收分支。[M3 复验作业](https://github.com/moorefu/qaplet/actions/runs/46334806936) · [旧 SDK 复验作业](https://github.com/moorefu/qaplet/actions/runs/46334807021) · [Ubuntu 测试日志](../../out/m3-ci-local/contracts-0fb9b96.log) · [主要两轴材料](../../out/m3-ci-remote/a3f7e89/review/) · [最终定向复审](../../out/m3-ci-remote/0fb9b96/review/)

第二轮 Ubuntu SDK 供件 `15339981107`、Node 验签原件 `15339741549` 和五个 native 作业的 ZIP 已按 GitHub SHA-256 原样保存。五个平台各通过 17 项启动与独立旧 SDK 目录。两种 macOS 均通过实际私有进程组清退。Windows 的 100 次混合资源通过。四个目标通过 1,000 次生命周期。[最终原始作业状态](../../out/m3-ci-remote/0fb9b96/jobs-20261130-014424-713406.json) · [七份 ZIP 的 SHA-256 保存收据](../../out/m3-ci-remote/0fb9b96/artifacts-retained-20261130-014425-613492.json)

| 原生目标 | 生命周期严格判定 | 混合资源严格判定 | GitHub 原件 ID |
| --- | --- | --- | --- |
| Linux x64 | 1,000 次通过 | 100 次通过 | `15339419322` |
| Linux ARM64 | 1,000 次通过 | 100 次通过 | `15339947141` |
| Windows x64 | 第 122 次销毁后 150 个句柄，基线 149 | 100 次通过 | `15339133767` |
| macOS Intel | 1,000 次通过，Host 记录 233.736 秒 | 100 次通过，Host 记录 25.586 秒 | `15340092268` |
| macOS ARM64 | 1,000 次通过，Host 记录 139.683 秒 | 100 次通过，Host 记录 15.877 秒 | `15340011469` |

Windows 第二轮仍在第 122 次失败，线程数为 7，额外句柄的来源未定位。用第二轮同字节 Host 本机复跑通过 1,000 次和严格复核。五平台的固定 Node 19 套均已重新收集及重读，读取错误为零，首轮列出的差异再次出现。两种 macOS 的实际原生资源基线为 5 个描述符、1 个线程。CI 作业保留 Oracle 和 Windows 生命周期的失败判定。[本机 Windows 严格复核](../../out/m3-ci-remote/0fb9b96/local-windows-lifecycle-verified.json) · [原始产物与重读收据](../../out/m3-ci-remote/0fb9b96/artifacts-retained-20261130-014425-613492.json)

第二轮 M0 Fast 的 `qaplet-host.m3-cjs` 在 116.909 秒通过。完整目录仍为 240/241，唯一失败转为 `qaplet-host.m3-runtime` 在 50 毫秒预算下的入口断言。普通 Host 的 1,000 次生命周期通过。同字节的 Runtime 用例在 Ubuntu 本机连续 8 次按预期退出，保留 GitHub 原始失败。[旧 SDK 作业](https://github.com/moorefu/qaplet/actions/runs/46334807021) · [原件收据](../../out/m3-ci-remote/0fb9b96/artifacts-retained-20261130-013453-233069.json) · [Ubuntu 本地复跑](../../out/m3-ci-remote/0fb9b96/local-ubuntu-runtime-replay.json)

第 43、44 票继续跟踪新输入的原生、终端、子进程、原版应用和历史专项。第 47、48 票等待上游必需证据。额外 10,000 次及一小时路线在这两轮中未触发，其已保存的本地结果保留原供件身份。
