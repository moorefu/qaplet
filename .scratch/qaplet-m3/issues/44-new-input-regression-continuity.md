# 44: 新输入的 M0/M1/M2 回归连续性

**What to build:** 按当前引擎/recipe/产品身份重取适用旧阶段回归，保留历史范围与既有正式欠项。

**Blocked by:** [42 可搬迁 CLI/SDK 与包外 C 应用](42-relocatable-sdk-c-host.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q1、Q51、Q52
**User stories:** US-140
**Contract coverage:** T03、T06
**Acceptance coverage:** GX-12

## Acceptance criteria

- [x] 锁定42交接的当前产品/引擎/recipe/SDK及原上游/补丁身份，明确M3变更触及的M0/M1/M2回归范围。
- [x] 必要QuickJS补丁和输入版本显式存在，不静默升级上游或删既有反例；取得适用新字节的加载/ABI/模块/stop/预算/异步清理回归。
- [x] 旧模式重复求值、冻结ESM、含等待期限、旧结构/数值/owner/重入及M2可靠完成/物理保留按原合同保持。
- [x] 旧阶段已有成绩只保留原source/recipe/平台范围，不能改写为当前成绩；适用平台未实跑保留not_run并阻断相应正式签发。
- [x] M2既有正式欠项独立列明，本票是新输入回归连续性，不借M3记录宣称整个M2已完成。
- [x] 受控故障、引擎probe、SDK/CLI消费者及真实系统证据分别绑定；修复后更新当前材料并复验，不覆盖失败原件。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票按父规格对应正式门槛验收；缺必需目标/原件不得标完成。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-08：恢复因磁盘空间中断的已确认48票发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29：用 #42 固定产品 `e559ef4` 重跑 Ubuntu/Windows x86_64 的 M0 probe、旧模式公开 SDK/CLI 和包外混合 C 合同。Windows 首次模块身份失败随 fixture 所在位置复现于历史 M2 和两个 M3 供应。D 盘上的 SDK ZIP 同字节 fixture 定向复跑通过。原失败、缺失目标、可选 symlink 拒绝和旧 M2 正式欠项见[本地验证记录](../validation-44-continuity.md)。必需正式平台仍缺，保留 `in_progress`。

2026-11-29：同一供应在锁定实际 ARM64 64 KiB 完整系统来宾通过 M0 探针 17 项、普通旧 SDK 229 项和额外混合 C 12 项。三个原生目标及历史专项的其余组仍待验证，原件摘要和剩余范围见[64 KiB 补验](../validation-44-continuity.md#实际-arm64-64-kib-补验)。

2026-11-29，固定 `48b9423` 重跑普通旧模式目录、混合 C 和旧 C9。实际 ARM64 64 KiB 新增十项直接 CLI 信号回归全部通过。三个原生目标及旧故障、TTY、受控信号和 backend／ABI 的其余组待验证。执行状态为 `in_progress`。[当前供件和原件](../validation-48b9423-platform.md)

2026-11-30，独立的 229 项旧 SDK 入口接入 CI。冻结 `48b9423` 在 Ubuntu 通过 229 项，Windows 定向补验后累计通过 228 项，一项可选 symlink 保留权限阻断。修复 stock Host 的 execFile 参数路由后，定向包外宿主通过三项 Ubuntu 和两项 Windows 实跑。正式新供件及其余原生／历史专项待验，执行状态为 `in_progress`。[CI 接入和原件](../validation-github-ci.md)

2026-11-30，两轮都通过五个原生目标的启动与独立旧 SDK。首轮 M0 Fast 的 CJS 包外用例在 30 秒外层监控下超时，Ubuntu 同字节复跑于 72.243 秒通过。`0fb9b96` 设置该用例的 180 秒外层监控，GitHub 复验于 116.909 秒通过。第二轮 Fast 目录为 240/241，唯一失败为 `qaplet-host.m3-runtime` 的 50 毫秒入口断言，同字节 Ubuntu 本机连续八次通过。历史专项仍待验证，本票为 `in_progress`。[两轮结果与原件](../validation-github-ci.md)

2026-11-30，第三轮五个原生目标的独立旧 SDK 均通过，Fast SDK 241/241 全部通过。Ubuntu 随后的独立 CLI 消费者 `final-output-invalid` 在继承的 stdout 无效时报告 `UNSUPPORTED`，该项要求 `IO_ERROR`，其余 70 项通过。相关原件与必需历史专项继续跟踪，本票为 `in_progress`。[第三轮原件](../validation-github-ci.md#第三轮验收)

2026-11-30，`5fb8cac` 的 Fast SDK 241/241、Ubuntu CLI 71/71，Windows 无效 stdout 和断管用例也通过。当前隔离构建已在新候选本机实测通过，Windows 配方的 40 个换行差异已在真实检出验证修复。第四轮 Windows 原生 SDK 完成 240 个用例记录，比较输入失败。挂起 relay 的继承管道输出和实际 64 KiB 的 CJS 命令边界仍有失败原件，需要后续验证。执行状态为 `in_progress`。[第四轮原件](../validation-github-ci.md#第四轮验收) · [第五轮本地验收](../validation-github-ci.md#第五轮候选本地验收)

2026-11-30，`de4170b` 的 Ubuntu 真实断网双构建、Fast SDK 241/241、CLI 71/71、Windows SDK 240/240、七个原样隐藏输入和独立 Full Core 均通过。Windows 挂起 relay 后的继承管道输出仍需修复。Intel macOS 的 CJS 失败与实际 64 KiB 单项完整复跑触发同一个循环扫描断言，定向复跑确认旧活跃时限在扫描标记前耗尽。第五轮 64 KiB 另有独立 `module_errors` 失败，正在定向复跑。执行状态保持 `in_progress`。[第五轮原件和诊断](../validation-github-ci.md#第五轮候选本地验收)

2026-11-30，合并两项修复的 `9d4e68b` 通过实际 ARM64 64 KiB SDK 全部 241 项并完成独立回读。完整 Runtime 用时 17 秒，CJS 用时 764 秒，其中 1,024 次生命周期及后续循环断言全部完成。新版读取器在 `d11607f` 实跑并核对来宾实际启动脚本摘要与外层时限，原 #45 和普通 M0 记录各按原身份复核。Intel macOS 新作业、Windows 挂起 relay 与其它历史专项继续跟踪，执行状态为 `in_progress`。[新增验收及原件](../validation-github-ci.md#新增原生用例与-64-kib-验收)

2026-12-01，第七轮实际 ARM64 64 KiB 的 CJS 用时 18 分 13 秒并通过，完整 SDK 保留 240/241。旧进程部分写入用例触发 Runtime 截止期，同字节实际来宾单项复跑三次通过。Intel Mac 的失败原件仅 CJS 达到 180 秒命令时限。第八轮为这两个执行环境按范围调整 CJS 的外部监控，继续复验原生和实际页大小路线。本票保持 `in_progress`。[第七轮 GitHub 验收](../validation-github-ci.md#第七轮-github-验收) · [第八轮候选](../validation-github-ci.md#第八轮候选)

2026-12-01，第八轮 `26c6c63` 的 Full Core、五个原生公开 SDK、实际 ARM64 64 KiB 和独立旧系统后端均取得原件。独立回读核对了公开 ABI、模块与实际清理，另发现 Windows 回读 Linux 来宾时的文件路径拼写问题。第九轮 `1f92e84` 使用新配方，本票保留 `in_progress`。[第八轮原件逐项复核](../validation-44-round8-verified.md)

2026-12-01，第九轮 `1f92e84` 的 M0 Full 235/235、五原生 SDK、实际 ARM64 64 KiB SDK 241/241、独立 M2 后端与聚合门禁均取得原件并复核。第九轮 M3 供应另有五原生旧模式通过及三个适用原生 C9 通过，SDK 与 APE 按各自供应绑定。第十轮 `0536911` 继续刷新适用原件，本票保留 `in_progress`。[第九轮原件复核](../validation-44-round9-verified.md)

2026-12-01，第十轮固定源码 `0536911` 的五原生、实际 ARM64 64 KiB、Full Core、受控故障和包外旧 SDK 行为均取得并回读原件。本票在该固定供应范围内为 `completed`。下一轮 URL 解析、引擎或发布字节变更需重取受影响的旧回归，第 43 票继续跟踪 Intel Node 路线。[第十轮验收及原件](../validation-44-round10-verified.md)

2026-12-02，第 52 轮固定源码 `e0791fc` 的 M0 Full、五原生 SDK、实际 ARM64 64 KiB SDK 及最终门槛通过并已回读原件。[第 52 轮回归连续性与原件](../validation-44-45-round52-verified.md)
