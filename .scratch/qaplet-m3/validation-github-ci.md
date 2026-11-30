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

## 第三轮验收

2026-11-30，集成候选 `619fa225dd0e1f2b4147130b142bccd1092c4792` 已推送到 `codex/m3-acceptance`。Windows 在句柄超出原基线时增加有界的本进程槽位和对象类型诊断。本机用 Ubuntu 编译的对照 Host 通过 150 次生命周期，人为持有 Event 的对照仍在第 101 次失败，诊断报告与对照的实际槽位相同。macOS 的 `process.chdir` 公开 `ENAMETOOLONG` errno 与原版 Node 对齐为 `-63`。更新的同一夹具在固定 Node 和既有 Qaplet 的 Linux／Windows x64 实跑通过。[M3 原生作业](https://github.com/moorefu/qaplet/actions/runs/46357242094) · [实现证据保存收据](../../out/m3-native-relocated-replay/retained-implementation-evidence.json)

Fast SDK 的 Runtime 用例核对 1,000 毫秒实际活跃预算，分别测量超过预算的宿主停留及真实驱动等待。随后用事件恢复同一待完成入口的 JavaScript，核对标记后再测试停止和清理。用原始 Fast 供件包外编译的 Ubuntu Host 连续通过 5 次该用例，同时通过 5 项相邻预算合同。去掉标记的独立对照按预期失败。[Fast SDK 作业](https://github.com/moorefu/qaplet/actions/runs/46357242115)

原生矩阵对封存 `48b9423` 的 Linux 和 Windows x64 分别重读了九条搬迁 CLI／包外 C 原始命令，核对实际环境、不同缺文件路径和真实清理结果。与该供应的原 Oracle 组合后，Linux 86 项、Windows 85 项通过，仍各有两项非通过和 345／347 项待计分。读取器从所选 SDK 配方核对不同版本的 entry fixture。五个独立坏样本均被拒绝。[封存原件组合结果](../../out/m3-native-relocated-replay/oracle-and-relocation-posix-fixed.json)

Ubuntu 在固定 `619fa22` 上执行 596 项合同，345 项通过、251 项跳过、零失败。独立审查发现的原件路径、环境、参数和等待后继续执行约束均已修复并完成定向复审。[全量合同日志](../../out/m3-ci-local/contracts-619fa22.log) · [主审](../../out/m3-native-relocated-replay/review-8f0591e/) · [第一次定向复审](../../out/m3-native-relocated-replay/review-9902ef1/) · [最终定向复审](../../out/m3-native-relocated-replay/review-619fa22/)

第三轮通过五个平台的启动（各 17 项）、独立旧 SDK 及 100 次混合资源。两种 Linux 和两种 macOS 通过 1,000 次生命周期。Windows 第 122 次销毁后报告 150 个句柄、基线 149，线程维持 7，新增槽位 `0x274` 的类型为 `Event`。同供件的 Windows 本机 1,000 次通过严格复核。CI 新增 Event 的创建与归属仍待证。[最终作业原件](../../out/m3-ci-remote/619fa22/jobs-20261130-052349-098195.json) · [七份 ZIP 的 SHA-256 保存收据](../../out/m3-ci-remote/619fa22/artifacts-retained-20261130-052349-497264.json) · [Windows 本机复核](../../out/m3-ci-remote/619fa22/local-windows-lifecycle-verified.json)

两种 macOS 原件均确认 `07-cwd-os-limit` 与固定 Node 一致，两端各退出 0，stdout 和 stderr 为空。五个平台均重新收集 19 套差分，原件读取错误为零。旧 process identity 保留历史反例，当前 process identity 走独立通过用例。CJS NUL、Promise constructor 及 Windows 慢管道 Console 差异仍在。相同 Windows Node 字节与原监督方式在本机三次复现旧断言退出 1，附加追踪的独立复跑三次均得到 `ready`、`return`、`callback`，已写出完整 131,073 字节。GitHub Qaplet 原件则记录 `backpressure`、`return`、`drain`、`callback`。保持差分结论和必需覆盖缺项。[五个平台的原件读回](../../out/m3-ci-remote/619fa22/native-originals-619fa22.json) · [Windows Console 本机对照](../../out/m3-ci-remote/619fa22/console-windows-repro/report.json)

在本机按归档 ZIP 摘要和 `619fa22` 的原供件源码独立重读五行，Oracle 计数与表一致，四平台生命周期和五平台混合资源严格通过，Windows 生命周期保留失败。Windows 默认 Git 文本转换一度把一个无扩展名的 companion 文件改成 CRLF，读取器按原输入摘要拒绝。用与 CI 一致的 LF 源码快照再次重读后恢复所有原计数。[独立归档重读](E:/qaplet-m3-build-work-20261129/archive-replay-46357242094-lf/archive-replay-summary.json)

| 原生目标 | 差分目录通过 | 非通过 | 未运行 | GitHub 原件 ID |
| --- | ---: | ---: | ---: | --- |
| Linux x64 | 85 | 2 | 346 | `15349021959` |
| Linux ARM64 | 85 | 1 | 342 | `15348822272` |
| Windows x64 | 84 | 2 | 348 | `15349116495` |
| macOS Intel | 85 | 1 | 339 | `15349057846` |
| macOS ARM64 | 85 | 1 | 339 | `15349326625` |

第三轮 M0 的 Fast SDK 241/241 通过，包括 CJS、Runtime 及旧 Host 1,000 次生命周期。独立 CLI 消费者随后通过 70/71，`qaplet-cli.final-output-invalid` 退出 1，stderr 为 `qaplet: code=6 UNSUPPORTED`，用例要求 `code=30 IO_ERROR`，因此 M0 总作业失败。旧专项和额外耐久未在本轮完成，保留各自既有证据范围。[M0 作业](https://github.com/moorefu/qaplet/actions/runs/46357242115) · [Fast 和 CLI ZIP 原件收据](../../out/m3-ci-remote/619fa22/artifacts-retained-20261130-051617-175233.json)

## 第四轮验收

2026-11-30，`5fb8cacba47ee68d1279b97fccd84b6641831004` 已推送到 `codex/m3-acceptance`。Ubuntu 用第三轮原 CLI 和正式 loader 复现已关闭的 stdout 被私有信号管道占用。修复将信号管道的两个端点迁到标准描述符范围外，再向信号处理器发布。独立候选 `54bc929` 的重新封装 SDK 通过原样 CLI 目录 71/71，定向重跑另通过 12 个 stdio 和 8 个实际 Linux 信号用例。以 `RLIMIT_NOFILE=4` 制造第二端迁移失败，原始系统调用确认两个端点均已关闭。[原失败系统调用](E:/qaplet-m3-build-work-20261129/m3-44-final-stdout/original-replay/) · [候选 CLI 报告](E:/qaplet-m3-build-work-20261129/m3-44-final-stdout/fresh-cli/consumer.json) · [部分初始化失败](E:/qaplet-m3-build-work-20261129/m3-44-final-stdout/partial-relocation/syscalls.log)

Windows 仅在超过固定句柄基线时检查新增 Event 是否属于当前 owner 线程的 Cosmopolitan 缓存。独立 Ubuntu 构建的 Host 在本机 Windows 完成 1,000 次。正反对照各创建一个 Event，真实资源门禁按 139 个句柄对基线 137 仍判失败，两者分别记录缓存内和缓存外。已保存旧 `619fa22` 的同字节 1,000 次本机原件在新读取器下通过。GitHub 额外 Event 的归属由第四轮观察。[对照与本机原件的保存位置及摘要](E:/qaplet-m3-build-work-20261129/m3-43-event-origin/path-map.json) · [受控失败 stderr](E:/qaplet-m3-build-work-20261129/m3-43-event-origin/failure-control-v3-run/stderr.log)

合入候选的 Ubuntu 合同 596 项，345 项通过、251 项跳过、零失败。独立 Standards／Spec 审查完成，分别保留原件范围与待执行的合入供件复验。[本地合同](../../out/m3-ci-local/contracts-5fb8cac.log) · [两轴审查摘要](../../out/m3-ci-remote/619fa22/review-5fb8cac/summary.md) · [M3 原生作业](https://github.com/moorefu/qaplet/actions/runs/46361095337) · [M0／SDK 作业](https://github.com/moorefu/qaplet/actions/runs/46361095419)

第四轮 Windows 初步原件已按 SHA-256 保存。第 122 次销毁后 150 个句柄对基线 149，线程数为 7。新增槽位 `0x2c4` 在资源门禁失败时属于当前 owner 线程的 Cosmopolitan Event 缓存。该结果给出了观测时的缓存归属，触发首次增长的具体 I/O 仍待证。100 次混合通过。[Windows 原始诊断](../../out/m3-ci-remote/5fb8cac/windows-owner-cache-observation.json) · [原始 Windows ZIP、Ubuntu 供件和签名输入收据](../../out/m3-ci-remote/5fb8cac/artifacts-retained-20261130-054602-275198.json)

第四轮五原生的启动、独立旧目录和混合 100 次全部通过。两种 Linux、两种 macOS 通过 1,000 次，Windows 保留上述失败。五行 Oracle 原件在固定源码上独立重读，目录计数与第三轮一致。两种 macOS 再次通过 `chdir` 差分。普通推送的额外耐久继续为 `skipped`。[最终原始作业](../../out/m3-ci-remote/5fb8cac/jobs-20261130-055812-640154.json) · [七份 ZIP 收据](../../out/m3-ci-remote/5fb8cac/artifacts-retained-20261130-055813-098835.json) · [独立归档重读](E:/qaplet-m3-build-work-20261129/archive-replay-46361095337/archive-replay-summary.json)

M0 第四轮通过 Ubuntu Fast SDK 241/241、完整 CLI 71/71、受控创建回滚和独立唤醒、管道、进程、终端。Linux x64／ARM64 和 macOS Intel／ARM64 旧合同原生作业均通过。Windows 有 240 个通过的 SDK 用例记录，最后配方比较失败。对原始摘要逐项核对发现 40 个 CRLF 转换，36 项有 ZIP 内原字节可读回，另四项属于未上传的隐藏夹具。Windows 独立 CLI 77/78，关闭 stdout 和断管两个用例均通过。受控 `relay-retirement-held` 用例退出 1、耗时约 5 秒、原生线程仍保留，两路管道为空。本机在同字节制品复现。释放对照仍通过，保留早期帮助输出和诊断兼容性的欠项。[最终 M0 作业](../../out/m3-ci-remote/5fb8cac/jobs-20261130-060838-373605.json) · [Fast 和 CLI 收据](../../out/m3-ci-remote/5fb8cac/artifacts-retained-20261130-055106-286346.json) · [Windows 字节差异](../../out/m3-ci-remote/5fb8cac/windows-sdk-recipe-crlf.json) · [Windows relay 原件](../../out/m3-ci-remote/5fb8cac/artifacts-retained-20261130-055531-952056.json)

第四轮 Full 的网络隔离成功，报告只有 loopback，外部连接失败 `ENETUNREACH`。冷缓存缺少锁定编译器的派生视图，于两次离线构建前阻断。实际 ARM64 来宾启动 `6.8.0-147-generic-64k`，两个页面 API 均测得 65,536 字节。启动 21 项和独立 M2 探针四组通过，SDK 通过 240/241。`qaplet-host.m3-cjs` 在 180 秒命令边界退出 137，SDK 来宾及最终 Full 判定保留失败。[离线原件收据](../../out/m3-ci-remote/5fb8cac/artifacts-retained-20261130-055212-922972.json) · [64 KiB 来宾原件收据](../../out/m3-ci-remote/5fb8cac/artifacts-retained-20261130-060838-928131.json)

## 第五轮候选本地验收

Windows 包外耐久 Host 在三次预热后初始化当前线程已有的两个 Event 缓存槽，再测固定资源基线。本机同一候选原件经 Ubuntu 工具链双架构编译，Windows 在 205.034 秒通过 1,000 次生命周期，在 21.918 秒通过 100 次混合，均通过独立原件复核。单独加入 Win32 Event 仍触发固定基线失败。缓存已有零或一个 Event、第二次获取失败及已有满缓存的对照均验证。第四轮真实失败复核继续失败。[原始复跑与故障对照索引](E:/qaplet-m3-build-work-20261129/m3-43-event-cache-baseline/summary.json)

Ubuntu Full 在断网前显式准备锁定工具链视图，旧离线验证入口保持原判定。突发的冷缓存问题在本机真实隔离环境复现，修复后两次离线构建的六个产物逐字一致，14 项拒绝、零次外部网络尝试、原输入不变，原件封存和两个真实权限检查均通过。[本地 Ubuntu 原件](E:/qaplet-m3-build-work-20261129/44-offline-native-2a08d8a/raw-out.tar.gz)

Windows 在 `core.autocrlf=true` 检出后，1,206 个 SDK 配方文件全部与固定 Ubuntu 原件的摘要和字节数相同。故意保留 CRLF 的 half-open fixture 也保持原字节。Windows 本地收集了七个隐藏输入，CI 原生 SDK ZIP 已接入隐藏文件上传。Windows 管道线程清退用例的失败原件仍保留。[Windows 原样输入收据](E:/qaplet-m3-build-work-20261129/44-windows-lf-consumer-inputs/retained-consumer-inputs.json) · [受控管道失败本地复跑](../../out/44-relay-native-5fb8cac/report.json)

最终修订 `de4170b` 的 Ubuntu 全量合同 598 项，347 项通过、251 项跳过、零失败。独立复审补齐原生上传 Action 的类型、名称与引用检查。错误动作、空值、数字及空引用的五个控制通过本地公开入口产生结构化失败原件。候选已推送到 `codex/m3-acceptance`。[全量合同日志](../../out/m3-ci-local/contracts-de4170b.log) · [两轴审查摘要](../../out/m3-ci-remote/5fb8cac/review-de4170b/summary.md) · [M3 原生作业](https://github.com/moorefu/qaplet/actions/runs/46367631106) · [M0／SDK 作业](https://github.com/moorefu/qaplet/actions/runs/46367631214)

第四轮实际 64 KiB 的同字节 CJS 单项在本机 300 秒外层限额仍退出 137，158 个原始 payload 输入在前后均按 SHA-256 验证。另用当期包外 SDK 构建诊断 Host，已进入 1,024 次生命周期，分别于来宾单调时间 100.963、194.732、287.575 秒完成第 128、256、384 次。三段实际进度相近，较晚的预算断言尚未执行。原始同字节完整复跑另行计时，保留已有超时判定。[同字节超时原件](E:/qaplet-m3-build-work-20261129/m3-44-cjs-64k-46361095419-replay/verification.json) · [单独进度诊断](E:/qaplet-m3-build-work-20261129/m3-44-cjs-64k-46361095419-progress/verification.json)

第五轮 Windows GitHub 原件确认，1,000 次在 142.673 秒完成，每次销毁后均为 150 个句柄，线程 4–7，基线为 150 和 7。第 122 次也保持 150 和 7。100 次混合在 17.882 秒完成，每次销毁后均为 153 个句柄和 7 个线程，等于该工作负载独立基线。两次均通过严格原件读取。固定 Oracle 作业仍保留差异。[Windows 归档 SHA-256 收据](../../out/m3-ci-remote/de4170b/artifacts-retained-20261130-064531-980111.json) · [1,100 次原始屏障回读](../../out/m3-ci-remote/de4170b/windows-lifecycle-and-mixed.json)

第五轮五个原生目标的启动、旧 SDK、1,000 次生命周期和 100 次混合全部通过。Ubuntu 原始作业通过 Fast SDK 241/241、CLI 71/71、实际断网双构建和离线传输封存。两次断网构建的六个文件逐字一致，损坏输入在使用前被拒绝。M0 Full Core 独立判定通过，整体工作流保留其它所选路线失败。[M3 原生作业](https://github.com/moorefu/qaplet/actions/runs/46367631106) · [M0／SDK 作业](https://github.com/moorefu/qaplet/actions/runs/46367631214)

第四轮原始 CJS Host 在实际 ARM64 64 KiB 的独立长窗口完整复跑，用时 763 秒，执行越过全部 1,024 次循环。随后在第 128 行的 CJS 循环父模块截止期复合断言失败，退出 1。158 个 payload 文件在前后均核对原始摘要，来宾正常退出。下一次定向复跑单独核对 Runtime 创建、宿主函数注册、入口错误码和实际扫描标记。[同字节完整复跑](E:/qaplet-m3-build-work-20261129/m3-44-cjs-64k-46361095419-completion/verification.json)

第五轮七份原生相关 ZIP 已按 GitHub SHA-256 原样保存。用 `de4170b` 固定源码独立回读五行，所有生命周期和混合工作负载均通过复核。合入后的 `6e80fe9` 读取器又从同批原件确认每个平台的 `04-discovery`，所有工作负载和既有差异逐项相同。Linux x64 的另一份旧归档对照改写了原始 stdout 和其摘要，读取器拒绝计分。`04-missing` 仍待针对默认导出实跑。[M3 七份原件收据](../../out/m3-ci-remote/de4170b/artifacts-retained-20261130-110435-093613.json) · [精确原版五行回读](E:/qaplet-m3-build-work-20261129/archive-replay-46367631106/archive-replay-summary.json) · [合入后新增的逐目标回读](../../out/m3-ci-remote/de4170b/builtin-discovery-exact-source/summary.json) · [旧归档及改写对照](E:/qaplet-m3-build-work-20261129/43-builtin-discovery-replay/summary.json)

| 原生目标 | 已通过 | 非通过 | 未运行 |
| --- | ---: | ---: | ---: |
| Linux x64 | 86 | 2 | 345 |
| Windows x64 | 85 | 2 | 347 |
| macOS Intel | 86 | 1 | 338 |
| macOS ARM64 | 86 | 1 | 338 |
| Linux ARM64 | 86 | 1 | 341 |

第五轮 M0 原件核实 Windows 原生 SDK 240 项全部通过，七个 dot fixture 全部随 ZIP 保留。Windows 独立 CLI 仍为 77/78，挂起 relay 后退出 1、耗时 5.017 秒。Intel macOS 的原生 SDK 为 240/241，CJS 退出 1 并命中与延长来宾复跑相同的第 128、197 行，监控器记录未超时。实际 ARM64 64 KiB 的 SDK 为 239/241，CJS 仍到 180 秒上限，新增的 Runtime 旧目录失败发生在 `module_errors`，退出 1。[M0 全部作业状态](../../out/m3-ci-remote/de4170b/jobs-20261130-075341-641364.json) · [M0 七份关键原件收据](../../out/m3-ci-remote/de4170b/artifacts-retained-20261130-110643-406021.json)

用冻结的 Ubuntu SDK 在实际 64 KiB 来宾重编定向 Host 后发现，20 毫秒下循环和非循环对照都在扫描标记前结束。250 和 500 毫秒下，两个对照均在约 90 毫秒进入标记。非循环对照约 190 毫秒正常完成，循环对照保留 `QAPLET_DEADLINE_EXCEEDED`，两个上限分别实测约 253、529 毫秒。正在验证单独调整这段扫描夹具和实际 64 KiB CJS 作业外层时限的候选。[扫描路径对照与独立复核](E:/qaplet-m3-build-work-20261129/m3-44-cjs-64k-46361095419-cyclic/verification.json)

第四轮与第五轮来宾的 Runtime 有相同的 158 个 payload SHA-256。第四轮 41 秒通过，第五轮 56 秒失败。本机同字节复跑两次通过、一次复现相同 stderr 和退出 1。拆分探针确认超长相对导入的单个模块派发约 29.6 秒后触及 Runtime 30 秒活跃预算，入口未结算。仅构造原字符串及仅导入未提供的内建各自通过。相同长字符串交给公开 `new URL` 也耗尽约 30 秒，定位到路径上限校验前的 URL 规范化。修复范围锁定无转义的单个相对路径分量，并保留错误的 `input` 和 `module` 字段及其它路径规范化语义。[同字节和拆分对照](E:/qaplet-m3-build-work-20261129/m3-44-runtime-64k-46367631214/SUMMARY.md)

`904491e` 固定 SDK 在实际 `6.8.0-147-generic-64k` 来宾通过全部 241 项。两处页面 API 和 `smaps` 核对 64 KiB。CJS 实测 762 秒，退出 0、stderr 为空，跑完原有 1,024 次循环并通过后续断言。来宾关闭正常。该次执行绑定 `904491e` 的 SDK 和配方。下一份固定候选独立复跑并核对完整启动脚本，启动种子的时钟字段单独处理。[实际 241 项原始来宾报告](E:/qaplet-m3-build-work-20261129/m3-44-cjs-64k-904491e-validation/guest.json)

## 新增原生用例与 64 KiB 验收

固定 SDK `23c6a3f` 在实际 ARM64 64 KiB 来宾跑通 241 项，读取器独立复核全部命令、输入和日志。CJS 夹具原样执行 1,024 次生命周期，随后通过循环父模块断言，总计 749 秒。16 种原件字段改写和 5 种时限改写均被拒绝。[独立读取](E:/qaplet-m3-build-work-20261129/m3-44-cjs-64k-23c6a3f-validation/import.json) · [拒绝原件](E:/qaplet-m3-build-work-20261129/m3-44-cjs-64k-23c6a3f-validation/live-contracts-recheck/)

`50aabfb` 对可确定超限的单分量字面相对导入，在进入 URL 规范化前保留原有 `RangeError`、错误码、`input` 和 `module`。原供件在实际来宾触发 15 秒定向看门狗，新供件 2 秒通过，完整 Runtime 用例在原有 60 秒上限内用时 16 秒。五项同 SDK 的模块验证也在 Ubuntu 与 Windows 通过。[定向反例](E:/qaplet-m3-build-work-20261129/m3-44-relative-path-budget/focused-red/verification.json) · [ARM64 复验](E:/qaplet-m3-build-work-20261129/m3-44-relative-path-budget/guest-green/verification.json) · [Windows 复验](E:/qaplet-m3-build-work-20261129/m3-44-relative-path-budget/windows-validation-d-drive/verification.json)

合并后的 `9d4e68b` 在固定内核 `6.8.0-147-generic-64k` 上实测 65,536 字节页和 64 KiB `smaps`，全部 241 项原始结果及独立读取通过。完整 Runtime 17 秒，CJS 764 秒，来宾退出且未触发看门狗。两轴复审随后补强了读取器。`d11607f` 的定向来宾从原始启动日志核对实际 `/init` 摘要，四类改写均被拒绝，先前 #45 和 17 项普通 M0 原件按各自身份通过重放。[合并版原始报告](E:/qaplet-m3-build-work-20261129/m3-44-integrated-9d4e68b-validation/guest.json) · [独立读取](E:/qaplet-m3-build-work-20261129/m3-44-integrated-9d4e68b-validation/import.json) · [新版验证与改写对照](E:/qaplet-m3-build-work-20261129/m3-44-guest-review-repair-controls/final-d11607f0318da7f61b83b9c867f213ae495bfbd9/)

同一 GitHub 第五轮封存 SDK 和签名 Node 供件下，新接入的子进程差分在 Ubuntu WSL x64 实跑 27 项，在 Windows x64 实跑 25 项，全部通过。四个篡改对照核对参数、继承的 stdin、Unicode 路径下的执行副本和 Windows SDK 子程序。新增 Buffer 套件在两端各通过 18 项必需目录与 13 项补充夹具，改写夹具和原始输出各触发一项拒绝。两套验收在隔离工作树清理后从封存源码回读通过。其余三个原生目标需使用新作业证据。Buffer 的 C 限额与独立 NaN 表示合同继续按原范围记录。[子进程 Windows](E:/qaplet-m3-build-work-20261129/43-child-oracle-ci/win-x64-retained-matrix.json) · [子进程 Ubuntu](E:/qaplet-m3-build-work-20261129/43-child-oracle-ci/linux-x64-retained-matrix.json) · [Buffer 原件](E:/qaplet-m3-build-work-20261129/43-buffer-oracle-ci/final/)

## 第六轮 GitHub 验收

2026-11-30，`657c135010fba74c4e7a9cd043be4953c9e73501` 的五个原生目标通过启动、旧 SDK、1,000 次 Node 生命周期和 100 次 Node 混合资源。七份 GitHub ZIP 按 provider 大小和 SHA-256 核对，严格读取器独立重放。Linux ARM64 的独立历史 C9 通过 1,000／100。Linux x64 通过 1,000 次，混合首轮在 `cycleTimerDone` 退出。把定时器设为 250 毫秒的本地对照三次复现。等待原定时器完成后，三次延迟对照和五轮原 1 毫秒混合各 100 次均通过。超出既有截止期仍失败。[M3 原始作业](https://github.com/moorefu/qaplet/actions/runs/46437511067) · [七份 ZIP 回执](../../out/m3-ci-remote/657c135/artifacts-retained-attempt1.json) · [C9 对照](E:/qaplet-m3-build-work-20261129/m3-linux-c9-timer-evidence/verification.json)

五平台保留 CJS 静态导出名 U+0000 差异，Linux x64 额外保留 Promise 构造器观察差异。Windows 慢管道对照中，两端均实写 131,073 字节。固定 Node 的观察顺序为 `ready, return, callback`，Qaplet 为 `backpressure, return, drain, callback`。原固定夹具的 Node 背压断言失败。[五行原始回读](E:/qaplet-m3-build-work-20261129/archive-replay-46437511067/archive-replay-summary.json) · [Windows 顺序对照](E:/qaplet-m3-build-work-20261129/actions-46437511067/console-pressure-controlled/observations.json)

同提交 M0 通过 Ubuntu 断网双构建、Windows 完整 CLI 78 项及独立 Windows 诊断 6 项。实际 ARM64 来宾核对内核 `6.8.0-147-generic-64k` 和 65,536 字节页，SDK 通过 240/241。唯一失败 `qaplet-host.m3-cjs` 在 1,200 秒退出 137，stderr 为 `Killed`。独立启动和四组 M2 探针通过。Intel Mac 于 10 分钟作业上限取消，ARM64 Mac 原生作业取消。[M0 原始作业](https://github.com/moorefu/qaplet/actions/runs/46437511197) · [Windows CLI ZIP](https://github.com/moorefu/qaplet/actions/runs/46437511197/artifacts/15389462122) · [实际 64 KiB ZIP](https://github.com/moorefu/qaplet/actions/runs/46437511197/artifacts/15390474952)

## 第七轮 GitHub 验收

2026-11-30，`fd68b868b21509b7d935659ee33de2b3eb30e3b2` 的五个原生目标各通过 12 项原版 Commander，共 60 项。八份原始 GitHub ZIP 通过大小和 SHA-256 核对。用相同原件独立回读五个目标与七组 npm 原件。Linux x64、Linux ARM64、Windows x64 的独立历史 C9 各完成 1,000 次生命周期与 100 次混合。两个 Linux 目标的句柄分别保持 5 和 6，Windows 保持 143 和 146。[M3 原始作业](https://github.com/moorefu/qaplet/actions/runs/46448580863) · [ZIP 回执](../../out/m3-ci-remote/fd68b86/artifacts-retained-attempt1.json) · [Commander 独立回读](E:/qaplet-m3-build-work-20261129/archive-replay-46448580863/commander-originals-replay.json)

五个目标通过 1,000 次 Node 生命周期，四个通过 100 次 Node 混合。Windows 第一次混合在完成 67 个循环后于取消批次失败，第二次在完成两个循环后再次触发相同的稳定 OPEN 资源断言。第一次的 `36-spawn-flood` 返回 `Node resource limit exceeded`，第二次该项两端输出相同。两份 ZIP 各按自己的 GitHub 工件身份保存。[Windows 第一次 ZIP](https://github.com/moorefu/qaplet/actions/runs/46448580863/artifacts/15392953911) · [Windows 第二次 ZIP](https://github.com/moorefu/qaplet/actions/runs/46448580863/artifacts/15398047321)

| 原生目标 | 原件回读通过 | 不通过 | 未运行 |
| --- | ---: | ---: | ---: |
| Linux x64 | 131 | 2 | 300 |
| Linux ARM64 | 131 | 1 | 296 |
| Windows x64 | 127 | 3 | 304 |
| macOS x64 | 129 | 1 | 295 |
| macOS ARM64 | 129 | 1 | 295 |

表中为第一次运行按该提交严格矩阵回读的结果。Commander 成绩另有原件。五端保留旧 CJS U+0000 差异，Linux x64 另保留 Promise 构造器观察差异，Windows 另保留 Console 慢管道和第一次的 `36-spawn-flood`。[第七轮五行原件回读](E:/qaplet-m3-build-work-20261129/archive-replay-46448580863/archive-replay-summary.json)

同提交的 Intel Mac SDK 作业保留完整 241 行。240 项通过，`qaplet-host.m3-cjs` 达到 180 秒命令时限，进程退出 -9，两路输出为空。实际 64 KiB 的 CJS 用时 18 分 13 秒，完成 1,024 次生命周期及后续断言。该来宾 SDK 合计 240/241，`qaplet-host.m2-process-js-partial` 在约 32 秒退出 1，stderr 保留 `DEADLINE_EXCEEDED`。实际 ARM64 来宾定向复跑仅选该命令，158 个 payload 字节、命令参数、真实内核和 QEMU 均核对同一原件，三次通过。正式整批结果继续失败，偶发原因待证。[M0 原始作业](https://github.com/moorefu/qaplet/actions/runs/46448581035) · [Intel Mac SDK ZIP](https://github.com/moorefu/qaplet/actions/runs/46448581035/artifacts/15394607663) · [实际 64 KiB ZIP](https://github.com/moorefu/qaplet/actions/runs/46448581035/artifacts/15395233895) · [三次定向原件](E:/qaplet-m3-build-work-20261129/m3-44-partial-64k-46448581035-isolated/)

## 第八轮候选

2026-12-01，`26c6c6363bca0181d6ac2cf963f0d1a9647da0ac` 合入 `codex/qaplet-m3`，快进推送至 `codex/m3-acceptance`。该候选包含固定 QuickJS 的 CJS 导出 atom 修复、Windows Node 混合夹具的实际辅助执行者回收、Intel Mac 原生 SDK CJS 的 360 秒命令监控，以及实际 64 KiB SDK CJS 的 1,800 秒命令监控与 2,400 秒外层监控。原有历史失败按各自提交及监控边界保存。

独立 Standards 与 Spec 审查均无阻塞发现，本机预检通过。固定 Ubuntu 克隆的合同初次运行有一项复用夹具被判时间异常。同一提交重跑 634 项，372 项通过、262 项按条件跳过。固定 CJS 输入 `274ec4e` 的 Ubuntu 和 Windows 原版 Node 对照各通过 34 项，包外 C 各通过四项。Windows 回收修复在 `d11607f` 固定 SDK 上以同一公开入口通过 Windows 和 Ubuntu 各 100 次混合及严格读取，Windows 另完成 15 秒 OPEN 短测。这些本机结果有各自供件身份。[Ubuntu 全量合同重跑](../../out/m3-ci-local/contracts-26c6c63-retry.log) · [CJS 固定输入证据](E:/qaplet-m3-build-work-20261129/m3-cjs-nul-export-worktree/out/input-validation/pinned-handoff.json) · [Windows 工件回读](E:/qaplet-m3-build-work-20261129/m3-windows-node-mixed-barrier-evidence/ordinary-standard-native-100/verified.json) · [M3 原生作业](https://github.com/moorefu/qaplet/actions/runs/46462506072) · [M0 与实际 64 KiB 作业](https://github.com/moorefu/qaplet/actions/runs/46462506517)

