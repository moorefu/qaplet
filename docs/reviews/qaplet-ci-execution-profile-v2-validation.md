# CI Execution Profile V2 验证与恢复点

2026-12-16，S0 已核对，S1 / P0 的[开发、Cross 和 Full 实测](qaplet-ci-p0-hosted.md)已完成。下文按当时状态保留本地检查点、历次失败和修复。R11 的普通集成随后恢复，R12 在 #11 完成 Full。未授权变更既有分支、调整保护、合入或发布。当前 `release_ready=false`。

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
| Ubuntu Files | 193.463 s（组） | 6 条通道及 7 个适用 Oracle 套件通过。V/linux-fs1/groups.json | `bee41d82f61e37958dda15c44cd24a81cadaff3de7d7bcf9f05d757ab42d0b4c` |
| Windows x64 Files，原 SDK 字节 | 38.683 s | 6 条通道及 6 个适用 Oracle 套件通过。D/win-fs1/groups.json | `081dd80f996a4ae4309d0cdfb365c4ee6f0d4b648c76d02a5edf7f75e1b55b14` |
| Ubuntu Engine | 92.115 s | 4 条通道通过，含 17 个启动用例、checkpoint、abort 及两个 Oracle 套件。V/linux-eng1/groups.json | `fe8d0fbd51a1cc7412aee50dafce4682e2ab7e4e8b2be9580329220068114102` |

Linux Files 与 Windows Files 使用组计时。前者报告起止跨度 206.443 秒。早期外部观察值 209.062 秒没有独立计时原件，不再作为对照。其余 Linux 行为外部墙钟。Files 覆盖 sync-files-c、async-files-c、files-c、path-url-c、path-url-intrinsics、oracle。各组报告保留选中、未选组及逐项 lane 原件。modules、buffer-stream、process、terminal、sdk、applications、endurance 未在本次组实测中完整运行。Windows Files 仅计该组，完整 Windows Cross 还须执行 Planner 选中的其他组和 M0。短测不签发五原生、实际 64 KiB、耐久或发行资格。

热本地 Fast 超过 30–90 秒观察目标。[改造前样本](../plans/qaplet-ci-execution-profile-v2.md#2-调研事实与实际耗时基准) 中 M0 四次 39.3–102.9 分钟，单次 49411860268 约 61.6 Job 分钟。M3 49394159569 失败墙钟 101.9 分钟，同提交三次失败累计 950.4 Job 分钟。本地检查点没有改造后 Actions 样本。后续首次托管实测见文末。未减少正式验收范围。定向仍使用既有整套供应，P1 去重待实测。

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
- 主分支保护和适用 required checks 待核实，匿名查询受限。本地检查点时实际开发 push、普通集成、稳定资格和远端保护行为为 not_run。执行前核对 main、PR 基点、分支保护和实际受测提交，再依次取普通开发、普通集成与稳定候选的运行、任务明细、目录和原 ZIP。检查未选组、两个 always 门禁、五原生、断网、实际页大小、完整耐久及独立严格回读。按实际 run 留存 efficiency 观察，缺少任一必需项继续阻断。
- 需要撤回 CI 策略时以 `b4a4f44e` 配套脚本和工作流另起隔离复验，保留 C 和所有历史失败。禁止跨头改签或用绿色作业替代原件。
- W/p0-check/qaplet/out/check-p0-check 的 8a212dce 完整检查保留 1150 项、271 跳过、11 个初始化错误。Windows 可用的 unittest.TestCase.enterContext 在 Ubuntu 22.04 默认 Python 不可用。改用标准库 ExitStack 管理相同替身，不删断言。后续轮次使用新的输出目录，保留 workflow.json、source-snapshot.json 及 native-check 日志。

## 补充验证与固定输入

- `ead743335bf63b86af6b779a8f04bc91640474bb` 的 Ubuntu `make check` 通过，1150 项中 879 通过、271 跳过，墙钟 170.600 秒。W/p0-check/qaplet/out/check-r3/workflow.json SHA-256 为 `73fd5e921e30feaeb2e976152ce20304b54440b1494d75e3ba67532827de4f3f`。D/gates-ead74333 的三类正常与九类缺失、取消、跳过结果均符合预期，只是离线门禁夹具。
- 仍以 `075ecc18` 的上述 SDK 补建短测 Host，Linux 与 Windows 分别实跑 10 次生命周期和 9 次混合并读回。V/linux-short1/groups.json 和 D/win-short1/groups.json 均通过，分别用时 12.271 秒（墙钟）和 5.517 秒（组计时）。各自 SHA-256 为 `cb46069d62582b62f86073276530771b43602988cdb844a021e068b762563de5`、`79fbb35e9551cea2115c9c32b28df483b0173d82d003151a518c5d48b53cf514`。完整耐久仍欠新候选双端证明。
- p0-r3 按两轴意见补齐 RC 原标签路径、原计划事件摘要、非选中历史重名兼容、耐久实际计数、四组 64 KiB 证明及说明。依据用户授权保持 PR 同仓要求，新增路径与既有分支合同相互独立。旧 RC 计划步骤数断言和 Windows 对 POSIX 输入路径的识别均已修复。新的四组合同测试共 60 项通过。
- 数据分支 `codex/ci-p0-arm64-inputs` 独立根提交 `d656f4423fc8db0e676cbac9d3a95d7a84b1860b` 只包含现有锁指定的 20 件补充原件，共 22204234 字节。Ubuntu 签名、原索引、DEB 来源、629 个 Python 成员和 5 个库字节核验通过。D/arm64-data-verified.json 的 SHA-256 为 `1157140b4ae972bc95cd64234112bfac2c3b4f6d5bc2aff5605888a804e3ce07`。原件中的生产路径和历史脚本保持不变。
- D/exports-1.log 记录本地核对助手把合法空夹具当作非空归档拒绝。修正助手后，对 `4ec3f1e3` 原供应实测导出 9 条来宾轨迹、141 条命令，逐件核对文件长度和摘要。D/exports-2/export-check.json 的 SHA-256 为 `68058c462ff28c8b50ec424b4faafe12afe70a1ec06336f726f0a93d28baa06a`。未重跑历史来宾。当前提交须在新的托管运行以本次产品和真实测试合并 SHA 验证。

## 托管验证第一轮

本节记录 2026-12-15 首轮检查点。P0 专用分支及数据提交已推送，两个 PR 均为草稿。既有分支未改动。GitHub 公开分支接口在本次查询返回 main 的 `protected=false`。专用 required checks 接口需要认证，规则接口受限。实际工作流结论不等同于 main 已配置强制保护。

- `0669c52ec4bdd2390a6313a5d05f036f132fdd36` 对 `bdbebc66` 的双轴增量复审通过。Ubuntu 完整检查 1169 项，898 通过、271 跳过。W/p0-check/qaplet/out/check-r5/workflow.json 的 SHA-256 为 `c7b8d9b1f42bc4b86648920020b73660b5545c8300d863c287523490a7cec871`。Windows 额外归档测试拒绝了 11 月缓存的同名模拟件。旧件不动，隔离的同提交快照和 Ubuntu 均复验通过。详见 D/r5-local.json。
- 普通分支 `80718ab60c6e16754255e2400b4ab9b8a83b253d` 只增加模块命名空间身份断言，双轴独立审查通过，Linux 和 Windows 使用上面的 `075ecc18` 供件实跑通过。两次 [P0 push](https://github.com/moorefu/qaplet/actions/runs/49572980763) 和 [夹具 push](https://github.com/moorefu/qaplet/actions/runs/49572981826) 选择 Fast、targeted 和待验 Full，未选扩展。两次 Linux Fast 作业通过，锁缓存均未命中。按该作业首末日志时间相差约 394 秒和 232 秒。此为单个作业观察，不代表工作流墙钟或稳定提速。
- [#6](https://github.com/moorefu/qaplet/pull/6) 对远端 C 的 `4ec3f1e3`，受测 `74d4c710549263bee83e4104358afcd8ef1ab1c6`，[Full](https://github.com/moorefu/qaplet/actions/runs/49573147918) 选中双端耐久。[#7](https://github.com/moorefu/qaplet/pull/7) 对 `0669c52e`，受测 `5dd7e2080e49f6d35c5b4f30119ea96f97ab9e6c`，[Cross](https://github.com/moorefu/qaplet/actions/runs/49573173292) 选择五原生。D/r5-hosted-plans 保存八件原计划 ZIP 核验结果及离线复算。四对 M0/M3 计划均相符，两份真实合并对象的有序父提交与计划事件一致。
- [#6 编译前失败](https://github.com/moorefu/qaplet/actions/runs/49573147918/job/152644012777) 和 [#7 编译前失败](https://github.com/moorefu/qaplet/actions/runs/49573173292/job/152644197500) 均为复制锁的本地授权正例继承了真实 PR 身份。缺少 SDK 和探针归档是下游结果。Ubuntu 带 PR 事件复现，隔离该测试的临时环境后分别用 PR 和 push 情境复测，均为 17 项中 15 通过、2 跳过。保留显式拒绝 PR、缺少授权分支及错误身份的断言，不改变生产校验及 C 锁。

### 首次远端失败与修正

- 两个 push 都通过了 Linux 的定向作业，Windows 定向的 lifecycle 与 package-cache-files 均失败。M3 最终门禁报告 `M3 job targeted must be success`，M0 build 拒绝缺少成功的同计划 M3。两次 push 均跳过了双端扩展。D/r5-push-gates 保存六个门禁与计时归档的核验结果。以两份原 API 快照分别复算，工作流观测跨度为 1250、1340 秒，执行累计 2256、2278 秒，排队累计 21、22 秒。统计时末尾观察作业尚未结束，不代表结算账单。
- [Windows 定向记录](https://github.com/moorefu/qaplet/actions/runs/49572980763/job/152650702125)中，10 次生命周期进程约 2.17 秒就正常退出。PowerShell 采样时该 PID 已结束。提高 Windows 定向工作量到 100 次生命周期、30 次混合。使用 `075ecc18` 供件本地验证约 18.51 秒，分别取得 11、4 条原生采样，严格回读通过。此结果仅为灵敏度检查。
- 同一记录中签名 Node 在两条权限用例的首次拒绝检查失败，未产生恢复标记。两份 PR 的 Windows 原生作业均通过。本地独立运行正常，未确认 shell 是唯一成因。定向入口改用和原生作业一致的默认 shell，保留真实拒绝、恢复标记及签名 Oracle 合同。须以新运行复验。
- 两份 PR 的 macOS ARM64 原生作业 [#6](https://github.com/moorefu/qaplet/actions/runs/49573147918/job/152651878333) 与 [#7](https://github.com/moorefu/qaplet/actions/runs/49573173292/job/152653883789) 在未提供执行步骤的情况下被取消。保持原 runner 和五平台要求，不能从其它 run 或 attempt 借用。两个 push 和 #6 的 Foundation 亦出现临时锁环境继承问题。均保留为失败，`eeb27e94` 的本地修复已经通过双轴复审及 Ubuntu 1169 项回归（271 跳过）。

### R7 开发通过与 PR 身份复验

- 早先的 [#6 Full](https://github.com/moorefu/qaplet/actions/runs/49573147918) 仍失败。D/r5-full-gates 保存两道拒绝和耐久原件。对照同次 lane、verified 和 run，Linux / Windows 各 10000 mixed，Soak 各 2400 次、3601303 / 3600405 毫秒。不能补给其它提交。效率快照跨度 5845 秒、累计执行 18059 秒、排队 53 秒。[#7 Cross](https://github.com/moorefu/qaplet/actions/runs/49573173292) 同样失败。
- R7 [主候选](https://github.com/moorefu/qaplet/actions/runs/49582586768) `099b9e8f343829ff005ac20e17515ec9d4a4c9a9` 和[模块断言](https://github.com/moorefu/qaplet/actions/runs/49582586218) `f7e6b5b2141491aa9c3e673627d73fa1b15edd93` 两次冷输入 push 的 Linux Fast 作业为 170 / 180 秒。M3 的 Linux 与 Windows 定向日志每端均有九组 40 条通道通过。两次都保留独立 Fast 与 M3 供件，没有双端扩展。两对门禁通过且仍欠 full-qualification。快照跨度 1241 / 1245 秒，累计执行 2035 / 2042 秒、排队 23 / 22 秒。样本仅两次，观察作业尚未结束时采集，不能推断稳定提速或账单。
- D/r7-hosted-plans 离线核实三对计划与合并双亲。D/r7-push-gates 与 D/r7-replay-push 复现四道门禁并拒绝 24 个负例。D/r7-targeted-logs.json 保留实际通道日志。连接器下载 Windows 大归档超时，未另行离线重验其中的全部原件。D/r7-local.json 记录 Ubuntu 回归 1169 项，271 跳过。
- [#8 Cross](https://github.com/moorefu/qaplet/actions/runs/49582650143) 受测 `1978cc9b006f8c15fe7be9af9ab8bf7097352c20`。快照跨度 4096 秒、执行 10462 秒、排队 1001 秒。GitHub 报告 macOS ARM64 容量不足，M0 未领到该作业，启动和 SDK 矩阵各四端通过。M3 五原生作业通过，但严格回读在身份处拒绝。D/r7-cross-a1 复现两道拒绝。D/r7-pr-readback 中的原事件明确给出空的 merge_commit_sha。GitHub 只读 Git ref 原响应 D/pr8-merge-ref.json、检出日志及真实 Git 双亲均与受测提交一致。新路径仅在空值时要求此附加原件，详见 [CI 入口](../development/ci.md#fast--cross--full)。本地身份复验不能替代托管回读。保留原失败，在新候选上执行完整验证。

### R11 执行与 64 KiB 诊断

- 主候选 `ba5e556f8f25e7faf9c3f223aebefe650f50859d`，模块夹具 `4b989380b3f6b2489ddd044b496c48b38da693dd`。Ubuntu 检查 1174 项，903 通过、271 跳过，见 D/r11-local.json。R8–R10 的双轴发现促成分开核验事件与 ref、拒绝嵌套混用及独立测试负例。四轮审查原文见 D/reviews-r8.json 至 D/reviews-r11.json。R11 通过双轴审查。
- [候选 push](https://github.com/moorefu/qaplet/actions/runs/49603236460) 与[夹具 push](https://github.com/moorefu/qaplet/actions/runs/49603236409) 的冷输入 Fast 作业为 118 / 137 秒。终态 Job 跨度 1240 / 1177 秒，累计执行 1967 / 1946 秒、排队 30 / 40 秒。主候选创建到更新为 1241 秒。夹具只取得终态 Job 和运行中 API 快照。详见 D/terminal-49603236460-a1-metrics.json 和 D/terminal-49603236409-a1-metrics.json。均保留独立构建、两端各 40 条定向通道、未启动双端长测，均欠 Full。D/r11-replay-push 精确复现四份收据并拒绝 24 个负例。
- D/r11-fast 核实候选 Fast 的 ZIP 及 159 个通过的运行时用例。Ubuntu 22.04 与托管 24.04 的 30 项公开 C 系统输入不同或缺失，`ci_evidence.reuse` 拒绝本地复用。D/r11-fast/reuse-diagnosis.json 留存逐项差异，未修改原件。
- [#9 Cross](https://github.com/moorefu/qaplet/actions/runs/49603294625) 受测 `e83fd3851fb4b3b85664767fc5b10f4a6e385372`。首次执行 M0 和 M3 的 macOS ARM64 未取得运行器。第 2 次仅重验 M0 缺失项及其下游，仍因容量不足取消。D/r11-cross-a1、D/r11-cross-a2 保留两次拒绝。第 3 次从 M3 计划重启全部所选 M3，D/r11-cross-plan-a3 的计划 ID 与首次相同。此检查点尚待最终回读。
- [#10 Full](https://github.com/moorefu/qaplet/actions/runs/49608249312) 的 `61dc6ec2b1f6ae409fbbb399dcd6389849bf4559` 与主候选具有相同的 Git 树。D/r11-full-core/offline-1 以原 Core 读取器复验 13 件内层 ZIP、235 项、六个启动目标及 762 条证据索引，Core 通过。另有五个 SDK 原生目标和断网重建完成。M3 五原生作业及双端耐久均通过。D/r11-full-endurance 核实两端各 10000 mixed、浸泡各 2400 次，Linux 3601248 ms、Windows 3600392 ms。
- [Full 严格回读](https://github.com/moorefu/qaplet/actions/runs/49608249312/job/152844952386) 成功补取 ref 并进入实际 64 KiB 执行。D/r11-pr-replay 保留九份导出清单和首次阻断。Ubuntu 24.04 安装的 QEMU 8.2.2 与 `guests/arm64.lock.json` 的 6.2.0 不符，首个来宾未启动。M3 和 build 均拒绝，D/r11-full-a1 可复现。Full 快照跨度 6311 秒，累计执行 23954 秒，排队 700 秒。后续仅扩展 PR 回读改用通过 M0 补测的 Ubuntu 22.04 和相同安装命令，保留锁及运行时版本检查。D/r11-local-qemu1、D/r11-local-qemu2 按 #10 清单核对本地输入摘要后诊断，含历史供件的等字节文件。不得转为托管成绩。
