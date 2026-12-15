# CI Execution Profile V2 本地验证与恢复点

2026-12-15，S0 已核对，S1 / P0 为 **partial**。真实普通集成和固定候选未运行。P1、发行准备与后续产品线仍待 P0 验收。没有推送、开 PR、调度远端、调整保护、合入、打包发行或发布。当前 `release_ready=false`。

## 身份和范围

- [S0](../plans/qaplet-release-roadmap.md#s0) 保留 A/B/C、锁、资产、旧失败和历史原件。主工作区 `codex/m3.1-cosmocc-5.1.0` 保留原三份未跟踪计划。真正的 C 晋级为 `f49e17786d66bb0e3e96f312cdf079107428f2ef`，隔离基点 `b4a4f44e6f5fae5ed213fc86176cdc094b47e11e` 只追加 AGENTS.md。
- 本地 `codex/ci-p0` 集成了 `ci-s0`、`ci-routing` 和 `ci-groups` 各自隔离提交。提交者标识为 moorefu。以下 W 指用户目录下的 `.codex/worktrees`，候选为 `W/ci-p0/qaplet`，V 为 `W/p0-v/qaplet/out`，D 为主工作区 `out/ci-p0`。使用 `git log --format=fuller b4a4f44e..codex/ci-p0` 核对身份与完整顺序。
- 保留 `pinned`、SDK ABI 1、Cosmopolitan 5.1.0 资产 `880037446`、QuickJS `1cbb32a0b5d235b04cfffb55889958b4ea147fed`。统一锁 SHA-256 为 `d5a03e5fd7f716d68c83ce3ac3ad2a02fe6117fd30ff2c81c5bd3f584932ac16`。没有重做依赖升级。历史 M2 第 27 票、ZIP 差异和长期留存仍按路线图处理。

## 实跑与未选范围

固定执行身份为 `075ecc18e0683b2a992994ee31264aade1f8f259`。Ubuntu 22.04 / WSL2 x64 的干净 LF 检出使用根缓存和锁，构建 SDK 用时 423.335 秒。启动器、APE 和离线验签 Oracle 合计 742.518 秒，封存及所需 C 消费者 444.993 秒。分段计时只描述该机串行准备。见 V 的 `context-2.json`、`sdk-build2.log`、`startup2.log`、`p0-seal.log`、`m3-ci/oracle/acquisition.json` 和 `m3-ci/supply/sdk/build.json`。

| 对象 | SHA-256 |
| --- | --- |
| SDK recipe | `809562a958a94ba946f283a09ffe0e2d9cd154c6fe6d6158e72bd0c70388895c` |
| qaplet.com | `4d9b614f0ec4d4c62ddb25ef5915dc936e6954b5a2fde990bd3771eb288e59e0` |
| SDK ZIP | `2fb16febc8b106d050db375b833c3b315a2e23968cb47f07755ed0aa2965c601` |
| V/m3-ci/supply/lineage.json | `dafcd2d62f3780b1927010f8a564136daaa0493bdfd38b9d2b40df57b56e68fe` |

| 独立实测，各 n=1 | 耗时 | 结果及原件 | 报告 SHA-256 |
| --- | ---: | --- | --- |
| Ubuntu Fast，显式热供件，实际执行 | 295.017 s | Host 139、CLI 17、示例 3、公开 C 通过。V/fast-p0/local-check.json | `232f634b63ff2fb78a6eed6b6366e0859ab2d92327d79434f33b9345ff559edc` |
| Ubuntu Files | 209.062 s | 6 条通道及 7 个适用 Oracle 套件通过。V/linux-fs1/groups.json | `bee41d82f61e37958dda15c44cd24a81cadaff3de7d7bcf9f05d757ab42d0b4c` |
| Windows x64 Files，原 SDK 字节 | 38.683 s | 6 条通道及 6 个适用 Oracle 套件通过。D/win-fs1/groups.json | `081dd80f996a4ae4309d0cdfb365c4ee6f0d4b648c76d02a5edf7f75e1b55b14` |
| Ubuntu Engine | 92.115 s | 4 条通道通过，含 17 个启动用例、checkpoint、abort 及两个 Oracle 套件。V/linux-eng1/groups.json | `fe8d0fbd51a1cc7412aee50dafce4682e2ab7e4e8b2be9580329220068114102` |

Linux 为外部墙钟，Windows 为组计时。Files 覆盖 sync-files-c、async-files-c、files-c、path-url-c、path-url-intrinsics、oracle。各组报告保留选中、未选组及逐项 lane 原件。modules、buffer-stream、process、terminal、sdk、applications、endurance 未在本次组实测中完整运行。Windows Files 仅计该组，完整 Windows Cross 还须执行 Planner 选中的其他组和 M0。短测不签发五原生、实际 64 KiB、耐久或发行资格。

热本地 Fast 超过 30–90 秒观察目标。[改造前样本](../plans/qaplet-ci-execution-profile-v2.md#2-调研事实与实际耗时基准) 中 M0 四次 39.3–102.9 分钟，单次 49411860268 约 61.6 Job 分钟。M3 49394159569 失败墙钟 101.9 分钟，同提交三次失败累计 950.4 Job 分钟。改造后 Actions 样本数为 0，排队、冷/热、Job 分钟和速度比均未知。未减少正式验收范围。定向仍使用既有整套供应，P1 去重待实测。

## 调度与门禁

代码检查点 `8a212dced049533b383db2c4c446787ee46cb33c` 与上述执行身份之间变更了 PR 身份与回读、选择、工作流及测试。保留原产品成绩和原提交。命令与事件约束见 [CI 入口](../development/ci.md#fast--cross--full)。

- CI01/02 的本地选择见 D/plans-8a212dce，包含输入。流模块实际差异 `ffd329be..f2285f3a` 选择开发 Fast、普通 PR Cross 与五原生。基点至代码复验点的差异选择开发 Fast 且欠 Full，高风险 PR 选择 Full 和双端扩展。另有 Windows 显式路径与手工 full 输入。PR 参数用于离线分类，未冒充真实合并提交。
- CI03 复用 Ubuntu 供件、原 M3 lane 与签名 Oracle。按原命令选择 `groups --groups files` 或 `engine` 并提供封存身份、缓存、收据和全新输出目录。每次按 scope 与实际收据区分局部结果及未执行范围。
- CI04 的 11 项采集和 27 项 provider 合同通过，覆盖真实 Git 双亲、同仓库、原件摘要、过期、错 run/attempt、缺件、失败读回。网络与部分执行结果用受控夹具。高风险 PR 仅接受严格匹配的测试合并 SHA、同次 16 件原生/供应与两件双端扩展原件，缺失即阻断。原分支身份校验保持不变。
- 使用新采集路径离线检查历史 49497992466 的目录和两份真实 ZIP，再由原 `4ec3f1e3` Ubuntu 快照按旧锁和原供应路径回读四份原件。Linux / Windows 各 10000 mixed，Soak 分别为 3601301 / 3600416 ms。D/retained-3/supplement-report.json 的 SHA-256 为 `9d3a9713f200e621e85f18acb00b0812dacefe1a01d937fef51045ff58ac89ca`。仅证明历史归档兼容，未模拟实际 PR 或刷新产品资格。

## 失败与后续复验

- D/base-fast 为主树混合行尾的诊断，配方不同，未计入。首次预检的显式编码问题已修复。Windows 缺供件时停在准备阶段，封存后完成。诊断输入列表误作事件的失败也保留，已更正为显式路径输入。
- V/p0-check/native-check.stderr.log 保留首次完整检查 1134 项、271 跳过、1 失败。旧负例缺少 M3，提前在完整性检查失败。已改为由真实选择构造完整结果，再篡改 CLI。D/retained-1 保留当前锁拒绝历史候选供应记录，独立历史快照复验见 retained-2、retained-3。
- 固定提交审查按[双轴流程](../agents/review.md)执行。包在候选的 `out/reviews` 按轮次存放。首轮上下文分类不足时未派发。p0-r2 的发现已推动补强新增文件和评估器风险、混合平台选择、离线复验、手动欠项以及高风险 PR 原件校验。后续使用最新固定 SHA 与新目录分别生成、验证、派发，保留完整报告与差异。
- 主分支保护和适用 required checks 待核实，匿名查询受限。远端写入及调度授权为 blocked，实际开发 push、普通集成、稳定资格和远端保护行为为 not_run。取得授权后先核对 main、PR 基点、分支保护和实际受测提交，再依次取普通开发、普通集成与稳定候选的运行、任务明细、目录和原 ZIP。检查未选组、两个 always 门禁、五原生、断网、实际页大小、完整耐久及独立严格回读。按实际 run 留存 efficiency 观察，缺少任一必需项继续阻断。
- 需要撤回 CI 策略时以 `b4a4f44e` 配套脚本和工作流另起隔离复验，保留 C 和所有历史失败。禁止跨头改签或用绿色作业替代原件。
- W/p0-check/qaplet/out/check-p0-check 的 8a212dce 完整检查保留 1150 项、271 跳过、11 个初始化错误。Windows 可用的 unittest.enterContext 在 Ubuntu 22.04 默认 Python 不可用。改用标准库 ExitStack 管理相同替身，不删断言。后续轮次使用新的输出目录，保留 workflow.json、source-snapshot.json 及 native-check 日志。
