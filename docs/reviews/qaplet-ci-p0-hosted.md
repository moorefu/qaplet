# CI P0 托管实测与恢复点

2026-12-16，CI01–CI04 工作流验收完成。[C 输入与此前失败](qaplet-ci-execution-profile-v2-validation.md)保留原身份。D 为主工作区 `out/ci-p0`，下列相对路径以 D 为根。开发头作者与提交者均为 moorefu，#11 测试合并对象的提交者为 GitHub。开发、普通集成、Full 各自按原始提交验收，未向其他提交转移资格。

| 真实事件 | 受测 Git 身份 | 选择及结果 |
| --- | --- | --- |
| [开发 push](https://github.com/moorefu/qaplet/actions/runs/49637756745) | `eddbc48e628d22c35f7adbbce9e27a946dea083d` | Fast 与 M3 九组定向，重验后通过。五原生、64 KiB 和双端长测未选，欠 Full |
| [普通 PR #9](https://github.com/moorefu/qaplet/actions/runs/49603294625) | `e83fd3851fb4b3b85664767fc5b10f4a6e385372` | Cross，M0 启动与 SDK 各五端，M3 native 五端及旧合同通过，未选扩展 |
| [高风险 PR #11](https://github.com/moorefu/qaplet/actions/runs/49638892736) | `922f3c0a148e8c9f6f7e4ff680cdcd2d3555dc54` | integration / Full / extended，第 1 次完成适用集合，无待验工作流项 |

- #9 的父提交依次为 `ba5e556f8f25e7faf9c3f223aebefe650f50859d` 和 `4b989380b3f6b2489ddd044b496c48b38da693dd`。仅改动模块缓存夹具。#11 的父提交依次为远端 C `4ec3f1e3d2c1b960b7f539b6ac79c3665d369d5d` 和开发头 `eddbc48e`，后者与合并对象的树均为 `19746e57f4db6861a4043ef9e95ed0ee67f1d305`。本地起点仍为 `b4a4f44e`。
- R12 仅对扩展 PR 回读改用与 M0 相同的 Ubuntu 22.04，锁定 QEMU 6.2.0，普通 PR 仍为 24.04。Ubuntu 22.04 检查 1174 项，903 通过、271 跳过，Windows 工作流合同 33 项通过。见 `r12-local.json`。#10 清单与本机等字节输入的九组实跑只作诊断，见 `r11-local-qemu-results.json`。
- 原计划按事件及 Git 双亲复算，见 `r11-hosted-plans`、`r11-cross-plan-a3`、`r12-push-plans`、`r12-full-plans`。Full 计划 ID 为 `c6200b72aff8cf9b38913d2263e2e1464e284d1a0acee2c656cb43ead39d1a60`。手动 candidate、RC、正式发布路径只有本地合同测试，本轮未调度。

## 失败与精确重验

- 开发第 1 次 [Fast](https://github.com/moorefu/qaplet/actions/runs/49637756745/job/152876132987) 冷缓存获取及校验 Zig 507 秒，编译执行 66 秒。GitHub 明确报告超过 10 分钟上限，上传步骤成功。见 `r12-push-fast-cancelled-a1.json` 和 `r12-fast-a1/cancelled-observation.json`。即使归档 16925663004 有 159 例与公开 C 通过，作业结论仍为取消，build 拒绝。Linux 和 Windows 各 40 条 M3 定向通道均通过。见 `r12-fast-a1`、`r12-targeted-logs.json`、`r12-push-a1`。
- 同一 run 第 2 次只重验 [Fast](https://github.com/moorefu/qaplet/actions/runs/49637756745/job/152891626880) 与下游。冷缓存作业 231 秒，首末日志约 227 秒，重新执行的 159 例及公开 C 通过，归档 16927323270。未重跑两端定向。`r12-fast-a2`、`r12-push-gates`、`r12-replay-push` 核实两份门禁与 12 个拒绝反例。第 1 次的离线诊断先误向无该输出的 targeted 插入 plan_id，修正为修改 m3-plan 的实际输出后，`gate-diagnostic-v2` 复现拒绝及 8 个负例。
- #9 前两次未取得 macOS ARM64 运行器，GitHub 报告容量不足，见 `r11-macos-capacity-both.json` 和 `r11-macos-capacity-a2.json`。保留两次拒绝。第 3 次从 M3 计划起完整重验，16 个 M3 原件均为当次，目录总长 4,130,785,260 字节，五端和旧合同通过。M0 仍缺一端，build 拒绝。第 4 次仅执行缺失的 M0 作业、矩阵、build 及观察，沿用同提交已通过作业。未跨次拼接 M3。见 `r11-cross-a3/retained-envelope.json` 和 `r11-cross-a4`。两道门禁复现，拒绝 18 个负例。

## Full 的原件与覆盖

1. `r12-disconnected` 收录断网双构建与页计划。隔离网络命名空间仅有回环接口，6 份二进制逐字节相同，16 项检查通过。原生 Linux ARM64 为 4096 字节。锁定来宾的 M0、SDK、M2 各有 21、241、4 个用例，均实测 65536 字节和 smaps 64 KiB，属于系统模拟。启动矩阵六目标、SDK 矩阵五原生通过。
2. `r12-full-core/offline-1/core.json` 在相同 Git 树下由原 Core 读取器复验 13 份内层 ZIP、235 项、762 条证据索引。报告 SHA-256 为 `dc65dd96857219eecee7701ac8899aaaafd836c8e896f7d465ec4c136f4ec709`。
3. `r12-full-endurance/extended-readback/diagnostic.json` 核对归档 16934418052 与 16934663132。Linux、Windows 各 10000 次 mixed，分别耗时 1138632 和 1193142 毫秒。各 2400 次 soak，分别为 3601366 和 3600391 毫秒。
4. [严格回读](https://github.com/moorefu/qaplet/actions/runs/49638892736/job/152943811844)完成托管原件校验。归档 16937578919 的原生报告 SHA-256 为 `2978527b32283d3972c38b547d97f2f61c1cce9d79dc510a886cc2876387076f`。SDK 配方为 `809562a958a94ba946f283a09ffe0e2d9cd154c6fe6d6158e72bd0c70388895c`，SDK 身份为 `cd355bbeb98c6ecc26fcfe5837576fb52913b502ff4110a0714d33568efea805`。
5. 本地以 `r12-pr-replay/retained-envelope.json` 复核事件、ref 及托管读取器给出的五原生与旧合同结果，16+2 份原件的 ID、名称、长度与 SHA 对应同一轮目录，共 4,133,075,296 字节。未在本机重新下载全部多 GB 原件。`retained-guests.json` 复核四组、九个独立报告和 141 个用例，public 在两个读取器共用同一原件，仅计一次。九次均为 emulated-system，未计入原生槽。
6. `r12-full-a1` 的 M3、build 归档分别为 16939665170、16937783355。离线复现两份通过，拒绝 18 个失败、缺件、错计划等反例。build 的 `admission_status=not_assessed`，证明范围限所选作业。产品结论取自各自原始报告。

## 同口径观察

本地热输入样本使用 `075ecc18e0683b2a992994ee31264aade1f8f259`，与托管冷缓存分开。W 为用户目录下的 `.codex/worktrees`。供件身份 `33d9ba38704315117473e1b50b52a51f05eb59f072ca379e9cb65fb69e5265b0`。同一 SDK、同一配方，预先封存并从仓库缓存读取 Oracle。每项一次。

- Ubuntu Fast 的 `W/p0-v/qaplet/out/fast-p0/workflow.json` 保留命令、缓存根与供件路径，`local-check.json` 记录 supplier 为 verified-reuse，旧执行结果未命中。外部墙钟约 295 秒，重新执行 159 例及公开 C。报告 SHA-256 为 `232f634b63ff2fb78a6eed6b6366e0859ab2d92327d79434f33b9345ff559edc`。
- 定向 Cross 的 Files 组复用上述供件，Linux 报告起止跨度 206.443 秒、组计时 193.463 秒，Windows 组计时 38.683 秒，均执行六条通道。见 `W/p0-v/qaplet/out/linux-fs1/groups.json` 与 D 的 `win-fs1/groups.json`。只覆盖该组，不声称完整 Cross。托管 R11/R12 Fast 均未命中缓存，见 `r11-fast-samples.json`、`r12-fast-samples.json`。尚无托管热缓存样本。

| 样本 | 作业跨度（秒） | 累计执行（秒） | 累计排队（秒） |
| --- | ---: | ---: | ---: |
| R11 两次冷缓存开发，终态作业 | 1240 / 1177 | 1967 / 1946 | 30 / 40 |
| R12 开发，首次 / 重验 | 1264 / 255 | 2374 / 246 | 24 / 8 |
| #9 首次 / 第 2 次，终态作业 | 3944 / 967 | 9672 / 53 | 373 / 7 |
| #9 第 3 / 4 次 | 5213 / 467 | 10489 / 451 | 39 / 14 |
| #10 Full，失败 | 6311 | 23954 | 700 |
| #11 Full，成功 | 8186 | 25877 | 388 |

表中工作流结论以 `r12-workflow-conclusions.json` 留存的 GitHub 按提交和事件查询结果为准，#9、#11 和 R12 开发最终均为 completed / success。仅 R11 开发两次和 #9 前两次使用终态作业计时。R12 开发两次、#9 后两次、#10 与 #11 的计时均取自效率作业结束前的 API 快照，按 `ci_evidence.py efficiency` 复算，不重复计入继承执行。`samples-r12-full.json` 按 runner 保存累计值。#11 的 Ubuntu 24 x64、Ubuntu 24 ARM、Windows、Intel Mac、ARM Mac、Ubuntu 22 x64 分别为 8065、1210、6219、3987、2185、4211 秒。创建至最后观察日志，R12 开发含重验约 1567 秒，#9 含间隔约 10895 秒，#11 约 8204 秒。终态 API 限流，未推定精确完结时刻或账单。

[改造前](../plans/qaplet-ci-execution-profile-v2.md#2-调研事实与实际耗时基准)有 M0 四次 39.3–102.9 分钟及 M3 三轮失败累计 950.4 作业分钟。本轮开发没有双端长测，Full 每端各一套。#11 的 portable-build 与 M3 supply 各执行一次，离线双构建继续独立。#10 与 #11 提交不同，未借用上次耐久结果。#11 耐久较慢一端 4833 秒，随后严格回读 2788 秒。完整候选和普通集成均超观察目标，不能从这些样本推算稳定提速率。

## 恢复边界

保留 `*-selection.json` 对应原 ZIP、失败与收到的 API 正文。按[现有入口](../development/ci.md)在新目录执行 verify、efficiency 与对应读取器。不得覆盖历史结果。GitHub 归档有期限，原件过期后仅有目录不能重新签发资格。上述专用分支及草稿未合入。公开分支查询曾返回 main 的 protected=false，详细保护与规则查询返回 401 或 403。工作流级负例已经验证，仓库级合入限制未确认。保持 `release_ready=false`。
