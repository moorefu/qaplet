# Cosmopolitan 5.1.0 候选与 A/B/C 对照

2026-12-14，分支 `codex/m3.1-cosmocc-5.1.0`。**U04 阻塞，B2 为 selected_pending_validation，release_ready=false**。目前已验基线仍为 A。B 保留 QuickJS `2833510432045f72915919cef680ba59e5153b16` 和全部 15 个补丁。C 固定目标为 `1cbb32a0b5d235b04cfffb55889958b4ea147fed`，只完成 [U05 静态调查](qaplet-quickjs-upgrade-1cbb32a0.md)。M4–M8 的新开发基线等待两次独立验收。

本记录引用的本地证据根为 `out/m31-5.1.0/`。A 的复核和 [5.0.0 历史记录](qaplet-cosmopolitan-5.0.0-upgrade.md)位于 `out/m31/`，各有独立锁、提交和报告。5.0.0 已停止晋级，只在诊断具体差异时使用其原件。参见[计划](../plans/qaplet-m3-dependency-upgrade-plan.md)和[受控入口](../development/input-lock.md)。

本页记录至 [B2](#b2-复核修订与回滚)。后续见 [B4 完整验收](qaplet-m31-full-validation.md)。以下先记录首轮受控构建，用于解释工具适配、已观察的失败和修订原因。

## 来源、权限和派生视图

从 [jart/cosmopolitan 5.1.0](https://github.com/jart/cosmopolitan/releases/tag/5.1.0) 的固定 GitHub asset API 获取原始 [cosmocc-5.1.0.zip](https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip)。核对 tag commit `5b3bdaa2f56e1d9e12ad4790ce4fd987173369d3`，Release `481086811`，asset `877709509`。实测 443,714,885 字节，SHA-256 `cae69b5f44f1252082c8a7800c7b525dc9770ce53be2759e05b24f9c88338f17`。PowerShell、Python 和 Ubuntu 物化结果一致。未用镜像。Release 的 immutable 为 false，独立签名与整套 libc 源码映射均未证明。

- [原始回执](../../toolchains/cosmocc.acquisition.json)、[组件锁](../../toolchains/cosmocc.lock.json)、[B1 锁](../../toolchains/m31-5.1.0-b1.lock.json) 及 `select-release-modes.json` 绑定 3,229 个 ZIP 成员，展开 1,427,592,454 字节。组件为 2,838 个普通文件和 240 个符号链接。全量核对路径、类型、链接、内容、长度和执行位。相对 A 同路径变更 286，新增 64，删除 29。相对 5.0.0 变更 182，新增 13，删除 19，含 21 个已变化的 include 条目。逐项见 `component-comparison.json`。
- 首次选型 `select-release.json` 拒绝两个不可执行的 GCC。原 ZIP 有 44 个工具标成 0644。仅为批准的长度及 SHA-256 应用具名清单 `cosmocc-5.1.0-tools-v1`。POSIX 落盘恢复，DrvFS 无元数据时按原 ZIP 和该配方计算。拒绝扩大、缩小、重复名单及擅改链接。DrvFS 能检查文件只读，不能独立强制目录只读和每个非执行位。原始归档未改写。
- Ubuntu 派生 Linux ELF 视图含 64 个经原始完整内容重算的可执行文件、14 个复制工具与 7 个内部链接。5.1.0 缺少原来使用的 bin 目录下的 ld 和 ARM64 readelf 名称。两套 GCC 实测选择各自归档内的 `libexec/gcc/<target>/16.2.0/ld.bfd`，指向同目录的 GNU ld。归档的 readelf 能检查两种架构。见 `prepare.json`、`tool-versions.log` 和 `binutils.log`。
- GCC 由 14.1.0 升至 16.2.0。Clang C 前端及 clang-format 实测 23.1.7。双架构 GNU as、ld、ar、nm、objcopy 和 readelf 实测 2.47.20260726。assimilate 1.6、elf2pe 0.1。tlscc、fixupobj 和 apelink 以文件 SHA-256 及帮助输出识别。normalize.inc 中版本为 5.1.0。A/B 的 SDK 编译日志各有 25 条既有 trigraph 警告。
- SDK 供应为 `9b2f4a9bc345d414b04602e566a01f0e02387f74`，锁 SHA-256 `fcd6412f92bf43f2ea1c32d38a3b70e767ea3c29ce24206daa605faeb5f7438d`，input_id 为 `dd19122cf339b2283fc3d7bc1825e0435092dbd853bb2ffbf2980fc954d2300b`。SDK recipe 摘要 `935491b3e2be327dd1b9262f3c12a66b001a8aaa375ddf3f293d225fdbca73fd`。独立 native-io 探针由 `b6f39ebb` 构建。后续合同及文档提交不改写供应身份。`normal-refusal.json` 记录普通解析拒绝，`audit.json` 记录受控身份解析。

## 上游变化与边界

A 的 workflow HEAD 到 5.0.0 涉及 fexecve、DSP、XNU 测试与发布四项，见[历史差异](https://github.com/jart/cosmopolitan/compare/aefad27c09ffda64c6ac64bd69f758e9f9c7b91d...a520dc7b7eab5cda8fbd7eb6245d66cf59005b13)。[5.0.0 到 5.1.0](https://github.com/jart/cosmopolitan/compare/5.0.0...5.1.0) 增加 18 个提交，涉及 246 个文件。完整原件为 `compare.json`。以下区分上游源码变化与已证实的产品行为。

| 提交 | 影响和核查 |
| --- | --- |
| `634384519`、`374181aa7`、`9a654429c` | AT_HWCAP2、指令处理与裸机路径。静态库、双架构 APE 和 ARM64 客体覆盖实际执行路径。未对物理 CPU 特性组合或裸机签发结论。 |
| `107b6ffb5`、`2480e247d` | XNU utimensat 及跟踪时戳。macOS 文件系统、线程和计时仍须原生回归。 |
| `88ea391b3`、`273cb8b0e`、`a93982960`、`f5f0543a1` | log1p、CTL 与 fasterunzip。沿用原 ZIP 验证器，未将上游性能描述外推到 Qaplet。 |
| `388da6e2d`、`f84aaa83b`、`c2294fce7`、`e85dd125d`、`4b7ecc398`、`69ca9c5aa`、`ab99a5248`、`1175d16bf` | 示例、编辑配置、DSP、拼写与 MIDI 工具，不扩展产品能力。 |
| `5b3bdaa2f` | 发布合并重点为加载器、跨 libc 线程交互、XNU 同步、Windows 文件、进程和网络 ABI。下文分开核验。 |

`cosmo_dlopen` 涉及外来线程 TIB、宿主 pthread 键、TLS 保存与恢复。Apple Silicon 的 `enable_tls` 在 SYSLIB 11 可用时预留 pthread TSD，`set_tls` 同步保存 TIB。ARM64 链接脚本新增 `.tpidr` 区隔离禁止改写的指令。XNU 普通互斥及定时加锁需与解锁和条件变量的 nsync 路径一致。现有 Runtime 没有新增动态加载入口。静态 SDK、线程隔离、取消、迟到完成和物理退场按现有合同检查。外部动态库、Rust 与网络 TLS 协议没有接入。

更新的信任根、`.local` mDNS 查询、socket 地址初始化及 HACL 只作为 M4 的调查输入。未验证证书链、发现服务或 TLS 1.3。Windows 平台下限按[上游 README](https://github.com/jart/cosmopolitan/blob/5b3bdaa2f56e1d9e12ad4790ce4fd987173369d3/README.md)由 8 改为 10。现有平台矩阵限定 Windows x64，本轮仅实测内核 10.0.22000，不增加对旧版 Windows Server 的承诺。

## 加载器与对齐补丁

[辅助源码锁](../../third_party/ape-helpers/source.lock.json)固定 Git tree `2b5824401af05355e03a357bef6f6a36169213a0`，逐个核对 27 个文件的 Git blob、长度和 SHA-256。复用旧缓存中对象相同的文件，更新 LICENSE、aarch64.lds、BUILD.mk、fixupobj.c 和 cosmocc，补充 ape-m1.c。归档 `bin/ape-m1.c` 与上游 blob `f5f41ca58207dd1e6d1aa0ff509782de63ca2643` 同字节，45,479 字节，摘要 `4d629edbffefd8684e220b6e9def218d9478f6234f63047477322a3814242ac3`。

[启动锁](../../toolchains/startup-loaders.lock.json)及实际构建检查 SYSLIB 11 和 pthread_key_create、pthread_key_delete、pthread_getspecific、pthread_setspecific 的声明和赋值。Ubuntu Zig 0.15.2 使用 `cc -target aarch64-macos.11.0 -O -fno-sanitize=undefined -rtlib=none`，构建独立 ARM64 Mach-O。仅依赖 libSystem，ad-hoc 签名页全部匹配。`loaders-b1/negative-replay.json` 拒绝降级 SYSLIB、删 TLS 钩子、替换 Apple 源、Zig 或 Linux ARM64 helper。真实 macOS 启动与原生验签待补。

| 分发 helper | 字节 | SHA-256 |
| --- | ---: | --- |
| Linux x64 | 9,249 | `a1d6ff65ab169e985cafb6c4ca2b797a01bb3a61c7d32d3c5ea8c65a8f5bbda9` |
| Linux ARM64 独立 64 KiB | 9,072 | `33c59016e283d749d947758fbb83cc30dd0754fb8d1e380786af0f1502dcd96e` |
| Darwin x64 | 9,249 | `423e38d147bdae503e8227a6e72f811bfcd7ca90600c64dad20e6b5fa3ca4de4` |
| Darwin ARM64 | 75,616 | `6279042c4ae3b3308bd958a1ee70b1a090f6a502590124e1bc5864732640ba74` |

**保留 [0001-preserve-load-alignment.patch](../../third_party/ape-helpers/patches/0001-preserve-load-alignment.patch)**。上游 apelink.c 的 SHA-256 仍为 `6e236b3a10b1ed13eadf389de8b826cb6d57e220271a45890626080e6265c895`。原补丁以零 fuzz 应用，保留合并段最大对齐并按首段地址余数重排偏移。相同 ELF、相同 loader、相同参数，只替换打包器。以下为 ARM64 的 `(p_offset - p_vaddr) mod 65536`。

| 输入 | 归档打包器 | 5.1.0 原源码构建 | 加补丁 |
| --- | ---: | ---: | ---: |
| Hello、QuickJS eval | 0 | 0 | 0 |
| SDK Host、CLI、两个示例 | 16,384 | 16,384 | 0 |
| I/O 诊断 r4 | 32,768 | 32,768 | 0 |
| pages64k | 49,152 | 49,152 | 0 |

`alignment-control/{report,sdk-repack,guest}.json` 保存独立对照。前两个小程序三路输出完全相同。补丁版四个 SDK 产物与供应 SHA-256 一致。在 65,536 字节页的 ARM64 全系统内核中，官方与原源码的 CLI、pages64k 都因 `ELF p_vaddr incongruent w/ p_offset modulo AT_PAGESZ` 退出 127。两个补丁版都退出 0。保留该负对照整体 fail，独立的正常来宾报告另计。

## Windows 定向结果

`io-b1-r5/windows-abi.json` 由独立 Windows 进程持有原始句柄，Ubuntu 生成的 fat APE 在相同 NTFS 目录中执行 renameat。检查实际卷类型、Win32 共享掩码、旧句柄读取及两个路径的最终内容。以下均为本机观测。

| 打开对象 | 共享掩码 | renameat | 原句柄 | 源路径 | 目标路径 |
| --- | ---: | --- | --- | --- | --- |
| 目标 | 3 | -1，errno 13 | old | new | old |
| 目标 | 7 | 0 | old | 消失 | new |
| 源 | 3 | -1，errno 13 | new | new | old |
| 源 | 7 | 0 | new | 消失 | new |

掩码 3 为共享读写，7 再加 FILE_SHARE_DELETE。TCP 用回环连接验证 accept4，UDP 实际发送一个字节并用 recvfrom 接收。两者都检查 connect、getsockname、端口对应、16 字节地址、sin_zero、尾部哨兵和 FD 清理。工作线程设置名称后通过原生 GetThreadDescription 回读。父子 TLS 隔离、键删除和一次析构通过。无外网访问。

**补充检查 8 项通过、1 项失败**。POSIX_SPAWN_SETSID 后两代进程均无控制台，重定向管道写入 16、18 字节成功。私有 ConPTY 父进程明确以可继承的 CONOUT$ 句柄启动会话进程，该进程正常输出。脱离后的子孙进程对继承句柄 write 返回 -1、EBADF，直接 WriteFile 也返回错误 6。父进程完成回收，未提高时限，未把控制台输出失败转记为通过。当前 Node [子进程选项](../../src/node_child_process.js)拒绝 detached，主 SDK 和现有控制台合同单独记录。[微软控制台句柄说明](https://learn.microsoft.com/en-us/windows/console/console-handles)说明复制控制台句柄的进程适用范围，[控制台创建说明](https://learn.microsoft.com/en-us/windows/console/creation-of-a-console)说明 DETACHED_PROCESS 的附着行为。此处只报告本机可重现的限制，仍待其他 Windows 构建验证。

- 初轮 `io-b1/` 的输出去了外层管道。r2 编译遇到上游 sid.h 重复定义 NtSidIdentifierAuthority。沿用 SDK 既有 DuplicateHandle 局部声明，保留上游文件。r3 显式绑定控制台，r4 加逐代诊断，r5 直接核验 Win32 写入。各轮原件分开保存。
- 为定位实测失败，在 `console-control/` 用哈希相同的精简控制台源码对照 A、5.0.0 与 5.1.0。三者子进程的控制台写入均失败，5.1.0 管道对照两代输出完整。两份旧构建的孙进程 wait 原始状态均为 31，未取得其附着观测。精简对照排除了旧头文件 GetThreadDescription 声明差异，不作平台验收。

## 首轮 B1 实测

| 指标 | A | B1 | C |
| --- | --- | --- | --- |
| Qaplet 提交 | 998e8a41 | 9b2f4a9b | not_run |
| 工具链 / 引擎 / 补丁 | Nightly / 28335104 / 15 | 5.1.0 / 28335104 / 15 | 5.1.0 / 1cbb32a0 / pending |
| SDK 构建耗时，已有输入缓存 | 323.217 s | 349.520 s | not_run |
| CLI 大小 | 5,907,504 | 5,976,001 | not_run |
| SDK ZIP 大小 | 31,500,834 | 31,952,374 | not_run |
| C Embed ABI | 1 | 1，包外 112 项通过 | not_run |
| Linux Fast / Windows x64 | 241 / 239，符号链接 blocked | 241 / 239，符号链接 blocked | not_run |
| Linux ARM64 原生、macOS 两架构原生 | M3 历史已验 | blocked | not_run |
| ARM64 全系统 64 KiB | 历史已验 | SDK 241 项通过，页检查 12 项通过 | not_run |
| 固定 Node Oracle | M3 历史已验 | Linux 35 组连续复核，Windows 34 组 | not_run |
| Commander / Clack | M3 原件，Linux Commander 复测 12 | 两端各 12 项匹配、9 场差分及 SDK 夹具通过 | not_run |
| 断网复建 | 历史原件 | 16 项通过 | not_run |
| 严格正式判定 | M3 合入已验 | blocked | blocked |

A/B1 CLI SHA-256 分别为 `855eacf4a7c48d96562eed123d1e14b30fed3e19aa0192cf46124dc7161db957`、`d4b7cd0a7baac834e3f63b592f71597c16729dd436bed26ac133a6d4dd013d1b`。SDK ZIP 分别为 `20da06c769d407e63919c554e5e5d3cfd15ee2977b716365dfadb1f6191ca71a`、`bc1a5c671a2821028b662a733e6b237b4eae237ef3ca61962f49e45f9cfda8df`。CLI 增加 68,497 字节，ZIP 增加 451,540 字节。

公开头 72,309 字节，SHA-256 `e2c879f2c3184cec1725a22fc8666e06c9fc7ad49c8a81715d349763d41cbbda` 完全一致。每组使用各自 nm 对两架构的 libqaplet.a 验证，两边各有 404 个不同的 qaplet_ 导出名，逐个相同。见 `ab-abi-symbols.json` 和 `sdk-b1/package-consume.json`。外部 C Host 使用解包后的头和库实际编译、链接、审计并在 Linux 执行。符号名检查本身不能证明所有调用约定和平台行为。

`offline-b1/run.json` 的两个独立断网构建比较了六份二进制及两个源码辅助工具。受损缓存副本均在执行前被拒绝，原缓存和配方前后相同。Hello、QuickJS eval、模块和任务等启动检查在 Ubuntu、Windows 及 ARM64 4 KiB / 64 KiB 两个全系统内核各 17 项通过。同一 r5 原生 I/O APE 在四处分别通过 20、21、20、20 项。Linux ARM64 由 QEMU/TCG 运行完整内核，guest 内实测页大小，未将其计为原生设备。

Linux Fast 与 Windows host 使用同一个 Ubuntu 供应，覆盖 Event Loop、WorkPool、非返回工作、取消、物理完成、进程、TTY、关闭与资源合同。Windows 以 EOF 管道运行，文件符号链接夹具不可用。固定 Node v24.21.0，Linux 首轮 34 组通过，bootstrap 因 descendant_observation_unavailable 记录 2 项 not_run，单独原样复跑两项均匹配。随后 `matrix-linux-x64-confirmation` 使用原限额一次完成全部 35 组。Linux 共观察 328 项匹配和 3 项既有差异，Windows 326 和 2。两端均有 20-unsettled-custom 和 22-stream-identity，Linux 另有 29-guest-promise-constructor-and-file-close。此为采集器分类，不覆盖 M3 的正式结案统计。`b51-supplement-contracts.log` 记录 256 项中通过 235、跳过 21。两项 check-ci 完成，远程 CI 未启动。

### Linux x64 交错观测

`python3 tests/fixtures/dependency-upgrade/compare.py out/m31/sdk-a out/m31-5.1.0/sdk-b1 --cold-executables --report out/m31-5.1.0/ab-b1.json`。每组 8 个新进程样本，表中为中位数。两份可执行文件的临时副本各自在启动前通过 mincore 确认 loader 3 页、CLI 1,443 / 1,459 页驻留数为 0。宿主底层缓存及并发负载未控制，未执行冷构建。CPU 为等待窗口内进程 tick 差，0 表示未观察到增量。

| 指标 | A | B1 | C |
| --- | ---: | ---: | --- |
| 可执行页冷启动 ms | 9.636 | 9.932 | not_run |
| 热启动 ms | 11.876 | 10.689 | not_run |
| RSS KiB / 空闲 CPU | 1,976 / 0% | 2,224 / 0% | not_run |
| Node 负载进程 ms | 184.946 | 182.168 | not_run |
| 百万次算术 ms | 25.964 | 24.967 | not_run |
| 10 万对象分批分配丢弃 ms | 13.590 | 13.945 | not_run |
| Map/Set 3 万项 ms | 13.166 | 12.703 | not_run |
| 2,000 个 Buffer/TypedArray ms | 2.301 | 2.341 | not_run |
| 1,000 次串行 setImmediate ms | 5.659 | 5.734 | not_run |
| 12 次串行 1 ms timer ms | 12.664 | 12.701 | not_run |

冷启动与 RSS 均有上升，热启动中位数下降。构建耗时和微基准仅为现场样本，不能外推整个平台的性能变化。

## B2 复核修订与回滚

[二次配方锁](../../toolchains/m31-5.1.0-b2.lock.json)与 B1 只在 native_toolchain.py 和 nightly_toolchain.py 两个配方文件的摘要、长度上不同。供应源固定 `013b6438ff92a7cde15e33d5a1863d9e0170ca88`。锁 SHA-256 为 `e7a9fbb35bb6579ed2debe7d04528e75513213b5d01897bf0ee78f1eb28235ad`，input_id 为 `be0ee2d3df03211a2c4f7cde18578cc02da6c6f8f64fd4878531a22d1b7cc8b0`。两轮采用相同的 Release、独立 loader 来源、QuickJS、Node、npm 和产品源码。

B1 的派生工具目标改为 0444 后缓存检查仍放行。B2 校验所有独立可执行副本和已转 ELF 工具的模式、可执行性，复用前和构建后都重算。原始失败与修复用例见 `modes-red.log`、`modes-green.log`。另将 pthread 键的创建、父线程值、子线程初始隔离与写回、一次析构及删除加入各平台 `pthread.tls`，仅在 join 后读取工作线程结果。Windows 线程名仍有单独的原生回读。通用 pthread 探针不证明 Apple 私有 ABI 的真实宿主行为。

B1 的 Linux 和 Windows 各通过 1,000 轮生命周期、100 及 10,000 轮混合资源回读。Linux 三轮分别为 91,079、10,362、972,929 ms，Windows 为 115,775、14,351、1,294,461 ms。B1 万轮时 Linux 基线为 6 个 FD 和 1 条线程，Windows 为 147 个句柄和 7 条线程。每轮证据见 `sdk-b1/endurance-*/`。B2 实测单独归档。

### B2 构建与 ABI

Ubuntu 从 `sdk-b2/source-snapshot.json` 记录的完整提交构建，已有输入缓存，耗时 361.342 s。构建前后检查了 78 个派生工具，全部实测 0555。SDK recipe 为 `3e0a3bc905637ea3b58d825e011817cbd8b3fe98253034c21b9a9667c0c6e11d`。原件在 `sdk-b2/artifacts/`，分发 ZIP 和下列解包文件已逐个重算。

| B2 文件 | 字节 | SHA-256 |
| --- | ---: | --- |
| qaplet.com | 5,976,001 | `d4b7cd0a7baac834e3f63b592f71597c16729dd436bed26ac133a6d4dd013d1b` |
| qaplet-host.com | 9,442,485 | `363df5b57e44fbfd04a068f5339e88582b3c98b77833c0d96ed7d6829f2e82c2` |
| qaplet-sdk.zip | 31,952,313 | `7d22b30b1c24d13fc304c61f55f730dc7533b155c0075f916f7d74ac73251a71` |
| libqaplet.a x64 | 2,927,450 | `a73c08dcaa5c4e08838fe484222530d9f40cf8339182d86f886ac4dcd2731034` |
| libqaplet.a ARM64 | 2,908,906 | `3fd4bd7e5674c486796217c7e9ff5f93689e86fb7ecdf5608170826c4cb4d026` |

`ab-abi-symbols-b2.json` 独立对比 A 和 B2。Embed ABI 仍为 1，公开头文件与 A 完全相同，双架构各 404 个 qaplet_ 导出名与 A 逐项一致。相对 A，CLI 增加 68,497 字节，SDK ZIP 增加 451,479 字节。

`b1-b2-payload-diff.json` 记录两轮之间 CLI、两个示例、头文件和两份库字节相同。测试 Host 有 30 个差异字节。两个架构各有 1 字节来自嵌入的 host-runtime.c 绝对路径中 sdk-b1 与 sdk-b2 的目录名。另有两处各 6 字节的 APE 脚本分隔符及 16 字节 Mach-O LC_UUID，均由 [apelink.c](https://github.com/jart/cosmopolitan/blob/5b3bdaa2f56e1d9e12ad4790ce4fd987173369d3/tool/build/apelink.c) 的 BLAKE2b 摘要生成。分发包另含清单、链接映射和构建命令等差异。不同输出目录的 SDK ZIP 未做到逐字节一致。两轮的 Host 消费证据分开保存。

`b51-final-contracts.log` 中 257 项通过 236 项，跳过 21 项。跳过项涉及显式原件、原生 ARM64、正式锁或命名空间夹具。两个 check-ci 只验证本地编排。受控审计 `audit-b2.json` 通过，`normal-refusal-b2.json` 显示普通入口仍拒绝候选。Linux 和 Windows 的一秒挂起负例都触发 runner.timeout 并回收了进程，报告保持 fail。Windows 补充检查以新探针复现上文的 8 项通过与 1 项控制台失败，见 `io-b2/windows-abi.json`。

取得真实供应后，单独补跑其中的候选 ARM64 Loader 导出合同，原件通过，翻转末字节后被拒绝。见 `b51-final-candidate-export.log`。其余 20 个跳过项没有并入通过数。

### B2 宿主、来宾与辅助工具

| B2 同一 Ubuntu 供应 | Linux x64 | Windows x64 | ARM64 全系统 64 KiB | ARM64 全系统 4 KiB |
| --- | --- | --- | --- | --- |
| Hello、eval、模块与任务 | 17 通过 | 17 通过 | 17 通过 | 17 通过 |
| native-io.com | 20 通过 | 21 通过 | 20 通过 | 20 通过 |
| Node v24.21.0 | 35 组通过 | 34 组通过 | not_run | not_run |
| Commander | 12 匹配 | 12 匹配 | not_run | not_run |
| Clack | 9 场差分及 SDK 夹具通过 | 9 场差分及 SDK 夹具通过 | not_run | not_run |

`sdk-b2/linux-fast.json` 通过 241 项。Windows 的 `windows-frozen-pipe.json` 通过 239 项，`qaplet-host.module-symlinks` 受环境限制为 blocked。`package-consume.json` 的包外 C 编译、链接、审计与执行通过 112 项。`matrix-linux-x64/index.json` 和 `matrix-win-x64/index.json` 各自一次完成，分别为 328 项匹配加 3 项预期差异、326 项匹配加 2 项预期差异，差异名称与 B1 一致。两端 Clack 使用同一份 Ubuntu SDK 消费程序。

`ape-b2/`、`io-b2/`、`pages-b2/verified.json` 分别保留启动、I/O 和 12 项 64 KiB 专项通过记录。四处 I/O 程序 SHA-256 都为 `65be4052a98e97b64f5bf73184f36b6452e733efa4f1a49687086af957e3a380`。pthread.tls 实测子线程初值 17、终值 99，父线程仍为 7。键创建、设置、删除和 join 均返回 0，隔离成立且析构一次。`io-b2/negative/` 在 64 KiB 来宾副本分别改坏 key_create、key_store、destructors、isolated、key_delete、joined，重新计算对应输出日志摘要并保留原 pass 标签。六次受控导入均单独判定 pthread.tls 失败，原件保持不变。

B2 的三份 Linux 及 Darwin x64 loader 与 B1 相同。Darwin ARM64 的分发文件仍为 75,616 字节，**B2 实际摘要为 `f22e5969b3569cbe434e6e958908dacc76972329c907ac9d07b187bb7f881e7e`**。两次构建的 10 个有文件内容的 Mach-O section 逐一相同。111 处字节差异分别为 LC_UUID 16、N_OSO 对象时间 2、字符串表构建目录 29、签名 64。见 `b1-b2-macho-diff.json`。独立 Loader 不在断网 Core 的字节相同声明内。`loaders-b2/helpers.json` 的签名页哈希静态复算一致，`negative-replay.json` 独立拒绝全部 5 个替换负例。原生验签和运行仍为 not_run。

### 独立 I/O 复审后的实测

复审发现，旧回读器接受 pthread_join=22 和 joined=true 同时出现的记录。旧探针只在删键后读析构数。`thread-join-red.log` 记录新增断言在修复前的 21 处失败。`725724a5df61905f8db30c7a7c6b7c4b282d67c9` 只改动独立 I/O 测试和回读，B2 输入锁与 SDK 供应未变。新报告必须包含成功的创建和 join 返回码，返回值、布尔量和计数分别验证类型。工作线程退出后立即检查析构和键值，再删除键并复查计数。

Ubuntu 重建的 `io-b2-join/artifacts/native-io.com` 摘要为 `ff049abf87bfdb60ec77ae0e318c97c1813f64ebe8d06a39eee648fa2bcd3a4f`。**后续 I/O 验证使用此探针及配套回读器**，旧报告只按原提交解释。Linux x64、Windows x64、ARM64 64 KiB 和 4 KiB 全系统内核分别通过 20、21、20、20 项。四处创建和 join 均返回 0，worker_key_cleaned 为 true，删键前后析构计数都为 1。Windows NTFS、回环、线程名、管道通过，detached-console 再次失败。两端挂起负例超时并被回收。

`io-b2-join/negative/` 中 12 份来宾报告副本分别改坏线程返回码、键值、隔离、析构或 join，包括遗漏 pthread_join 和以 false 冒充 0。各自重建日志摘要，均只在 pthread.tls 处被拒绝，真实原件不变。

`thread-join-green.log` 的两个定向用例通过。`b51-join-contracts.log` 扩至含 Core 门禁的 286 个用例，通过 238，跳过 48。另在 `b51-join-extra.log` 补跑其中 5 个，4 个客体传输合同通过，1 个正式 CI 身份合同失败，其余 43 个仍跳过。失败用例 test_ci_producer_identity_is_validated_before_archive_and_host_checks 的四个变体都在 Gate 初始化时被待验锁拒绝，未到达预期的 runner、commit 和归档身份诊断。保留失败，正式锁阶段须重跑。

另用 `io-b2-join/combined/` 将最新 I/O 和已有启动、页探针放入同一次客体启动。4 KiB 内核执行 18 条命令，64 KiB 执行 21 条。分别回读两端各 17 项启动与 20 项 I/O、64 KiB 另 12 项深度检查，均通过。未重复计入宿主或用例数量。

### A、B2、C 对照

| 检查 | A | B2 | C |
| --- | --- | --- | --- |
| Qaplet 提交 | 998e8a41 | 013b6438 | not_run |
| 编译器供应 / 引擎 / 补丁 | Nightly / 28335104 / 15 | 5.1.0 / 28335104 / 15 | 5.1.0 / 1cbb32a0 / pending |
| SDK 构建，已有输入缓存 | 323.217 s | 361.342 s | not_run |
| CLI / SDK ZIP 字节 | 5,907,504 / 31,500,834 | 5,976,001 / 31,952,313 | not_run |
| C Embed ABI | 1 | 1 | not_run |
| Linux Fast / Windows SDK 通过数 | 241 / 239 | 241 / 239 | not_run |
| Linux ARM64、macOS 两种架构 | M3 历史已验 | blocked | not_run |
| ARM64 全系统 64 KiB | 历史已验 | SDK 241 项、页检查 12 项通过 | not_run |
| Linux / Windows Node Oracle | M3 历史已验 | 35 / 34 组 | not_run |
| Commander / Clack | M3 历史已验 | 两端各 12 / 9 场 | not_run |
| 生命周期及混合资源 | 历史原件 | 两端各 1,000、100、10,000 轮通过 | not_run |
| Linux / Windows 一小时长测 | 历史原件 | 各 120 个周期通过 | not_run |
| 断网复建 | 历史已验 | 16 项通过 | not_run |
| 严格晋级判定 | M3 已合入 | blocked | blocked |

`sdk-b2/guest/import.json` 回读完整 65,536 字节页客体内核和串口原件，241 项通过，evidence_verified=true。执行方式为 emulated-system，release_ready=false。`offline-b2/run.json` 的 16 项检查涉及两次独立断网构建和 14 项破坏输入负例。六份二进制和两份源码构建的辅助工具分别一致。受损输入均在执行前被拒绝，原缓存未变。

以下为 `ab-b2.json` 独立交错采样，方法同 B1，只将命令中两个 b1 改为 b2。每组 8 个新进程，记录中位数。采样时两端的一小时测试在后台运行。未清理系统缓存，冷启动只针对临时副本的可执行页，冷构建为 not_run。

| Linux x64 指标 | A | B2 | C |
| --- | ---: | ---: | --- |
| 可执行页冷启动 ms | 8.756 | 8.897 | not_run |
| 热启动 ms | 10.242 | 9.798 | not_run |
| RSS KiB / 空闲 CPU | 1,976 / 0% | 2,224 / 0% | not_run |
| Node 负载进程 ms | 178.861 | 176.007 | not_run |
| 百万次算术 ms | 25.731 | 24.466 | not_run |
| 10 万对象分批分配丢弃 ms | 13.549 | 13.943 | not_run |
| Map/Set 3 万项 ms | 12.699 | 12.303 | not_run |
| 2,000 个 Buffer/TypedArray ms | 2.300 | 2.337 | not_run |
| 1,000 次串行 setImmediate ms | 5.667 | 5.745 | not_run |
| 12 次串行 1 ms timer ms | 12.649 | 12.676 | not_run |

相对 A，B2 的 RSS 中位数增加 248 KiB，CLI 与分发 ZIP 各增约 1.16% 和 1.43%。本次有缓存构建多用 38.125 s。冷启动中位数高 0.141 ms，热启动低 0.444 ms。两组冷启动样本区间为 8.575–9.052 ms 与 8.740–9.349 ms，存在重叠。结果受并发和文件系统影响，不能据此判断整体性能优劣。

### 生命周期与长测

B1 的一小时原件在 B2 工作目录自动回读时，均因统一输入不一致被拒绝。使用 `sdk-b1/source/scripts/sdk_node_endurance.py verify-run` 和原始 `9b2f4a9b` 身份复核，Linux 和 Windows 的 `verified-b1.json` 分别为 3,601,268 和 3,600,389 ms，各完成 120 个周期。仅计入 B1。

B2 各轮均用 `013b6438` 供应和 `verify-run` 回读。下表为 `sdk-b2/endurance-*/verified.json` 的实测总耗时与最小、最大延迟。混合万轮时 Linux 基线为 6 个 FD、1 条线程，Windows 为 147 个句柄、7 条线程。

| 运行 | Linux x64 总 ms | 延迟 ms | Windows x64 总 ms | 延迟 ms |
| --- | ---: | ---: | ---: | ---: |
| 1,000 轮生命周期 | 96,119 | 83–156 | 123,592 | 114–227 |
| 100 轮混合 | 10,797 | 97–113 | 14,687 | 134–170 |
| 10,000 轮混合 | 976,383 | 85–156 | 1,295,260 | 120–513 |
| 一小时长测 | 3,601,331 | 2–38 | 3,600,383 | 12–43 |

两份一小时 `soak` 均由各自的原始事件和 OS 样本回读通过。每端完成 120 个周期，记录 602 个负载批次、1,202 个取消批次和 602 个错误批次。Linux 与 Windows 分别取得 3,591 和 3,559 个进程样本。空闲阶段 CPU 增量均为 0。Linux 有一次非 owner 线程查询返回 ENOENT，原始报告保留该观测。两端均无终态采样缺失。

进程存活时，前 5 分钟、第 30–35 分钟、最后 5 分钟的 RSS 中位数分别为 Linux 12,044、14,604、14,604 KiB，Windows 20,920、24,124、24,200 KiB。不能用单次长测推断长期内存上界。资源回收按 `barriers.ndjson` 最后一条 destroyed 记录核对。Linux 由 6 个 FD、1 条线程回到 6 和 1，Windows 从 147 个句柄、7 条线程降至 146 和 3。两端均满足原基线。长测未设新的性能门槛，release_ready=false。

### 本地证据定位

在仓库根执行 `sha256sum --strict --check out/m31-5.1.0/b2-SHA256SUMS`。清单 SHA-256 为 `0fc6858832be1db188678865f8d16f52cca3c5182ea9edb56807ce71b1949b0a`。Windows 侧生成，Ubuntu 复算 1,219 个条目全部相符，合计 1,212,941,953 字节。包含 A、B 原始 ZIP、B2 分发、两个架构的库、各组 Node 差分、长测原件和回读、探针及失败记录等选定文件。摘要一致只证明所列文件的字节身份。该清单保存在本机，未替代正式封存、完整证据门禁或独立取回验证。

### 回滚与未关闭项

回滚采用已验的 `998e8a41c17e286e1b8e30e299a053a33f608087` 完整检出和原始 Nightly `f2f984d3a9790674fc0da11c1c00a32d4fe3f8dafde99af74b0c6dc24a2a16cf`，按该检出的统一锁验证。历史清单在 `toolchains/history/m3-998e8a41-*`。原 ZIP 和已验缓存保存在 `.cache/toolchains/cosmocc/<sha256>/`。需要复现待验组时使用各自完整提交和全新输出目录，保留本地失败日志，禁止原地替换一张锁或重标旧报告。

正式晋级仍需 Linux ARM64 和 macOS x64/ARM64 原生入口，特别是 Apple Silicon SYSLIB 11、XNU 条件变量、取消、物理回收及平台 I/O。还需处理 Windows 脱离会话的控制台限制，完成适用 Full、正式严格回读和封存。未授权远程不可变镜像，未发布、推送或合并。M2 历史欠项、长期原件独立取回验证及 M8 24 小时发布长测保留原范围。

## Standards

独立审查范围为 `ef3c04ee...d4abdb44`。材料在 `out/reviews/m31-51-d4abdb44/standards`，以下保留修订前的问题。

- 明确违反仓库标准。scripts/native_toolchain.py 第 98–111、125–138、194 行新增私有 ld 和 readelf 别名后，check_view 校验链接目标与文件摘要，但目标文件权限只检查 `& 0o222`。POSIX 上将派生 ld 从 0555 改成 0444 仍能通过复用检查，报告也未记录目标模式。违反 docs/development/environment.md 第 11 行的完整 POSIX 权限校验及 docs/development/input-lock.md 第 127、222 行的派生模式记录和逐次复验要求。应校验并记录执行位，增加去除执行位的负例。
- 文档与实现冲突。toolchains/qaplet.lock.json 已选 5.1.0，README、开发入口和 toolchains/README 仍声明 5.0.0。input-lock.md 将新下载指向旧 ZIP 路径，已有旧件时会拒绝获取，重放命令还会检出旧 B6。应同步新资产与冻结提交，保留旧版历史入口。
- scripts/nightly_toolchain.py 第 133–146、332、418 行为固定 ZIP 的 44 个工具补执行位。input-lock.md 未说明此例外。应明确仅在新候选解包时按摘要和白名单处理，既有缓存仍禁止修复。
- Fowler 判断项。可能的 Duplicated Code。nightly_toolchain.py 两处 `or item.filename in normalized` 重复计算执行位，建议共用判定函数。
- 可能的 Data Clumps。native_io_windows.py 的 share_delete、hold_source 在探针与断言间反复传递，建议用具名场景记录。
- 可能的 Mysterious Name。windows_abi.h 的 `socklen_t n = sizeof(address), m = n, k = n` 在输出时又改为 n、k、m，建议按地址角色命名。

处置见 `013b6438` 的模式负例、executable_modes、executable_member、RenameScenario 及三个具名地址长度。文档已同步当前资产、冻结提交与解包范围。

### B2 修订复审

`out/reviews/m31-51-e4bacd99/standards` 对 `d4abdb44...e4bacd99` 独立复审。

- 规范违规。scripts/native_io.py 第 51–52 行、tests/contracts/test_native_io.py 第 33–42 行。docs/agents/review.md 要求以实际 join 证明执行者退出，且失败不能获判清理成功。新增析构和删键判定依赖 joined=True，却不核对 C 探针输出的 pthread_create、pthread_join 返回码。新增正例缺少两字段仍通过，补入 pthread_join=22 也会通过。C 生产端已正确处理失败，缺口在回读端。建议要求两个返回码均为 0，补充缺失及矛盾值负例。
- 判断项 Mysterious Name。native_io.c 第 287–293 行的 `int key = pthread_key_create(...)` 保存返回码，实际键为 probe_key。`!key && (created || !joined)` 又将多项返回码当布尔量反向使用。建议改用 key_create_rc、create_rc、join_rc，显式表达允许删键的条件。
- 判断项 Repeated Switches。native_io_windows.py 的 `4 if scenario.share_delete else 0` 与 `7 if scenario.share_delete else 3` 重复描述共享掩码。可给 RenameScenario 增加 share_mask 属性，合同测试保留独立的 7/3 断言。

## Spec

同一对提交的独立需求审查材料在 `out/reviews/m31-51-d4abdb44/spec`。

- 部分覆盖。任务书第 1019 行“新增 pthread TLS 接口。同步更新 Loader 来源锁、实际构建配方、组件摘要及真实宿主验收。” startup_loaders.py 第 157–165 行检查源码声明和赋值，但 native_io.c 第 303–311 行将新增 pthread key 探针限定在 Windows x64。Apple Silicon 现有 pthread.tls 只测 _Thread_local，无法验证四个新接口的隔离、析构与删除。建议补充可由 macOS ARM64 运行的受控用例。
- 实现缺陷。第 272 行“保持内容寻址缓存、原子物化和坏缓存拒绝机制。” native_toolchain.py 第 125–138 行校验新增 ld.bfd 等链接指向及目标摘要、不可写性，却未检查目标可执行性。私有 ld 从 0555 变为 0444 后仍能通过缓存复核。建议检查执行权限并补充负例。
- 范围扩张未发现。QuickJS 保持原提交，B 仍为待验候选，网络探针仅使用本机回环。
- 待验收。第 265 行“GCC、LLVM、链接器、汇编器及辅助工具版本。” nightly_toolchain.py 仅自动测量驱动和双架构 GCC，其他工具需另核实测原件。第 1040 行“保留 B 候选，继续本地验证”。真实 Apple Silicon、其余缺失宿主及第 9 节完整验收结果均待另行核对。

`013b6438` 已将线程键测试和回读纳入各目标原生 I/O，收紧工具检查。其他工具实测见本文来源记录，Apple Silicon 实机仍待验。

### B2 修订复审

`out/reviews/m31-51-e4bacd99/spec` 对上述修订独立复审。

- 实现偏差（低）。规格第 1021 行要求验证“线程局部存储及生命周期变化。重点验证 Event Loop、WorkPool、取消和物理资源回收。” tests/native/native_io.c 第 292–303 行将析构计数检查移到 pthread_key_delete 之后，丢失了原 Windows 探针在 pthread_join 返回后、删除键前验证析构完成的断言。若运行库将工作线程的析构推迟到删键时，探针仍会通过。建议在成功 join 后立即记录计数，要求此时已析构一次，删键后计数不变。
- 未发现本轮其他规格缺口或范围扩张。三个原生宿主待验符合“保留 B 候选，继续本地验证”，仍是晋级前置。仅静态审查指定包，未核实包外报告及运行结果。

复审各项已在 `725724a5` 处理。独立 I/O 重新构建和实测见 B2 宿主记录。

初审 Standards 6 项，最严重为缓存接受不可执行目标。初审 Spec 2 项，最严重为 Apple Silicon 缺少新接口行为覆盖。复审 Standards 3 项，最严重为未核对 join 返回码。复审 Spec 1 项，为删除键前缺少析构计数。
