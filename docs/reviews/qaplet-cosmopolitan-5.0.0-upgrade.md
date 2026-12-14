# Cosmopolitan 5.0.0 候选与 A/B/C 对照

> 2026-12-14 修订后本记录归档。5.0.0 保留在 `ef3c04ee`，下文的当前输入链接均按该提交解读。正式目标已改为 [5.1.0](qaplet-cosmopolitan-5.1.0-upgrade.md)。不再为 5.0.0 安排晋级。

2026-12-14。当前状态为 **B6 / selected_pending_validation**，`release_ready=false`。本记录的路径以仓库根或本机证据根 `out/m31/` 为准。未取得五原生和正式严格判定，禁止晋级。[两轴复审](qaplet-m31-candidate-review.md)记录静态问题。C 仅完成[上游及补丁调查](qaplet-quickjs-upgrade-1cbb32a0.md)。

## 重新确认 A

本次查远端 main 为 `998e8a41c17e286e1b8e30e299a053a33f608087`。[PR #5](https://github.com/moorefu/qaplet/pull/5) 在 2026-12-04 合入，最终 head `b02733b3d149bde215d8c9ae1f08e1abbb863ea6` 的树与合入树一致。核对 [M3](https://github.com/moorefu/qaplet/actions/runs/47351987421)、[同 head Full](https://github.com/moorefu/qaplet/actions/runs/47351987493)、[PR Full](https://github.com/moorefu/qaplet/actions/runs/47351997785) 和 [main push Full](https://github.com/moorefu/qaplet/actions/runs/47367700968)。任务书的 [49142650495](https://github.com/moorefu/qaplet/actions/runs/49142650495) 也显示 Full 成功，合入事件按对应的 push 记录归档。

`out/main-pr5/pr5-m3-acceptance-b02733b3.json` 的 formal_m3 为 pass，发布未就绪。本轮核对其引用的 10 份原件记录及 `final-m3-provider.json` 关联的 16 个 ZIP，重算 4,118,397,005 字节的长度及摘要，见 `a-originals.json`。历史成绩为五原生共 2,132 项，两条登记差异均是 20-unsettled-custom 在 Linux/Windows 的 stderr。各目标 1,000 次生命周期和 100 次混合资源，历史 M0 Full、两轴审查、64 KiB、Linux/Windows 万次混合和一小时长测按原件的连续性范围读取。此次复核没有重新签发 A 的结论。

## 固定输入和差异

| 项目 | A | B 各候选 |
| --- | --- | --- |
| 来源 | jart/cosmopolitan [Actions 41169443573](https://github.com/jart/cosmopolitan/actions/runs/41169443573)，artifact 13031425078 | [Release 477384805](https://github.com/jart/cosmopolitan/releases/tag/5.0.0)，[asset 862763877](https://github.com/jart/cosmopolitan/releases/download/5.0.0/cosmocc-5.0.0.zip) |
| 上游观测 | workflow HEAD `aefad27c09ffda64c6ac64bd69f758e9f9c7b91d` | tag 5.0.0 → `a520dc7b7eab5cda8fbd7eb6245d66cf59005b13` |
| ZIP 字节 | 419,652,152 | 440,852,161 |
| SHA-256 | `f2f984d3a9790674fc0da11c1c00a32d4fe3f8dafde99af74b0c6dc24a2a16cf` | `a452a98100902479a8f36eda9c2b5f99556784127799609b01bb4cffc345efe0` |
| 文件及链接 | 3,043，其中 208 个链接 | 3,084，其中 208 个链接 |
| x64 / ARM64 GCC | 14.1.0 | 16.2.0 |
| 双架构 ld.bfd、as | 2.42 | 2.47.20260726 |
| clang-format | 19.1.0-rc3 | 23.1.7 |

下载页直连重置或超时后，使用同一 GitHub 固定 asset API、Accept application/octet-stream，HTTP 200。核对 tag ref、tag commit、Release 和 asset 元数据。Windows Get-FileHash 和 Ubuntu 分别复算，二次物化核对 ZIP。原始[回执](../../toolchains/cosmocc.acquisition.json)、[内容清单](../../toolchains/cosmocc.lock.json)和 `select-release.json` 保留身份。ZIP 包含 3,237 个成员，展开 1,440,117,243 字节。检查路径、类型、目标、重复项和 executable 模式。DrvFS 无 metadata 时使用 ZIP 模式校验，文件只读，挂载点不能独立强制目录只读和非执行位。两套原件均保存在 `.cache/toolchains/cosmocc/<SHA-256>/archive.zip`。本地只读缓存不满足长期镜像。上游 immutable 为 false，没有独立签名或完整 libc 源码证明。远程保留仍需授权的不可变存储位置、写入和独立取回核验。

[两个上游提交的实际差异](https://github.com/jart/cosmopolitan/compare/aefad27c09ffda64c6ac64bd69f758e9f9c7b91d...a520dc7b7eab5cda8fbd7eb6245d66cf59005b13)为四项。6d26dd25 增加 Windows/NetBSD fexecve，adc7a323 是 DSP 工具，fdb86891 修订 XNU 测试，a520dc7b 发布并更新工具链。4.0.2 以来的 Windows 路径、errno、分配和文件锁改进无法整体归入 A→B。实物清单新增 53、删除 12、同路径变更 206。两架构 libcosmo.a、apelink、assimilate、tlscc 有变化。elf2pe 新增。归档未提供可实测的 Clang C 前端，LLVM 23 只由发行说明及配套工具佐证。四项辅助工具不支持通用 --version，保留退出码和文件哈希。帮助输出可读 assimilate v1.6、elf2pe v0.1。原件见 `versions-f2f984d3/` 和 `versions-a452a981/`。

两个 ELF loader、x64 Mach-O 和 ape-m1.c 字节不变。独立 helper 源仍固定 aefad27c，更新 provider 原件绑定。对比未发现 tool/build/apelink.c 上游实现等价的 PT_LOAD 对齐保留。原 0001 overlay 继续生效，检查各段最大对齐及偏移同余，在两个 ARM64 页配置运行。Zig 构建 Mac ARM64 helper 通过，待 Mac 主机验证。线程局部存储行为由独立 pthread 探针验证，网络 TLS 后端、协议、HACL* 仍归 M4 调查。

保留 `official-assimilate-linux-x86_64-v1` 视图，SDK 仍使用 -Os、-fwrapv、-D_GNU_SOURCE 和锁定的 CONFIG_VERSION，B 驱动使用 gnu17。三次 SDK 构建各有 25 条生成的 JS 头文件 trigraph 告警。外部耐久 Host 在 sdk_node_endurance.c:1089 还有 signed/unsigned 计数比较告警。未放宽诊断、预算或超时。

## 供应身份

所有产品均由 Ubuntu 22.04 / WSL2 x86_64、4 KiB 页供应。A 与 B 的 QuickJS 为 `2833510432045f72915919cef680ba59e5153b16`、原 15 项补丁。Node v24.21.0、npm 和应用输入未换。B1 先验证基本供应，B2 加入受控断网、guest 和 helper 证据路径后单独冻结。后来增加的独立探针与测试不改已冻结的 B2 SDK。每份报告以自己的 source 和 recipe 为准。

| 标识 | 提交 | input_id | SDK ZIP SHA-256 |
| --- | --- | --- | --- |
| A | 998e8a41 | `a8e91c45d818d294b96cabfd852ea43814a233de9606a6ecb4bb33ab8566f8ef` | `20da06c769d407e63919c554e5e5d3cfd15ee2977b716365dfadb1f6191ca71a` |
| B1 | 8bdac72d | `176b22900294c66de07ed51148a17d83b169a4224afb605476307c2af4b641f6` | `83c9997963d7cadd3829fed33c90f84887e34de6b0453df4d492ebf2c27430db` |
| B2 | 7f70411e | `40fca659802b2f924decaadbce23310240a13bb3b2591264c90a40b5bcde65e3` | `69efaee6cb064a7c26000a0da23371509aaa75fd6480d47f0aa990fb015a2ac3` |
| B3 | e060c1c1 | `5b5f36d75a9cfdb5de9a4ff7ee372997793a02a8690a2a5b8b308936eabfa0ee` | `1823ca9f4b720c3b074edbb6ed0cf42a71a62205cb0153f1ababcd8c8d86f3fe` |
| B4 | 88539679 | `9d69df3b6a9b241031ad47bbd10f182b829541f6bb28ffa71b19e452c6881e78` | `a52861ca8b571112f61c934a527f98edd1d778a905236123803df603a63534c0` |
| B5 | 78978db6 | `34a5bec2408011704227f1ee41b90090f3ea113ad63f550f57bb6fd4ddd5d9ea` | `14c3195541fbed9d4bdca3c055507d2467b51c337e19b45d3e203b67d26a38c1` |

`sdk-a/`、`sdk-b1/`、`sdk-b2/` 分别保留冻结的 source、sdk-build.json、workflow.json 和 artifacts。B1/B2 的 958 个 ZIP 成员中 16 项变化，涉及命令日志、map、manifest 和 Host。Host 两个架构文件各有 1 字节差异，嵌入路径从 sdk-b1 变为 sdk-b2。Host APE 差 30 字节，含打包分隔符。静态库、两示例和 CLI 一致。未主张 SDK ZIP 跨路径可复现。

## B6 配方

归档补记。修订前已启动的 `ef3c04ee` 供应耗时 365.959 秒，ZIP 31,592,423 字节，摘要 `80b9bab3624580ba77b7d390f92dfdc2d8e4b433b38f14ef4a0a257ba75102b8`。Linux Fast 241、Windows 239 加一项符号链接 blocked、64 KiB 全系统客体 SDK 241、包外 112。两端 Commander 和 Clack 已运行。Linux Oracle 首轮 fs 组观测不可用，独立复跑六项匹配。Windows 34 组与 Linux 35 组按各自原始报告保留。断网双建通过。

此前在跑的 Linux 与 Windows 各 1,000 轮生命周期、100 及 10,000 轮混合、一小时长测均由原输入验证器回读通过。两端万轮分别为 961,676 和 1,288,809 ms，长测为 3,601,245 和 3,600,379 ms。跨越锁切换的自动回读拒绝冲突，原件改用对应的 `sdk-b6/source/scripts/sdk_node_endurance.py` 回读，另存 `verified-b6.json`。B5 两份历史长测亦使用各自冻结脚本回读。以上均不计入 5.1.0。

首次提交 `toolchains/m31-5.0.0-b6.lock.json` 的源码为当前受控供应源。锁 SHA-256 为 `036a566189d7b2d6e3176e972ab0b349fd5cf2fbe4f661390178ffd0da06a2c0`，input_id 为 `cf6f8b90a0ce160534fec73d51fd5b9edb6a0c9f07b2d75d68e6c50b15b5186c`。与 B5 的统一锁差异仅在工具链 CLI 的配方身份。其他输入和运行合同不变。

选型回执默认分离，普通验证拒绝覆盖旧选型。实际选型、缺件及覆盖尝试后摘要仍相同，见 `stage-b6/out/before.sha256` 和 `retry.stderr`。独立页探针对生产报告和来宾报告各读取一次原始字节并计算身份。直接清单及合并清单引用都必须同时包含路径、长度及摘要。对 B5 原始合并记录回读时拒绝两层缺摘要和替换文件的副本，见 `pages-b5/unbound-manifests.json`。暂存阶段针对性合同 57 项中 55 通过，2 项跳过。

## B5 受控候选

以首次提交 `toolchains/m31-5.0.0-b5.lock.json` 的代码为供应源。锁 SHA-256 为 `d9ef64ddd476c0f0443be1c9c8c8912457013e6853812c19de7ff5aa75fd8b3a`，input_id 为 `34a5bec2408011704227f1ee41b90090f3ea113ad63f550f57bb6fd4ddd5d9ea`。普通消费拒绝见 `b5-normal-refusal.json`。前序受控运行按各自身份保留。

此次修订覆盖三个证据问题。选型报告和组件清单均排他写入，使用真实原件重试后两份文件摘要不变，见 `stage-b5/out/selection/`。Oracle 拒绝重复组，在准备阶段即标识受控范围。64 KiB 比对直接或合并清单中的原始导出、输入锁、生产报告和消费范围。加载器统一复用用途解析。

`sdk-b5/` 供应 358.942 秒，ZIP 31,592,492 字节。Linux Fast 241/241，Windows 239 通过、1 项可选符号链接 blocked。Linux 与 Windows 的全部适用 Oracle 组分别为 35 和 34，直接匹配 328 和 326 项，登记差异 3 和 2 项。两端共有的差异是 20-unsettled-custom、22-stream-identity，Linux 另有 29-guest-promise-constructor-and-file-close。这里记录采集器的原始分类，未用来改写正式汇总或历史结论。`b5-contracts.log` 251 项中 230 通过、21 项跳过。

同一 B5 断网原件在 Ubuntu、Windows、ARM64 4 KiB 和 64 KiB 来宾均通过 17 项启动，分别实测 20、21、20、20 项原生 I/O。`io-b5/merged-65536.json` 还合并了独立三条页探针命令，`pages-b5/verified.json` 回读 12 项深度断言。

## B4 配方与验收范围

B4 锁文件 SHA-256 为 `af2c5e7dfe3b7423925ff1c3d6cec3a1f7afb4c10098b9ffca99746177bfd0b6`。`offline-b4/run.json` 的 Core 双构建通过，六个二进制文件相同，损坏和缺件被拒绝，缓存前后清单一致。

1. Release 物化在临时目录冻结及校验后原子发布。重用缓存时照常逐项验证。归入 Loader / Environment 的一次失败保存在 `stage-b4/out/materialize/`。从另一目录调用工具时，相对缓存路径被版本查询子进程按源码根解释。现已按调用目录固定，使用同一相对路径和本地原始 ZIP 重新物化。见 `stage-b4/out/materialize2/`，与锁中组件清单字节一致。注入冻结或检查异常都不会留下新正式目录。
2. 将 verify 依赖的 workflow_support 纳入统一配方，断网盘点复用同一配方清单。普通 Commander、Clack 及其 C 消费者逐项校验统一输入和范围。耐久生产报告保留实际文件系统权限观测。
3. 独立 64 KiB 回读复用 Core 的原始传输、日志、内核、时钟及清理检查。另核对实际 init、执行清单、BusyBox、loader、APE 和三条命令，拒绝重复用例和换包。区分 30 秒普通探针与已有的 SDK 专项看门狗。实测不外推原生硬件覆盖。
4. 复用原生矩阵的 Oracle 采集、适用性、补充用例和预算。受控模式使用冻结 workflow、SDK 生产报告和 ZIP，单独标识采集程序和范围。禁止送入正式 CI 和回读。详见[输入说明](../development/input-lock.md)。

`b4-contracts.log` 248 项中通过 227 项、跳过 21 项。`sdk-b4/` 供应 393.746 秒，ZIP 31,592,226 字节，Linux Fast 241/241。两端生命周期各 1,000 次、混合各 100 次，退出、强终止、流和同步文件四组 Oracle 按现有策略通过。独立 ARM64 64 KiB 的 12 项断言在 `pages-b4/verified.json`。回读该原件时，另用 B3 生产报告代入的负例见 `pages-b4/replay-probe-negatives.json`。

## B3 修订与定向验证

`e060c1c1` 收紧 Release 候选输出、失败地址报告、受控应用及耐久 Host 的 loader 选择和 64 KiB helper 来源核对。提交时固定 B3 锁，后续补充的矩阵采集程序另按 index 中的 driver 身份追溯。原锁和已验证的 B2 不变。

- `checked-b3/` 使用同一 ZIP 重新生成完整工具链清单，SHA-256 仍为 `74f146e6fe374079c7d6546a9456249eb861e3d3b578fcd9c21bf28f583c9fdc`。普通解析在 `b3-normal-refusal.json` 拒绝候选。能力声明检查通过。
- `sdk-b3/` 供应 390.304 秒，ZIP 31,592,324 字节。CLI 及两架构 libqaplet.a 与 B2 各自逐字节相同。Linux Fast 241/241。候选矩阵的定向试验包括 Linux Process、两端 Child Process 和 Path/URL，均通过。未以此签发整个平台的矩阵成绩。
- 同一组 Hello、QuickJS eval APE 在 Ubuntu、Windows 及 ARM64 64 KiB 全系统来宾各有 17 项通过。候选 loader 导出接受原件，拒绝损坏副本。`pages-b3/` 另有 12 项实测及 `replay-probe-negatives.json`，后者是修订后的回读逻辑对 B3 原始输入的单独试验。换命令、重复用例、内嵌输出变化、文件摘要变化及修改超时均拒绝。
- `offline-b3/run.json` 两次断网构建的 6 个二进制交付文件逐字节相同，缺件或损坏输入在执行工具前被拒绝，缓存前后清单一致。

## A 与 B2 的实测范围

| 指标 | A 已验对照 | B2 受控验证 | C |
| --- | --- | --- | --- |
| 工具链 / QuickJS / 补丁 | Nightly / 28335104 / 15 | 5.0.0 / 28335104 / 15 | 5.0.0 / 1cbb32a0 / pending |
| CLI APE SHA-256 | `855eacf4a7c48d96562eed123d1e14b30fed3e19aa0192cf46124dc7161db957` | `f2f1908e3e1d7762497f21f6fe1756005849ca09277516506bc28f0d36aebf12` | not_run |
| CLI / SDK ZIP 字节 | 5,907,504 / 31,500,834 | 5,907,890 / 31,592,140 | not_run |
| SDK 构建秒数 | 323.216 | 352.384 | not_run |
| SDK ABI | 1 | 1，公开头 72,309 字节相同。两架构各 404 个 qaplet_ 外部定义符号与 A 同名 | not_run |
| Linux Fast | 重测 241/241 | 241/241，包外 C 112/112 | not_run |
| Windows x64 | EOF 管道重测 239 pass，1 blocked | 239 pass，1 可选符号链接 blocked | not_run |
| macOS x64 / ARM64、Linux ARM64 原生 | 历史 pass | blocked，缺少原生 runner | not_run |
| ARM64 来宾 | 历史 64 KiB pass | 4 KiB 和 64 KiB 各 17 项启动、20 项 I/O。64 KiB 另有 SDK 241 项、独立 C 12 项通过 | not_run |
| Node Oracle | 历史验收含两条差异 | Linux / Windows 各 20 组 182 个 match，定向范围 | not_run |
| Commander / Clack | 历史验收，Linux Commander 重测 12 项 | Commander 各 12，Clack CLI 9 / 8，SDK 各 12，Windows SIGTERM 不适用 | not_run |
| 生命周期 | 历史五端，Linux 重测 1,000 | Linux / Windows 各 1,000，另各 100 混合通过 | not_run |
| 万次混合及一小时 OPEN | 历史 pass | Linux 和 Windows 各 10,000 次和一小时 OPEN 通过 | not_run |
| 断网双构建 | 历史 Full | Core 受控 16/16，6 个二进制文件和两个 helper 一致 | not_run |
| 严格证据及审查 | 历史 M3 pass | 正式门禁 blocked | blocked |

B2 的 `ape-b2/` 核对断网第一份产物在 Windows 和两个实际 ARM64 客体的 17 项。Ubuntu 生产时执行相同用例。Hello 754,555 字节，SHA-256 `41746611ddeca2c869282dce75cd08023f5139c3eb6c00653ca73491fc933ddf`。QuickJS eval 2,277,757 字节，SHA-256 `c958f8a849a570a1df9b6545c76b363d86faafb1004a654356ec7ec73f401a66`。独立 `io-b2/` 为 Linux x64 20 项、Windows 21 项及客体结果。覆盖套接字、管道、TTY、进程和清理。`pages-b2/verified.json` 包括错架构拒绝以外的 12 项深度断言。客体 SDK 见 `sdk-b2/guest/import.json`，已校验原始日志、限时、内核 6.8.0-147-generic-64k、smaps 64 KiB 及前后文件哈希。TCG 全系统模拟仅证明实际内核执行，不计原生硬件覆盖。

`offline-b2/run.json` 在隔离网络命名空间内降权执行。独立构建目录分别产生 Hello、QuickJS eval 及其 ELF 文件。6 个交付文件和 loader、packer 逐字节一致，14 个缺件或损坏输入在执行供应工具前拒绝，21,221 个缓存文件的前后清单一致。Zig 单独构建加载器，SDK 分发 ZIP 和运行时长测没有计入 Core 双构建的相同性结论。

## 失败与复测

- B2 一小时 OPEN 分别运行 3,602.170 和 3,600.368 秒，每端 120 轮。Linux 基准 6 个描述符和 1 个线程，Windows 基准 147 个句柄和 7 个线程。B4 驱动拒绝这两份原件，原因为统一输入不同。使用 `bb31ad30` 的 B2 驱动快照和 `7f70411e` 的 SDK 供应重新验证，见 `sdk-b2/endurance-{linux,win}-soak-3600/verified-b2.json`。这些是 B2 的受控结果。

- B2 在 Linux / Windows 的生命周期千次耗时 88.852 / 111.309 秒，混合百次耗时 10.065 / 13.673 秒，万次耗时 949.519 / 1,256.532 秒，单次范围 87–138 / 120–449 ms。万次记录在 `sdk-b2/endurance-{linux,win}-mixed-10000/verified.json`。加载器改动后，两端使用 B2 实物复测 Commander 和 Clack 通过。
- Evidence / Aggregation。接入锁定客体缓存后，`stage-b4/out/guest.log` 复现受控传输夹具把两个 SDK 命令都写成 12.00–12.10 秒，且与实际清单顺序不同。仅修正合成日志生成顺序和时钟，新增重叠负例，保留超期 101 厘秒的原拒绝断言。`guest-retest.log` 40 项中通过 22 项、跳过 18 项。这些测试不计来宾执行成绩。

- B1 的 Windows 默认命令在 node-file 路径出现 UNSUPPORTED。冻结源码去除工作区 12 处换行差异后仍可复现。对照 `sdk-b1/windows-node-replay.json`，A、B1 各三种标准输入、每种 25 次，NUL 均失败，管道均通过。保留原 windows.json、windows-frozen.json 和 EOF 管道复跑报告。B2 的 windows-frozen-pipe.json 也使用显式 EOF，未改产品。文件符号链接缺失独立计 blocked。
- B1 首次 exceptions 调用缺少现有矩阵要求的 `--`，四个 INVALID_ARGUMENT。修正调用后发生一次进程后代观测不可用，再次同设置通过。B2 Linux CJS 首轮也有 descendant_observation_unavailable，保留 5 项 not_run，`retry-1-linux-x64/` 复跑 5 项 match，无重复计数。未调超时。
- 工具合同曾在测试输入阶段被 selected 提前拒绝。仅对需要构造候选的夹具显式选取范围，保留原损坏输入和拒绝断言。B2 工具 44 项通过，耐久与 CI 80 项通过、3 项跳过，来宾与断网 31 项通过、39 项跳过，原生 I/O 工具 5 项通过、11 项跳过。跳过的历史原件或特定环境用例不计通过，实际运行另列。

## 相同程序的性能观察

`python3 tests/fixtures/dependency-upgrade/compare.py out/m31/sdk-a out/m31/sdk-b2 --cold-executables --report out/m31/ab-b2.json`。新运行应改用新报告路径。交错顺序，每组 8 个样本，以下为中位数。后台有并行验证和长测。仅对临时副本执行文件级 fadvise，先确认所有页驻留再确认启动前 loader 3 页、CLI 1,443 页均不驻留。Windows 底层缓存、路径差异和并行负载均未控制。启动含 21*2 求值和退出。构建使用已物化输入，新输出目录，冷构建 not_run。

| 指标 | A | B2 | C |
| --- | ---: | ---: | --- |
| Linux 可执行页冷启动 ms | 9.940 | 9.458 | not_run |
| 常用路径热启动 ms | 12.060 | 10.946 | not_run |
| 空闲 RSS KiB / CPU 采样 | 1,976 / 0% | 1,980 / 0% | not_run |
| Node 模式工作负载进程 ms | 188.751 | 184.064 | not_run |
| 百万次算术 ms | 26.100 | 23.688 | not_run |
| 分批分配和丢弃 10 万对象 ms | 13.936 | 13.501 | not_run |
| Map/Set 3 万项 ms | 13.427 | 12.908 | not_run |
| 2,000 个 Buffer 和 TypedArray ms | 2.341 | 2.361 | not_run |
| 1,000 次串行 setImmediate ms | 5.787 | 5.905 | not_run |
| 12 次串行 1 ms timer 总耗时 ms | 12.924 | 12.913 | not_run |

CPU 为进程等待计时器时约 0.9 秒的时钟 tick 差，零仅表示该窗口未观察到增量。对象测试未强制 GC。A/B2 都通过 #638 的 100 次遍历及双游标断言。B1 的初次 `ab-warm.json` 是低分辨率旧夹具，SDK 384.298 秒、31,592,309 字节，CLI 与 B2 相同。以上差异不足以给出总体提速结论。

## 复现、后续和回滚

见[统一输入](../development/input-lock.md)。本轮使用已有 SDK、startup、native_io、pages64k、arm64_guest、sdk_guest、offline_integrity、node_oracle、Commander、Clack 和 sdk_node_endurance 入口。受控长测的 build 使用已冻结的 workflow.json 作为 --handoff，绑定 sdk-build.json 和分发 ZIP。run 和 verify-run 都显式要求 --controlled-probe，Windows 回读可将原 WSL 路径映射到同一仓库。不能由此进入 verify-local-full。

A 回滚使用 `998e8a41` 的完整检出以及原 SHA 缓存。历史清单在 `toolchains/history/m3-998e8a41-*`，原 helper 绑定也按该提交还原。B1、B2 分别以 `8bdac72d`、`7f70411e` 的完整源树和锁重建。禁止混用旧产物或覆盖原件。M2 独立欠项、M8 的 24 小时门禁与镜像保持未关闭。

U04 还需要可消费同字节的五原生环境、完整适用 M0–M3、严格判定和独立审查。普通 Full 及 M3 封存拒绝 selected。保留该拒绝，先完成独立候选验证，不能提前 pin 或把旧证据套到新锁。C 的构建、验收与性能对比均等待 U04。
