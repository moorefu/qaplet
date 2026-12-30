# CI 编排与证据收集

## 产品与扩展平台

普通分支推送提供 Linux x64 快速反馈，文档路径按原有分类处理。主线增量按 Integration 执行。产品源码、示例或高风险 PR 选择 Product Qualification。日常原生消费者为 Linux x64、Windows x64 和 Linux ARM64。保留 Linux 的独立生产与 SDK 重建、工具链及 Loader 原件、应用合同、负例回放、Windows 断网试用、ARM64 互补页大小及独立证据核验。默认补充为 64 KiB Guest。Guest 不取得原生执行身份。

Ubuntu 仍在资格构建中产生完整的 Loader 包，包含 Darwin 所需文件。未执行的 macOS 平台列入计划摘要与 gate.json 的 not_selected 清单。Darwin 专用变更须在审查中列出影响和待测的原生目标。以下命令可单独要求一个架构或两个架构。它们只在指定原生平台消费同一 Ubuntu 供应，逐项验证原始回执，保留待完成的产品资格，不签发产品或发行结论。

~~~sh
gh workflow run ci.yml --ref BRANCH -f delivery_intent=qualification -f platform_scope=darwin-arm64
gh workflow run ci.yml --ref BRANCH -f delivery_intent=qualification -f platform_scope=darwin-x64
gh workflow run ci.yml --ref BRANCH -f delivery_intent=qualification -f platform_scope=darwin
~~~

手工 qualification 可指定 product 重验三端，all 或默认 auto 保持五平台。发布前演练、标签与发布流程保留原五平台合同。三端结果不能用于签发五端结论。无范围字段的历史完整资格仍要求五端。历史重试仍取原提交的工作流，不能据此改变已失败的结论。以下旧版档位与历史样本按各自冻结版本解读。

## 从开发分支到候选

PR 打开（含 Draft）、更新提交或重新打开时运行相同的选择器。仅切换草稿状态不改变源码、目标或合同，不重新启动工作流。需要重验同一提交时使用原运行的重试入口。推送、手工入口和必需检查 `build` 保持不变。

先按[新功能接入](../development.md#新功能从这里开始)运行本地检查。Push 提供反馈，PR 的必需检查是 `build`。高风险改动仍服从计划选定的门禁。需要扩大范围时，在已推送且包含相应选项的分支上选择下面的一条命令。以下示例使用 Bash，把 BRANCH 换成实际分支。

```sh
gh workflow run ci.yml --ref BRANCH -f delivery_intent=integration
gh workflow run ci.yml --ref BRANCH -f delivery_intent=development_full
gh workflow run ci.yml --ref BRANCH -f delivery_intent=qualification -f platform_scope=product
```

Integration 检查三个平台的目标行为。Development Full 用于合入前扩大开发覆盖。发行演练使用当前 main 提交的独立五平台 Qualification。单独执行下列命令一次，等待成功并核实供件。

```sh
gh workflow run ci.yml --ref main -f delivery_intent=qualification -f platform_scope=all
```

资格成功后保持 main 指向同一提交，将下面的 RUN、N、SHA、VERSION 分别替换为同一次成功资格的运行号、尝试号、完整受测提交和源码版本。演练只读，不创建标签或发布。

```sh
gh workflow run release.yml --ref main -f qualification_run_id=RUN -f attempt=N -f source_commit=SHA -f version=VERSION -f rehearse=true
```

失败时先用 `gh run view RUN --attempt N` 找到首个失败 Job，再用 `gh run view RUN --attempt N --log-failed` 查看原始步骤。若只有门禁失败，下载该次 evidence-bundle，按 `plan.json` 确认目标和合同，在 `gate.json` 定位具体失败，再对照对应回执、原始日志和 `hosted/manifest.json`。缺件先查 Producer 和上传步骤，排队单独看 Job 的创建与启动时间。修复后按受影响范围验证。不得拼接不同运行、提交或尝试的制品。


## Embed SDK 候选装配演练

`profile=embed-sdk` 的三份原件为默认 CLI、SDK ZIP 和 ARM64 ELF loader。README 的 Installer 预览使用另一个内嵌应用宿主的 CLI，仍需 `portable-preview.yml` 核对其冻结清单。

手动运行 `release.yml` 时选择已包含本版装配器的完整 Qualification，指定受测提交、run ID、成功 attempt 和源码版本，保持 `rehearse` 启用。仅接受手动主线五平台运行，版本须为对应提交 VERSION 的裸值。工作流按 ID 下载同轮 evidence-bundle、SDK 和 offline-trial，重算三份 ZIP 的字节数和 SHA-256 后再解包。对照扩展产品及其内嵌 Host 逐端核对三种启动模式的原始回执。装配器复核五端收据、应用、实测页大小与对应原件、生产作业上传的 SDK 归档身份、Windows 试用、离线重建、ABI 和分发成员。

成功时保留 30 天的演练件。三份原件、`manifest.json`、`SBOM.json`、`SOURCES.json`、`LICENSES.json`、`THIRD-PARTY-NOTICES.txt`、`provenance.json` 和 `RELEASE-NOTES.md` 共十份文件列入 `SHA256SUMS`。保留工作流日志中独立输出的 `checksums_sha256` 和三个提供方原 ZIP。先用 `sha256sum SHA256SUMS` 与该值比对，再执行 `sha256sum --strict -c SHA256SUMS`。装配器另行核验目录恰有这十一件、没有别名，并对照原供件、公开版本、ABI、来源锁、许可原文和资格身份。运行诊断 `inventory-assembly.json` 留在候选目录外。未通过时只选择诊断上传。

演练保持 `release_ready=false`、`publish_authorized=false` 和 `redistribution_approved=false`。关闭演练应失败。旧 RC 调度保留至全部独有职责已实测交接。

### 发行范围与证据

同版本可能有不同的 CLI。每项以冻结清单中的供应提交、目标、run、attempt 和原件摘要为准。保留 [Installer 预览承诺](../releases/v0.2.0-alpha.3/RELEASE-NOTES.md) 及 [Windows 冻结验证](ci-workflows.md#pre-release-windows-verification)。下表中的五端为 Linux x64、Linux ARM64、Windows x64、Darwin x64 与 Darwin ARM64。双端为 Linux 和 Windows x64。

| 范围 | 交付与承诺 | 资格与发行专项 | 来源、许可和再分发 |
| --- | --- | --- | --- |
| runtime | 默认 `qaplet.com` 和 ARM64 loader，离线脚本运行 | 五端 Core、原生启动、实测页覆盖、连续负载和断网重建。再核对原件、版本、脱离源码启动与回退 | MIT、QuickJS 和补丁、Node 衍生模块、APE、Cosmopolitan。保留原文与逐件摘要 |
| embed-sdk | 上述原件及 `qaplet-sdk.zip`，ABI 1，默认关闭 Installer | 同一五端资格与独立回读。发行前检查两次独立 Ubuntu 构建、双架构库与符号、包外消费者及 ZIP 全成员 | 沿用 runtime 声明，保留 SDK 内声明、构建辅助工具 HACL 与静态链接归属 |
| installer | 启用 Installer 的内嵌匹配 Host CLI、四对示例和离线输入 | 双端试用冻结包，核对模板和 CLI 身份、应用启动、真实归档事务及阻断外联。三个冻结试用文件只覆盖 Commander 路径 | 基础声明加 [libarchive、liblzma、zlib 和 Unicode](../third-party/installer/README.md)。Salt 外供，不随包交付 |
| application | 按声明交付外置 QJB 或独立 APE、配套资源与输入 | 预览双端。复核 Commander 输出、Clack 交互、资源和退出码。服务管理仅按交付声明验证相应平台。资格中的应用观察不能代替冻结包试用 | 逐应用核对源码、锁定 npm 闭包与上游许可；内嵌 Host 继承相应配置的声明 |
| bundle | 整套套件 ZIP、示例、离线输入和随件文档 | 所含范围的目标及门禁并集。验证归档成员、偏移、安装布局、离线重建示例、启动与整包回退 | 汇总各范围 SBOM、来源、许可和再分发审查，核对嵌套清单和外层摘要 |

Installer 预览的 Onedir 样例分别使用 [固定的原归档](../../examples/onedir-bootstrap/salt.mjs)，安装 3006.23，升级到 3008.6，检查布局与版本，回滚后再次切换，并检查中断恢复。它不启动 Salt 或安装系统服务。Install Bootstrap 示例仅复制资源。默认 SDK 演练不能替代这两条路径。

[基础许可参考](../releases/v0.1.0-alpha.1/THIRD-PARTY-NOTICES.md) 取自受测提交，作为补充文本保存。每次发行仍须比对本次两架构链接映射和源码归属。Cosmocc 归档摘要可核对，预编译 libc 与 zlib 的确切源码对应仍缺证，历史 Unicode 授权依据需另行复核。来源记录未签名。缺少对应证据时保持发行阻塞。

## 开发准入

[ADR 0015](../adr/0015-ci-verification-scope.md) 的开发入口为 [ci.yml](../../.github/workflows/ci.yml)。最终 job 为 `build`，仅 PR 对外使用精确名称 `build`。main 保护将唯一必需检查绑定到 GitHub Actions 的 `build`。推送观察与手动验证不能代替 PR 准入。

| 事件 | 执行责任 | 证据边界 |
| --- | --- | --- |
| 分支 Push | 文档仅检查工程契约，产品执行反馈。默认分支产品变更执行 Integration | 同头开放 PR 已覆盖变更和负载时仅记录所属运行。观察记录不能授予准入 |
| PR 打开、同步、重开 | 包括草稿，按影响运行工程检查和合同，高风险直接执行 Qualification | `build` 重算事件计划、原生与环境矩阵，检查当前 PR 合并树的原件 |
| Integration | 手动选择或推送提交尾段 `Verification-Intent: integration` | Linux x64、Windows x64、Linux ARM64，与同头 PR 资格分开计时 |
| 每日定时 | 同三个目标执行标准负载观察 | 完整资格仍待验证 |
| Qualification | 产品及高风险 PR 使用上述三目标，手动可选五端 | 产品和完整资格均须独立重建、Windows 离线试运行、实测页覆盖和 Guest 原件 |
| RC 和发布 | `v*rc*`、`v*RC*` 仅由 `m0.yml` 处理，其他 `v*` 由语义入口验证候选。`release.yml` 须手动触发 | 不自动发布 |

ADR 明确要求对判定器、共享资源所有权、未知影响、ABI 和锁变更升级。工程规则还覆盖 planner、目录、公共头、启动、加载器、QuickJS、Cosmopolitan、补丁及新增的产品输入。禁用 Git 重命名检测以同时查看移出和移入端。缺失差异保守升级，缺失提交、父提交或运行身份阻断。

### 断网生产与独立重建

Producer 先准备并检查计划选中的固定归档。正式构建由非 root 子进程在独立网络命名空间中完成。仅启用本地回环供内置模块和应用测试使用，外部地址探针必须得到 ENETUNREACH。Runner 在外层保持通信、封存并上传。普通构建检查供件中的 `core/isolation/producer.json`。完整资格从 `m0-build-*` 原件读取 `isolation/producer.json`。两台构建机分别保存和回读 Core 构建前后的锁定缓存清单。包外 SDK 现编消费的原件在各自的 `_executions` 目录内。缺少输入须修复获取阶段，禁止在构建脚本中补下载。

`reproducibility` 由计划明确选择。消费者和独立重建都在 Producer 后启动。正式供件是 A，另一台 Ubuntu Runner 从原始缓存输入重新编译 B。资格运行比较六个 Core 文件、两个辅助程序、三个 SDK 交付文件及全部包成员，回读网络和进程跟踪。缺件、损坏和冲突仍要经过实际构建入口的 14 个拒绝检查。配方变化仍须执行 SDK 比较。

```sh
gh workflow run ci.yml --ref BRANCH -f delivery_intent=integration -f environment_checks=windows-only
gh workflow run ci.yml --ref BRANCH -f delivery_intent=integration -f environment_checks=guest-only
gh workflow run ci.yml --ref BRANCH -f delivery_intent=development_full
```

前两项各生成一个环境 Job 和零个原生矩阵 Job。只认对应的 Windows 隔离原件或 ARM64 64 KiB 系统记录，不授予跨页覆盖或资格判定。第三项复用三平台定时观察负载。普通 Integration 仍可追加环境验证。

Ubuntu 只生产一份可分发供件。独立离线任务先核对同次运行的编译缓存摘要，再按锁复核 QuickJS、工具链和 APE helper 源码，单独准备 Zig，断网重建。缺失或污染的缓存直接拒绝。[ADR 0020](../adr/0020-arm64-page-variant.md) 将架构验证交给真实 Linux ARM64。日常 Qualification 由三个平台承担产品合同，手动全量及发行验证覆盖全部五个平台，包括适用的 SDK、签名 Node 对照、公共 C 消费者、单进程 1000 次生命周期及 100 次混合负载。核对原生 ARM64 和系统模拟的实测页大小集合，缺少真实平台或无法确定页大小时阻断。旧版完整 Guest 仅供显式深度回归及历史 RC 职责使用。10000 mixed 和一小时 soak 保留为手动 `extended_endurance`。

复核同一 run 和 attempt 的 `evidence-bundle-*`，核对 `plan.json` 的 head、commit、tree、inputs 和 plan_id，检查 `gate.json`、`lineage.json`、`failure-inventory.json` 与负向回放。资格还需 `core.json`、`m0-page-gap-*` 页专项原件及 Windows 试运行。Core 仅在显式指定 `--page-variant-digest` 时采用新配置，按实测结果要求对应的原生深探针或独立回读摘要。按提供方 ID、字节数与 SHA-256 重算各 ZIP。

`consumers` 和 `variant-consumers` 都直接等待 plan 和 producer。前者每个目标只执行一次 startup，Linux x64 同时执行原有公共合同和负向用例。后者只下载计划和该环境的专用输入，分别交付隔离的 `pages/variant.json` 和 `isolated/variant.json`。门禁逐个核对提交、运行、尝试、工作负载、供件和原件摘要。缺件、重复、跳过、取消均阻断必要执行。

Qualification 及选择 `page-size` 或 `both` 的 Integration 默认并行启动 x64 宿主上的 ARM64 64 KiB Guest。原生 ARM64 在首份 startup 回执中记录实际测量。两端必须覆盖 4096 和 65536。若原生变为 64 KiB，默认运行阻断。用 `gh workflow run ci.yml --ref <分支> -f delivery_intent=qualification -f page_size=4096` 完整重跑。Integration 还要明确选择环境。不得拼接不同运行或用手动结果替代 PR。64 KiB Guest在一次系统启动内运行 17 条命令，含 8 个镜像的独立页观测。缺少 4 KiB 时核对原生 64 KiB 深探针和 4 KiB 系统内的启动、I/O、串口、journal 及 initramfs。两种配置均需门禁和发行消费端独立回读原件。64 KiB 系统补测保留 `readback.json`、`delta/` 下的清单、Guest 报告、串口、journal、原始输出和同包 `initramfs.cpio.gz`。

完整 Qualification 的 Linux x64 consumer 另行核验原始 19 字节 Readline 输入、Writable 异步销毁、权限和元数据权限，使用 UID 65534 与锁定 Node 对照。保留 `results/linux-x64/_executions/linux-fixtures.json` 供最终门禁和无发布装配复核。

默认工程检查使用 unittest 发现普通用例。依赖留存原件的 SDK 闭包和 Guest 用例可通过以下入口选择。显式选择时必须提供真实输入，缺件或严格回读跳过时不能通过。

- SDK 闭包使用 `scripts/check_evidence.py` 的 `m1-evidence` 配置，按实测页大小选择 Guest 导入。
- 单独回放时将 `tests/contracts` 加入 `PYTHONPATH`。用 `python -m unittest evidence_sdk_guest.ActualSDKGuestExport` 核对 `QAPLET_SDK_BUILD`，或用 `evidence_sdk_guest.ActualSDKGuestImport` 核对 `QAPLET_SDK_GUEST_INPUTS`。
- CLI 使用 [Guest 回放](m2-64k.md) 中的 `QAPLET_M2_GUEST_REPORT` 和 `evidence_cli_guest`。

foundation、m3-acceptance、svc-job、svc-scm 仅支持复用或手动调用。portable-preview 仅供手动运行。acquire-nightly 的 nightly 仅供手动运行，main 上命中该工作流 paths 列表的变更还会自动预热固定输入。页专项优先核验 runner 的 QEMU 文件摘要和版本，缺失时复用与独立回读相同的 Jammy DEB，安装同版本的 common 和 data。其余系统依赖仍由签名 APT 索引解析。断网重建前核验 Noble 的 strace 6.8-0ubuntu2，缺少时才安装指定版本。下文供旧入口和历史证据回放，触发关系以上表为准。

## 日常维护待办

以下事项随相关产品或发行变更处理。新功能沿用[开发入口](../development.md#新功能从这里开始)，无需增加历史调度。

| 优先级 | 事项 | 验证要求 |
| --- | --- | --- |
| P1 | SDK 终止回归 | 在 Ubuntu 包外消费中跟踪 `qaplet-process-host.m2-process-js-terminal`。保留 30 秒超时、完整网络跟踪及退出断言。区分打印完成消息、关闭管道、子进程回收和采集器退出。外部 SDK 跟踪保持关闭 strace 的 seccomp 加速。 |
| P1 | Application 预览边界 | 资格和发行计划中选中的应用不能用 `not_selected` 预览回执代替执行。维持正常应用、实际断言失败、预览和独立负向回放四种对照，应用判定与 Core 分开。 |
| P2 | Linux 日常用时 | 用真实产品改动观察 CommonJS、包外 SDK 编译、签名 Node 和生命周期测试。区分排队、冷缓存和热缓存。Push、PR、Integration、Development Full 的墙钟目标依次为 300、600、900、1800 秒。保留独立进程和资源回收检查。 |
| P2 | RC 职责交接 | 逐项核对下列清单。每项保留相同候选、来源、尝试的原件和独立回读结论。沿用已有历史对照。 |
| P2 | M0/M3 退役 | 仅维护现有专项、手工和 RC 调用。确认无剩余调用者且替代证据完整后再移除对应入口。 |
| 发行前 | 来源归属与发行准备 | 按上文发行范围核对库与链接来源、许可及再分发条款、SBOM、冻结制品及恢复行为。无发布演练不能代替发行审批。 |

<details>
<summary>剩余 22 项 RC 职责</summary>

- [ ] 锁定依赖与冻结供件的输入身份
- [ ] 默认运行时和 Installer 专用 CLI
- [ ] 各端 Loader、特殊启动控制
- [ ] 独立 SDK 复现和冻结配置
- [ ] 原生消费者特有平台断言
- [ ] 64 KiB 旧 Guest 独有报告及传递
- [ ] 旧环境中的断网重建与拒绝证明
- [ ] Windows 冻结安装、断网与恢复
- [ ] 应用集成、Onedir 与回滚
- [ ] 旧 Node 差分例外
- [ ] 持续执行、长周期和资源回收
- [ ] 分发包和嵌套包
- [ ] 链接来源、许可与再分发
- [ ] ABI 和公开符号
- [ ] SBOM 组件完整性
- [ ] 原件装配
- [ ] 候选和标签身份
- [ ] 完整校验和
- [ ] 旧准入的独有判定
- [ ] Foundation 与系统服务
- [ ] 特有启动与探针
- [ ] 独立发行审批与发布授权

</details>

## 历史 CI v3 验证范围与准入

[ADR 0015](../adr/0015-ci-verification-scope.md) 规定成本和风险的关系。下表仅记录旧提交的策略，前三档已从 M0 和 M3 移除。当前开发入口见上文。

| 档位 | 触发及适用范围 | 生命周期 / Mixed | 结果边界 |
| --- | --- | --- | --- |
| Fast | 普通推送和 main 增量执行 Linux SDK 快速集。手动 `fast` 可选 Linux M3 | 选中负载时 3/3 | 同头 PR 仅在重算后覆盖全部差异时可接管非主线推送 |
| Integration | 主线增量或手动 `integration` | 5/6 | Ubuntu 生产，Linux 和 Windows x64 实际消费。完整资格延期 |
| Full | 跨模块 JS、局部原生、平台适配及注册清单，或手动 `development-full` | 10/12 | 主要平台通用回归，其他平台相关差异和真实 64 KiB 代表用例。资格仍延期 |
| Product Qualification | 产品 PR、重大原生、资源、工具链、依赖锁、ABI、工作流、判定器、未知影响及 ci:full-replay | 单进程 1000/100 | 三原生、M0、独立离线重建、完整 Guest 和原件核验，失败不得降档 |
| Extended Platform Qualification | 手动选择 Darwin 架构 | 单进程 1000/100 | 仅选中原生平台的适用合同 |
| Release Qualification | 完整手动资格及发行验证 | 单进程 1000/100 | 五原生及原有完整资格，发行另核独立合同 |
| Endurance | 手动 `standard`、`extended`、`soak` | 1000/100、10000 或 3600 秒 | 仅所测负载。24 小时保留 `soak-24h` |
| Benchmark | 手动 `benchmark` | 首次启动与后续重复样本 | 固定供件和环境，不能授予资格 |

所有手动工作流都须在 Actions 明确选择受验分支。选择 M0 的 `qualification` 可从同仓分支启动完整独立回读。旧 `full` 和 `functional-full` 保留原完整功能路径，旧 `cross` 仍供跨平台诊断，不能据此跳过发行的独立回读。旧事件重跑使用原提交。标签只对携带该标签的新事件有效。每日 Full 保持暂停。

### 执行图和覆盖

- 统一计划绑定实际 Git 变更、双亲、受验树、工作流字节、锁、run 和 attempt。新增敏感路径、删除、改名和类型变化保守升级。缺失身份直接阻断。计划本身的 execution_status 是 not_run。
- M0 按 ARM64 原生页大小补缺，保留完整的 SDK 241 条和独立超时约束。M3 Guest 单独核验 65536 页、生命周期、混合、公用 API、checkpoint、mixed-c、参考端、终端及产品差异。
- M3 的 supply 和 oracle-inputs 完成后，early-guest 与原生消费者并行。pr-replay 重新取得原件，核对 Guest 绑定和结果，Qualification 继续独立复核五端。按实际目标分别记录时间。默认单进程严格回读，独立比较可在 `evidence_m3_native.py` 使用 `--replay-workers 2`，每次指定新输出目录。没有足够实测收益不扩大并发。
- 只读缓存、开发输出、资格原件和发行结论分开。必要项缺失、取消、失配或拒绝均阻断。开发通过不能消除资格欠项，任何档位都保持 `release_ready=false`。Windows Offline Trial 保留自己的候选身份和网络限制。

### 手动专项与回退

独立固定供件使用 `python scripts/quality_harness.py run --profile standard --supply SUPPLY --source-commit SHA --producer-sha256 DIGEST --directory NEW`。Linux 增加 `--loader LOADER`。生产者摘要来自独立选定的 endurance/report.json。把 run 改为 verify，追加 `--receipt-sha256 DIGEST` 回读。standard 按生命周期和 Mixed 顺序提供两个逗号分隔的摘要。单个子结果可用 `ci_evidence.py verify-harness` 只读核验，profile 使用 standard-lifecycle、standard-mixed、mixed-10000、soak-1h 或 startup。该入口不能签发准入。

若发现缺测、误准入或原件污染，暂停受影响准入。保留诊断，恢复受信旧版本的工作流、计划器、SDK 和读取器整组，在新测试合并树上使用原完整资格路径。可先用旧分支固定的 `full` 或原命令 `ci_m3_replay.py --mode functional --run-actual-64k` 做独立对照。不能把不同事件的结果移作新提交证据。已落地的后续产品规则须单独检查兼容性。

## 完整矩阵的供件与历史样本

默认 SDK 不启用 Crypto。M3 的 `supply` 统一获取一次锁定 npm 输入，预览构建与 applications 可共用。Ubuntu 使用 `qjb_preview.py build --node-crypto --check-builtins` 生成一次预览 Host。独立链接的私有故障探针只在 Ubuntu 运行，不随制品分发。失败归档排除预览目录中的所有 .com 和供件中的预览 Host，保留日志和清单。Ubuntu 封装 hash、aliases、vectors、subset 并记录参考摘要。只分发一个 `app-host.com`、四份 QJB 和清单。两端 startup 在验证 SDK、清单摘要和 Host 后，在临时目录用 Python 拼装应用，无需编译。每件 SHA-256 须与 Ubuntu 参考值相同，再逐个验证退出码、超时和输出。命令与日志在 startup 的 `lane.json` 和同目录原件中，失败阻断矩阵。该测量不签发正式资格，独立 Alpha.2 Windows 断网测试仍使用固定发行对象。

[历史双端演练](https://github.com/moorefu/qaplet/actions/runs/50044387769) 选择 engine、process、terminal、endurance。按相同组重放，36 个公开 C 构建中只需 10 个，双端各从 6 件下载降到 4 件。其余 26 个构建步骤当时合计 153 秒，npm 和 TypeScript 归档合计 4,637,297 字节/端。新包大小和墙钟仍待托管实测。

[五平台样本](https://github.com/moorefu/qaplet/actions/runs/50212645205) 中，M3 supply 和 portable-build 分别在第 472、610 秒结束，五对任务均有重叠。M3 Intel Mac 已在第 475 秒开始，运行 3296 秒，之后独立回读耗时 4403 秒。M0 另验 SDK、waker、socket、CLI 与页大小，权限、归档、目录和时限不同。维持两组并行。双端 Integration 也保留独立解包的 Linux 消费者，Windows 无需等待 Linux 执行或重新编译。

[Actions 表达式的字符串比较忽略大小写](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions)。候选工作流另传固定的 `QAPLET_VALIDATION_REF`。共享入口用 runner 的 `GITHUB_REF` 和 `GITHUB_EVENT_NAME` 逐字核对，缺失或不符时拒绝候选构建和回读。离线构建的 sudo 同样保留这些字段。

5.1.0 的补充 Windows 观察沿用 Ubuntu 构建的 `native-io.com` 和生产报告。在 Windows x64 的 NTFS 卷上执行以下命令，使用独立报告路径。它检查跨进程共享删除、回环 TCP/UDP、pthread 及私有控制台，不能替代原有 `run` 或计入 M0 原生矩阵。

```powershell
python scripts/native_io.py windows-abi --controlled-probe --build-report out/io/build-info.json --artifact out/io/artifacts/native-io.com --expected-os Windows --expected-arch x86_64 --report out/io/windows-abi.json
```

M3.1 候选的执行方式见[统一锁](input-lock.md)。M0、M3、SVC 使用同一 `fetch_locked_toolchain.py`，按锁选择精确的 Release asset 或 Actions artifact。保留原有工作流、缓存键和报告路径。Release 下载不发送认证头，Actions 原件仍需授权。`acquire-nightly.yml` 只做显式实验获取，不能作为正式缺件回退。

B 和 C 完成各自验收后均撤下六个工作流的候选授权。仅在历史检出 `e71e35c2` 或 `4ec3f1e3` 使用对应的[独立授权](input-lock.md)。当时 `codex/m3.1-cosmocc-5.1.0` 推送会触发扩展长测。下述 P0 候选不追改这些运行。固定输入、回读、集中推送前的双轴审查和显式晋级要求不变。工作流不接纳探针证明。

M3 回读时从固定提交提取 LF 快照，直接调用该快照的 `scripts/evidence_m3_native.py`，以 `--repo` 指定含 Git 对象的主工作区。来宾导出和执行使用同一源码根。在 Windows 混合检出中分别核对 TypeScript 夹具和无扩展名 companion 的字节，不能对原件或摘要做行尾归一化。

工程检查由 `tier-plan` 执行 `dev.py preflight`，核对已跟踪输出、语法和生成器。`portable-build` 的 `make check` 已包含公共工具合同和 x64 bootstrap。没有 Portable Build 时由选中的 Foundation 负责 x64 合同。ARM64 只重复主机相关合同和实际 C 编译。

## 小输出与可重放结果

只读状态观察复用已保留的 API JSON，不自行联网或重跑作业。新增入口接受原 REST
JSON、插件 structuredContent/content 包装以及单一 `-` stdin（最大 16 MiB）。
stdin 原件另存为报告同目录的 `*-stdin.json`；只输入 API 元数据，不输入凭据或下载引用。
所有新报告位于 out 下的新路径；输入原件不被覆盖。runs/jobs/artifacts 都须保留原 REST 的
准确 total_count，分页结果先收全再合并；只返回第一页或省略计数的简化 wrapper 不能证明完整。

```sh
python scripts/ci_evidence.py status --commit FULL_SHA --event push --branch main \
  --input-response out/api/runs.json --jobs-response out/api/jobs.json \
  --previous-report out/status-OLD.json --report out/status-NEW.json
python scripts/ci_evidence.py select-artifacts --commit FULL_SHA --run-id RUN_ID \
  --manifest out/api/artifacts.json --artifact-name EXACT_PLATFORM_NAME \
  --report out/artifacts-selected.json
python scripts/ci_evidence.py finalize --commit MERGE_SHA --reviewed-head REVIEWED_SHA \
  --pull-response out/api/pr.json --main-response out/api/main-ref.json \
  --input-response out/api/main-runs.json --jobs-response out/api/workflow-1-jobs.json \
  --jobs-response out/api/workflow-2-jobs.json --report out/main-completion.json
```

status 首次显示有限状态，后续只显示变化；待运行、失败、缺工作流及缺 jobs 保持可见。
只有完整覆盖所选 run 的 jobs 均结束且无失败才显示 all_success=true。已完成
作业无需重复取大响应；仅待运行的 run 刷新 jobs。未变化可直接复用上次收据。
制品精确按全名选择，歧义还需 `--artifact-id`；不使用平台前缀匹配。
selection 可交给既有 fetch-actions，继续原 ZIP/provider/内容验证。
finalize 另需本地已取得合并提交，核对 reviewed head、双亲合并与相同 tree、main ref、
提交所声明的全部 push 工作流和完整 jobs 响应。每个工作流 jobs 都要传入；取消、失败、
缺失和必需 build 未成功均拒绝。收据只表示该 main 的 CI 收口，始终不签发正式 M2 或发布就绪。

GitHub 插件取得 API 结果后先保留原始 JSON，仅将判定字段返回会话。`scripts/ci_evidence.py runs --input-response <saved-api.json> --commit <full-sha> --report out/ci-runs.json` 只过滤已保留结果，不发网络请求；输出不展开 repository/actor 等大对象。成功完成的 run 以该收据复用，状态变化或显式刷新才重新获取。

`ci_evidence.py fetch --manifest <archives.json> --output-dir out/collected --report out/collected.json` 显式获取或导入归档；`verify` 用相同参数完全离线重核缓存与解包字节。manifest schema_version 为1，artifacts为非空数组，每项包含唯一的 id/name 和 archive：精确 sha256、size_bytes，以及缓存缺失时的 path或url（二选一）。url使用插件提供的下载地址；工具不读取Git凭据、不向重定向附加认证，收据不保存签名URL。输入选择文件应放在忽略的out下。

```json
{
  "schema_version": 1,
  "artifacts": [{
    "id": 123,
    "name": "producer-COMMIT",
    "archive": {"sha256": "64位小写摘要", "size_bytes": 12345, "path": "original.zip"}
  }]
}
```

普通 fetch 缓存固定为主工作区 `.cache/downloads/ci/<name>.zip`；fetch-actions 用 `<provider-artifact-id>-<name>.zip` 区分同名不同 run 的原 ZIP，离线 verify 沿原 receipt 的 archive.path 重核。旧缓存和收据路径保留，已有坏缓存立即失败。每个交付文件检查CRC，拒绝越界路径、symlink、大小写重复和超限解包，重复验证同时拒绝已修改或额外文件。临时下载/解包目录在失败后清理，既有解包目录的错误字节保留。收据含原归档与逐文件摘要、物理root，可作为Core manifest的transports输入；原报告中的路径保持不变，显式path_mappings负责迁移。collection报告使用checkout的out下、解包目录之外的独立文件；目标检查未完整成功或发现与输入/交付字节碰撞时，只在终端报告错误，保持原字节。

`ci_evidence.py summarize --input-report <report.json> --report out/summary.json` 按已知schema/report_kind提取计数和清理事实。汇总明确 evidence_verified=false，不能代替完整consumer或新的OS执行；deep producer缺ci时保持null，Job supervisor从facts.cleanup读取。完整结果写报告，终端只显示短摘要。

SDK (`qaplet-sdk`)、M1 gate (`qaplet-m1-evidence`) 和严格回归也支持小摘要：保留产品/SDK/配方身份、实际测试计数、必需/可选缺口数量、有限失败片段；不展开 commands、raw logs 或完整 evidence_index。报告文件保留最多八项失败/缺口/制品样本。

### 即时引用下载

已有 provider catalog 时，使用 `ci_evidence.py fetch-actions --manifest CATALOG --repository OWNER/REPO --commit FULL_SHA --run-id ID --output-dir out/collected --report out/collection-NEW.json`。`--artifact-id ID` 可重复以显式选择子集。工具校验 provider 的 run/commit、原 ZIP digest/长度/expiry，逐件向固定 GitHub API 取得引用并立即开始下载；引用只在内存中存在。已有 `GITHUB_TOKEN` 仅发送给固定 API host，下载重定向不携带认证。单件下载 401/403/410 最多刷新一次引用，失败和后续成功各留一条 attempt，不重试坏摘要/CRC。没有可用 API 读取授权时保留失败，沿用插件取得本地 ZIP 后的普通 fetch 入口。

collection 必须使用新报告路径，保存全部失败尝试。成功报告中的 `artifacts` / `local_manifest` 仅含已验本地 archive.path，可直接复用普通离线 verify；原 catalog 保留安全的 API 地址，签名下载 URL 和 token 不写入输出。测试允许显式 literal loopback HTTP API，始终不携带 token；生产 API 固定为 `https://api.github.com`。

## Cross / Full（保留的诊断和完整功能路径）

CLI 相关 Cross 和所有 Full 设置 run_cli：Ubuntu portable producer 执行现有
`sdk.py cli-consume`（完整 Linux CLI 与受控正负回归），Windows 使用同包中的 CLI
制品执行 `sdk_cli.py`，失败日志总是上传。共享 CI 合同拒绝缺失、跳过或容错接线；
其它宿主继续原 SDK/产品矩阵。

`m0.yml` 保留原 workflow 身份。共享 `scripts/ci_tiers.py plan` 从实际 event/ref 与调度输入
选择层级，并输出可重放的 JSON 与 GitHub outputs；计划中的 `status=pass` 只表示选择有效，
`execution_status=not_run` 和 `evidence_verified=false` 不表示执行通过。

[Profile V2](../plans/qaplet-ci-execution-profile-v2.md) 已在验证分支和草稿 PR [实跑](../reviews/qaplet-ci-p0-hosted.md)，P0 经 #12 合入。执行边界如下。

| 入口 | 本次执行 | 仍需证明 |
| --- | --- | --- |
| M0 手工 cross | 诊断，不能降低已知风险或签发 Full | 缺少真实差异时仍欠完整资格 |
| M0 手工 full 或 functional-full / RC tag | Full + M3 五原生，长期资格另行手动验证 | 固定提交、独立严格回读；发行另判，不能替代 M8 24 小时 |
| M3 单独手工 native / native-and-soak | 仅 M3 原生 / 加双端扩展，保留原有手工入口 | 不能单独替代 M0 或授予资格 |

M0 只响应上表中的手动档位和候选标签。普通开发反馈由 Core CI 负责。
要重放历史 Fast、Integration、开发 Full 或定向供件的计划和摘要，请检出对应的原提交，使用当时的工作流与读取器。
短测和部分矩阵不能作为正式资格。M3 仍从 Ubuntu 封存 SDK、启动器、公开 C 消费者、C9 和耐久 Host，
并按锁供应签名 Node、npm 和 TypeScript。原生与 Ubuntu 离线重建并行，Full 仍须核验后者的原件。

M0 保留 `build` 作为 always 最终检查。选中 M3 时，`m3-gate` 与 build 从实际事件、检出提交和锁重新计算选择，核对输出并传递同一 plan_id。选中 Job 非成功、缺少所需供应 ID、Full 缺离线或 Core 等均不通过。page-gap 按真实缺口判定。用 `ci_tiers.py gate` 或 `m3-gate` 加 `--needs-json FILE --commit TESTED_SHA` 和原事件名称、ref 离线复验。托管运行必须用 `--event-json` 选择留存的 `plan.json`，以重算原事件、运行编号与 attempt 绑定，并在实际受验提交的干净检出核对树。单独的事件 JSON 缺少托管身份，不能重现托管门禁。PR 传被测合并 SHA。复验只判给定数据，不认证来源。

完整资格 PR 的 `pr-replay` 使用只读 Actions 权限和 `ci_m3_replay.py`。只接受同仓库的 `refs/pull/N/merge`，核对受测 Git 对象的两个有序父提交、事件、PR head、run 和 attempt。分支路径仍要求 catalog 与受测提交完全一致。完整回读核对 6 件供应与输入及 5 对原生归档的 provider、摘要和长度，调用原 `evidence_m3_native.py` 逐项复验五原生和连续性。高风险 PR 的 functional 模式另需下列真实来宾。原 extended 回读仍要求两件扩展归档和双端各两项耐久。门禁同时核对计划和实际回读模式。缺原件、错父提交、过期、fork、错 attempt 或任一读回失败均阻断。手工 M3 仍欠 M0，手工完整资格和 RC 仍须独立回读。计划与 Job 成功不能代替原 ZIP、逐项严格回读或发行授权。

若打开、重新打开或同步中的开放 PR 事件明确给出 `merge_commit_sha: null`，通过同仓只读 Git API 获取 `git/ref/pull/N/merge`，逐字保留事件及 ref 响应。在线和离线都要求 ref 名、仓库 URL、commit 类型、对象 URL 与受测 SHA 完全相符，并验证双亲。ref 已移动、响应缺失、事件缺字段或非空值冲突时均阻断。分支和标签不接受此补件。

原生矩阵的独立回读使用 Ubuntu 24.04。Full 的回读沿用 M0 页大小补测的 Ubuntu 22.04 与同一 QEMU 安装命令。两处都按 `guests/arm64.lock.json` 校验实际 QEMU 6.2.0，版本不同即阻断。SDK 和原生供件的构建镜像不变。

定向差分结果同时留存该目标的 Node 可执行文件。严格回读归档含目标选择、各矩阵报告、读取器双流及阶段收据。预检错误保留异常类型、源位置和适用的 HTTP 状态，不记录下载凭据。两份 64 KiB 选择及逐项原件按路径、摘要、长度和报告 ID 复核。

两份计划在 `event_inputs` 中保留重算需要的差异端点、默认分支或调度输入。离线可直接将原计划 JSON 作为 `--event-json`，传相同 `--event-name`、`--ref` 及原 `--needs-json`。读取器用原提交重新计算摘要，Actions 门禁只接受实际事件。RC 的 M3 计划归档还保留原始 `push-event.json`，对标签回读另传 `push_event` 的绝对路径、长度和 SHA-256，并提供可按原名解引用的真实 Git 标签。只有 `v*rc*` 和 `v*RC*` 匹配的标签推送适用。分支原件仍使用原合同。同仓 PR 的独立严格路径绑定经授权的仓库身份，不接受 fork 或无有效双亲的提交。

高风险 PR 使用现有 QEMU、`guests/ci-inputs.json` 和补充数据提交 `d656f4423fc8db0e676cbac9d3a95d7a84b1860b`。后者只含 20 件 ARM64 观察器与库的锁定输入，复用基础提交的 libc 和更新索引。两个现行 [Python](../../guests/arm64-m3-python.lock.json) 与 [Oracle](../../guests/arm64-m3-oracle-libraries.lock.json) 锁保持不变。原脚本作为来源核对，不在宿主执行。新选择在 `guest-support` 下按原摘要物化，`guest-bindings.json` 记录与只读原件的对应。全部来宾及严格回读在同一 Ubuntu 文件系统执行。

`ci_m3_replay.py --mode functional --output-dir out/m3-replay --run-actual-64k` 验证同次供件，在同提交 LF 快照中调用 `qualification_guest.py`。九条轨迹包括单进程生命周期、混合、公开合同、checkpoint、mixed-c、TTY、两侧应用和签名 Node。公开轨迹在公开合同与差分中复用同一原件。两份来宾清单、五原生与原有 M0 Full 全部适用。未选择、缺件、读回矛盾、错误身份或报告 ID 冲突均不能通过。M0 的实际 64 KiB 结果不能代替这四组 M3 补充。手工回放入口和原件格式见[证据合同](evidence.md)。

恢复输入缓存之后仍无条件执行原件 SHA/长度、源码、完整 toolchain tree 与 helper 验证。
cache key 绑定统一锁原始字节，不使用宽松 restore prefix；只有可信默认分支的 push、schedule、
manual run 且所有验证成功才可 save。PR（包括同仓库 PR）不能写可信 cache。fork PR 只使用
Actions 提供的只读 token 与可读缓存，不依赖第三方 secret；固定原件无法取得时保留失败原因，
不能选择 rolling Nightly。长期原 ZIP 镜像仍为 06 的 `missing_resource` 发布门禁。

所有执行通过共享本地 CLI，workflow 仅负责调度、安装执行依赖与分发。每个 job 的证据即使失败
也上传。完整 Core 的 manifest、原 ZIP transport、日志和 producer/consumer 身份仍由既有只读
consumer 判定；startup Cross aggregate 不等于完整 Core。

## M3 分支验收

`m3-acceptance.yml` 由 M0 按当前事件调用，也支持手工选择。选中产品验证时，Ubuntu x64 为同一提交构建一份
SDK、M0 探针、原生加载器及所选包外消费者。供应拆为三个独立归档。
`m3-ubuntu-sdk` 包含 `sdk/` 内的文件。`m3-ubuntu-c-supply` 包含 `execution-c/`、`exit-finish-c/`、
`process-diagnostics/`、`util-console-c/`、`checkpoint-c/` 与 `abort-engine-c/` 中的所选目录。`m3-ubuntu-supply` 包含其余供应文件。原生目标与扩展耐久
以当前 run 输出的三个 artifact ID 下载，在 `out/m3-ci/supply/` 恢复原路径。脚本复核提交、
recipe、SDK ZIP、APE 和所选加载器，恢复需要的执行权限，并按
实际宿主 OS、CPU、执行架构和页大小签发每条路线的收据。

| 路线 | 运行范围 |
| --- | --- |
| 公开兼容与历史 SDK | 五个目标实际执行 M0 startup 和旧模式 SDK 用例 |
| 历史公开 C9 循环 | Ubuntu 用同次密封 SDK 构建独立公开夹具。原生 Linux x64／ARM64 和 Windows x64 各执行 1,000 次生命周期和 100 次混合，逐项回读原始计数、资源基线和清理屏障 |
| 包外公开 C 检查点 | Ubuntu 用同次密封 SDK 编译两个消费镜像。五个原生目标消费相同镜像和 JS 夹具，逐项回读实际命令、退出和三个标准流 |
| 包外公开 Path/URL C | Ubuntu 从本次密封 SDK 生成一个无故障注入的消费镜像。五个原生目标重放五项公开所有权、预算和退役合同 |
| Node 原生循环 | 五个目标分别执行 1,000 次生命周期与 100 次混合资源，再只读复核实际屏障与资源退休 |
| 固定 Node 差分 | 五个目标执行现有公共 CLI 差分套件并重读实际原件，原版档案由 Ubuntu 用固定 release key 验签 |
| Qaplet 公开 CLI | 五个原生目标验证专属 API 形状、额度与选项拒绝，按当前供件绑定真实命令和原始文件 |
| 原版 Commander CLI | 五个目标以同次密封 CLI 运行 12 项固定场景。Ubuntu 核验原版 npm 归档与 registry 元数据，原生目标离线物化、执行并重读原始证据 |
| 额外耐久 | 手动选择 `native-and-soak` 后，Linux／Windows x64 各执行 10,000 次混合及单 OPEN 应用至少一小时 |

五个原生目标的 `--current-ci` 默认运行 `stream-contracts`，覆盖 Stream 标识、两种模块格式的 Writable 和 Readable 生命周期。
独立回读核对每个用例的有界标准流、过程清理和逻辑结果文件。已封存的 `3b80bd4` 和 `2ee7df9e`
供件按各自固定配方保留原套件清单。使用新供件的当前 CI 收据须包括 Stream 套件。
五个目标均运行同步文件固定 Node 差分。两个 Darwin 目标从密封的数字 flags 夹具衍生同一份应用，
仅替换 XNU 的四个 flags 数值。回读从原夹具重建并核对解析后的套件及实际应用字节。两种 macOS
的执行结果以各自的原生收据为准。当前 CI 的目录元数据套件保留真实链接及取消原件，Linux 另保留
非特权 DAC 观测。封存的 `9127de4` 不含同步文件套件，`1905201` 的清单仅在 Windows 和两个
Linux 目标包含该套件。

Ubuntu 从同次密封 SDK 构建同步文件和执行控制的包外 C 消费镜像。五个原生目标运行这些镜像，
分别以选择中的 `sync_files_c` 和 `execution_c` 回读原始 `lane.json`。

当前 CI 执行 process 套件中的 21 项现行合同，并以独立的当前 process identity 夹具核对已声明的 exit 和 stdio。
Promise constructor 套件按能力目录的适用平台执行，目前为 Linux x64。
差分按用例保留旧 process、CJS NUL、Promise constructor 和 Windows 慢管道 Console 的
差异及原始状态。慢管道夹具要求两端各以 0 退出，stdout 均为 131,073 个固定字节。
Windows 原版 Node 的回调轨迹为 `ready,return,callback`。Qaplet 和 POSIX 原版 Node 的轨迹为
`backpressure,return,drain,callback`。读取器按实测平台和原始 stderr 字节逐侧核对，并在
Windows 收据中保留两条轨迹。旧用例的结果由其原 fixture 和时序要求重放。
定时器和长等待的原件记录监督器同一单调时钟上最后一次观察到子进程仍在运行和首次观察到退出的时间。
长等待要求超过 30 秒时仍观察到子进程。定时器按监督上限核对仍在运行的观测，退出采样与日志归档各自有独立时间边界。
异常事件套件覆盖六个公开 CLI 场景。读取器从两端各自的原始事件文件复核事件顺序、错误字段、
对象身份判断和退出结果。错误通道夹具同时核验故意缺失的输入，公开 C 与受控探针另行留证。

包外退出与自然完成 C 通过 `exit_finish_c` 回读。Ubuntu 用同次密封 SDK 构建普通退出、分配故障和
自然完成三个 Host，原生目标使用同一镜像。强终止合同要求固定 Node CLI 差分和包外 C 的纯 JS
保留存储观察均通过。退出资源合同逐项核验实际执行者释放、stop、引擎额度、分配拒绝、
close 和第二个 Runtime。同步门禁与受控分配留有独立原件。自然完成的 held 与未结算入口
钩子异常各由其对应 Host 原始记录和固定生成夹具独立计分。

Qaplet 专属用例用同一次 Ubuntu 供应的 CLI 单独执行，结果由 `product_cli` 原件读取。
每项核对夹具、进程监督、实际退出和三个标准流，读取 Readable 额度确认文件并检查拒绝的文件流选项未创建目标。

实际 Node 可执行文件和差分原件一起上传。真实终端、其他应用和专用 SDK 路线继续
由第 43、44 票追踪。作业失败仍上传已落盘的报告和原始流。GitHub 的耗时或作业成功仅作为该
路线的执行记录。原始 ZIP／provider 和适用目标齐全时，由正式验收读取器统一判定。
历史 C9 原件通过同一供应上传，包含编译输入、两个架构的 SDK 归档、原始打包输出和 APE 审计。
Linux 逐字节核对标准输出与进度文件。Windows 直接执行 PE 生命周期，混合循环通过 ConPTY
控制器执行并核对原始参数文件、子进程进度和退出清理。独立的终端流必须有指向所选 APE
绝对路径的窗口标题和末尾的显示光标序列。读取端以匿名管道的 `ERROR_BROKEN_PIPE` 确认 EOF，
其它读取错误进入原命令的 error 和 stderr。Windows 原生观察器的进程与线程标识在各次采样间
一致，句柄与线程数以预热后的实测值为基线。混合进度和最终记录按夹具轮换顺序核对三种结果，
100 次应分别为正常 34、取消 33、错误 33。任一循环失败时保留两次执行各自的原始记录。
收据覆盖所选 C9 运行，历史 M2 矩阵仍有独立正式门槛。

包外 C 检查点供件保存密封 ZIP 中实际使用的两个 CPU 静态库、公开头文件、C 源码与 JS 夹具，
以及编译、重打包和 APE 审计原件。原生作业使用固定加载器或 Windows 直接 PE 路径。
平台矩阵通过每个目标选择中的 `checkpoint_c` 读取原始 `lane.json`，严格核对普通 17 项独立结果。
两个受控实际执行者门禁和两个分配失败探针各保存独立运行结果，普通 17 项的通过数按公开用例统计。

Path/URL C 的原始记录通过选择中的 `path_url_c` 读取。每个目标选用本次供件中相同的
C 镜像、公开头／库和五份 JS 夹具，逐项核对直接执行的参数、标准流、公开预算快照和退役标记。
普通项覆盖配置路径额度、紧原生额度下的实例路径查询、cwd 隔离、pending URL 图保留至关闭，
以及构造参数转换期间的 stop 首因。受控有限堆预检、实际引擎堆拒绝和 GC 独立留证。
真实 Windows 按盘符和 UNC 访问继续使用各自的原生夹具。
Windows Path/URL 的独立 `oracle --suite tests/fixtures/node-path-url/oracle-suite.json`
保留普通差分结果。缺少与 SystemRoot 不同的实际盘符或同目录 localhost UNC 共享时，
`08-windows-current` 独立记录为 `not_run`。当前 CI 仍要求两个后端的实际原件。

Abort／EventTarget C 通过选择中的 `abort_c` 回读八个独立用例的原始执行记录。Ubuntu 从密封
SDK 的公开头、静态库和 C 源码链接一份消费 APE，五个目标使用同一镜像及八份 JS 夹具。
普通项确认监听／timer 额度、owner 交付、实例隔离、停止、关闭和自然结束后的资源退役。
受控引擎探针通过独立的 `abort_engine_c` 选择。Ubuntu 分别构建无包装的公开 C Host 和仅包装
`JS_ExecutePendingJob` 的 GC Host，五个目标使用相同供件及各自的原生启动路径。
有限堆用例核对真实内存拒绝、首因、用户回调抑制与资源退役。GC 用例核对 WeakRef 保留和
释放及公开计数。受控 GC 证据只说明指定引擎条件下的生命周期。

包解析 C 通过 `package_c` 回读 16 项普通用例。Ubuntu 从同次密封 SDK 构建无故障注入的 C Host。
五个原生目标使用相同镜像与 JS 夹具。逐项核验完整命令、常规文件标准流、进程回收、写入历史和最终文件图。
缓存额度用例在普通缺失后逐步增加原生压力，验证长路径命中报告额度错误、短路径命中仍可用，
以及释放压力后恢复原对象标识。真实 OS 包路径有专用的原生验收记录。

包解析受控分配用例 `13-c-fault` 通过 `package_controlled_c` 单独计分。Ubuntu 从同一密封 SDK
链接带 `calloc` 包装的 Host，并保留双架构符号审计。五个原生目标执行同一镜像。
回读核对常规文件标准流、完整夹具和写入历史、宿主进程回收及公开 C 断言的结果标记。
指名故障必须实际返回 NULL，且 `QAPLET_MEMORY_LIMIT` 在尝试停止后仍为首因。
Host 同时验证用户回调抑制和 Runtime 关闭、静止及销毁。

`m2_tty_terminal.py` 纳入 SDK 和 M2 TTY 配方。此读取器变化将改变新构建的配方身份，
并影响使用该读取器的消费者源身份。旧 Ubuntu SDK 与夹具的本地复验保留其原供件提交和配方。
GitHub 同运行复验须使用新提交的 Ubuntu 供件和对应的原生作业。

分支推送根据共享计划选择定向反馈。`native-and-soak` 的 GitHub 手动输入在工作流进入默认分支后可用。
[GitHub 手动运行条件](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manually-run-a-workflow)

Full 的 `seal-offline` 在实际 pair 成功后重新核对 recipe 与 helper 原字节，保留四个 helper 比较
原件并生成 identical recipe receipt；这一步只准备 transport。`collect-actions` 只读取当前 run 的
相同 commit 制品，下载原 ZIP 并核对 provider SHA-256，再复用 `ci_evidence.py fetch` 检查 CRC、
路径与解包内容。鉴权只发往 GitHub API；下载 redirect 不携带 token，不保存 token 或签名 URL。
PR API head 与实际 merge commit 分别保留，消费者仍绑定实际测试的 merge commit。
`manifest` 保留显式原路径映射、原 ZIP/provider ID 与必需 producer/native/guest/offline 选择，
然后 `core_gate.py evaluate` 执行原完整合同。缺必需 report、错误 commit、坏原件或失败 probe
不能以空 manifest、计划状态或下载成功替代。

特权 producer 前先由 runner 创建 `out/m0/offline`；sudo 仍只执行 namespace setup，worker
降权运行实际构建，原报告由 root 写入。随后非 root seal 可在该 runner-owned 父目录新建 receipt
与 transport，避免对仓库/缓存做递归 chown/chmod。可用 `QAPLET_CI_POSIX_UID` / `_GID` 在 Ubuntu
root controller 显式运行对应 CLI 合同：实际 namespace preflight 与 `setpriv` 非 root receipt writer。

### 分区原件的本地回读

按原 provider catalog 选择同一 run ID、目标、提交和 attempt 的
`m3-native-<target>-<sha>-<attempt>` 与 `m3-native-oracle-<target>-<sha>-<attempt>`。
在上述本地归档 manifest 中填写两个原 artifact ID、全名、本地原 ZIP 路径和 provider 摘要及长度。
先保留对应的 provider catalog 和原 ZIP，再建立单个原生物理回读目录。

```sh
python scripts/ci_evidence.py stage-m3-native --manifest out/native-archives.json \
  --output-dir out/native-replay --report out/native-staging.json \
  --max-unpacked-bytes 1073741824
```

主 ZIP 按原相对路径展开。补充 ZIP 的 `package-cache-files/oracle/` 与
`module-format-os/oracle/` 归入同一物理目录的 `out/m3-ci/results/`。工具逐件核对原 ZIP
摘要、长度和成员 CRC，拒绝目录别名、重叠和已有回读目标，保留输入 ZIP 和原始收据路径。
运行 `m3_native_matrix.py evaluate` 时，将原生收据的 `out/m3-ci/results` 和本地 Node
可执行缓存路径映射到此目录的对应子目录。目录归属检查需要回读树里的物理子目录。

独立的 `m3-oracle-inputs-<sha>-<attempt>` 提供签名获取收据、校验原件、原版 Node 归档和
生产者 checkout 中的 `toolchains/node-oracle.lock.json`。选择中的 `oracle_acquisition`
指向独立签名收据，并将该收据的原 producer 路径映射到此归档中的对应成员，包含锁文件。
两个分区路线各自的 acquisition 副本随原生分区恢复。Buffer NaN 路线同样复核独立签名原件。老归档缺少新成员时保留原 ZIP，
按原收据摘要复核对应冻结源码提交中的锁文件。暂存收据只记录归档传输。

## 显式固定 guest 输入供给

实际 guest 在既有期限内每秒记录有界宿主 load/memory/cgroup 和直接子 QEMU 进程样本，
保留 `host-resources.ndjson` 及摘要。观察器缺权限/字段或输出失败只记录 limitations，
产品结论及各 profile 的期限均沿用自身判定。尾部 kernel soft lockup 和最后开始的用例
用于诊断，根因仍待证。[独立票 07](../../.scratch/qaplet-ci-retro/issues/07-kernel-soft-lockup.md)

实际 64K page job 可显式消费同仓库固定输入供给。`guests/ci-inputs.json` 绑定原
`guests/arm64.lock.json` 的完整长度/SHA 与独立 data-only 提交；`guest_inputs.py plan`
只输出经过格式检查的完整 commit，第二次只读 checkout 固定到
`.cache/guests/supplied`，不持久化凭据。数据提交只含当前 65536 profile 的七件
公开上游原输入及 manifest，不合入产品源码，也不属于 Release 或长期公开镜像。

```sh
python scripts/guest_inputs.py import --source-dir .cache/guests/supplied \
  --source-commit FULL_SHA --cache .cache/guests --page-size 65536 \
  --report out/page-gaps/65536/supply-import.json
```

入口在独立暂存目录复用原 `arm64_guest.py verify`，校验当前锁、完整成员、全部
SHA/长度、真实 gpgv 签名及 InRelease→Packages→package 关系后才发布 canonical 输入。
额外/缺失成员、错误 manifest、路径别名及坏既有输入都拒绝，既有正确字节保留。
供给原件和目标不重叠，报告不得覆盖它们。收据记录固定 data commit、manifest、
每件来源/目标身份、原 URL、签名原日志与 `imported` / `existing-verified`。
来源说明为已验签既有缓存传输，不能称为本次 HTTP 获取。

随后仍执行原 fetch、prepare 与当前产品的实际 guest；fetch 缓存命中不表示新 HTTP 200。
4096 profile 继续原获取入口。fork/token 按同仓库普通只读权限读取；固定 data commit
不可读时 checkout 保留真实失败，import 保留 `missing_resource`，不依赖第三方 secret
或可信 Actions cache 写入。导入成功不等于实际 64K、SDK、Core 或 M2 验收通过。
实现及本地证据见[固定输入供给验证](../../.scratch/qaplet-m2/guest-input-supply-validation.md)。

## CI skeleton

`.github/workflows/foundation.yml` 用 JSON 表达 YAML，便于在无第三方 Python 包的本地环境解析。`make check-ci` 检查触发器、只读权限、共享命令、失败时上传证据及 ARM64 编译与 x64 互斥路径，并验证静态检查先于编译和合同测试；同时用 `build_ape.py check-ci` 委派共享 tier 合同检查独立 `m0.yml` 的分层选择、可信 cache、固定输入/构建/分发合同，拒绝测试 job 再编译。没有执行 Actions 服务端校验或 actionlint。

提交前在 Ubuntu 运行 `make check`。Windows/WSL 差异由普通用户上下文的对应验证命令采集，并分别保存报告；其他平台消费 Ubuntu 已构建制品。受限上下文仅补充可见范围内的证据。WSL 不可用负向用例用显式不存在的 `--wsl` 隔离；其回归位于 `tests/contracts/test_foundation.py`。

bootstrap 编译矩阵仅含 Ubuntu runner，compiler 使用 PATH 中的 `cc`。静态检查拒绝非 Ubuntu 编译行及开发机编译器绝对路径；Ubuntu 本地 `CC` 仍可显式使用绝对路径。历史 Windows GCC 配置修复保留在验收记录中，当前不再调度 Windows/macOS bootstrap 编译。

启用的 `bootstrap` job 在 Ubuntu 上做环境盘点、真实 C 冒烟和合同回归；doctor 的 blocked 允许继续，测试失败则阻断。报告与原始日志即使失败也上传。runner 页大小来自实际 OS 查询，不能从镜像名推断。该 workflow 名称和 artifact 均标为 bootstrap；其他平台的产品/SDK 验证由对应 workflow 消费同摘要制品。

[运行级成本与工作流迁移清单](ci-workflows.md)记录了各项检查的消费者和保留原因。独立 SCM 和 Job 仍使用各自的 Windows 应用制品。

## CI 查询与故障定位

### 重跑与长周期命令

失败作业重跑时，Core 收集保留完整 provider catalog；同一名称选择最新 created_at/ID
的原 ZIP，不回退旧成功报告，过期、错 run/commit、坏摘要和新失败仍失败。
效率观测保留继承作业的历史执行量，新增 queue/未执行观察区间记 null，避免将新 job
记录的 created_at 与旧 execution 时间相减；不把继承执行再计入本轮 Runner 成本。
未启动且无 steps 的新 job 若由 API 给出反向起止时间，其观察时长记 null 并附
timing_limitation，不计入 workflow span；原始 API 保留。实际执行/步骤的反向时间仍拒绝。

guest 通用 `--command-timeout` 为 1–60 秒。普通 QEMU 路线最多 900 秒，命令 manifest
可用整数 `timeout_seconds` 声明 1–300 秒的有界看门狗，实际 shell 和报告使用该值。
SDK 权威 catalog 为 `qaplet-host.m2-process-js-cycles` 的真实 1000+100 周期声明 300 秒。
Fast Linux 和 Cross 原生 SDK 为 `qaplet-host.m3-cjs` 的 1024 个 Runtime 创建、CJS 执行、
关闭及销毁周期声明 180 秒。实测 Darwin x86_64 原生执行对此命令使用 360 秒。
M0 `native-startup` 的 `macos-15-intel` 作业允许 25 分钟，其它四个 runner 允许 10 分钟。
Intel 作业在 25 分钟内运行完整 SDK 目录，241 项中的 240 项通过，CJS 命令在原 180 秒期限
触发强杀。历史报告由相应提交的验证器按原期限读取。
[GitHub 作业](https://github.com/moorefu/qaplet/actions/runs/46448581035/job/141958129974)

实际 64 KiB SDK 路线使用 `--sdk-64k`，整个 QEMU 的期限为 2,400 秒。该 profile 对锁定的
`qaplet-host.m3-cjs` 命令使用 1,800 秒。`sdk_guest.py export` 将时限写入 manifest，
`sdk_guest.py import` 回读实际限时、退出码、输出和完整执行记录。消费者拒绝报告自行
扩大预算、超时、强杀、错误输出或未完成周期。这些数字度量验收用进程的外部看门狗，
Runtime 自身执行与清理按公开配额验收。托管 64 KiB SDK 的其它 240 项通过，CJS 在
原 1,200 秒时限触发强杀。[GitHub 作业](https://github.com/moorefu/qaplet/actions/runs/46437511197/job/141929438863)
原始 transport 读取器只对精确的历史 runner 摘要和长度使用原 1,200／1,800 秒时限。
历史 SDK 完整验收使用对应提交的工具和供件。早期超时原件按各自输入保留。
来宾在密封 journal 中记录实际启动的 `/init` 摘要，消费者将其与保留的脚本字节核对。
主机资源诊断仍只采样约前 900 秒。

1. 先按待验证的提交 SHA 找到对应 run，读取 status/conclusion。run 已 completed/success 即完成成功核验；将 SHA、run 链接和结果写回任务证据。
2. run 失败时读取 job 摘要，定位失败步骤，再读该 job 的日志。日志只有 blocked/摘要时，从已上传的 artifact 读取具体 reason 和原始命令日志。
3. 插件传输失败先做一次有限重试，仍失败就报告查询暂不可用。GitHub 404 与账号登录状态分别核验；读取当前身份和仓库可见范围后再判断是否需要用户重新授权。

每次只返回判定所需字段和失败片段。保留已取得的 run/报告对象供后续解析；只有重新运行、状态尚未结束或用户要求刷新时才再次查询远程。

## 本地快速入口、复用与效率观测

`make check-fast` / `make test-engine` / `make test-loop` / `make test-work` / `make test-process` / `make test-tty` / `make test-ci` 委派 `dev.py check-fast --profile …`。原 pinned Makefile 字节保持不变，GNUmakefile 包装提供快捷目标。首次没有匹配供应时只从已验 root 缓存构建；不主动 fetch/QEMU。匹配供应可用 `--supplier-report FILE --supplier-dir DIR` 显式指定，坏或未完成缓存拒绝，原失败保留。TTY 产品未实现时返回 blocked。`--plan` 无执行成绩。

`dev.py check-fast` / `local_check.py` 在真实执行前自动读取主 `.cache/build/local-check-results/` 的一个成功报告指针；key 绑定精确 SHA、产品 recipe、选中测试合同、OS/架构。指针只用于定位，每次仍复用既有 `ci_evidence.reuse` 重核原成功执行、SDK/ZIP、完整所选 catalog 与 raw logs，默认有效期 24 小时。没有指针不扫描历史 out；可用 `--reuse-report FILE` 显式选择原件。命中时 `execution_status=reused_previous`、新产品执行为 0，原执行/producer/CI/平台/时间保留；miss/reject 留在新报告后继续实际执行，不重写原失败或原报告。该复用只适用于原开发合同，不签发新 OS、Cross、Full 或 Release 成绩。

CI Fast 在任何输入获取之前执行同一 CLI 的 `--reuse-only --reuse-actions`：只读查询同精确 SHA 的成功 M0 run（至多三个成功 run；每个 run 按原 catalog 顺序尝试最多三个未过期同名 provider ID，当前重跑可取上一次成功 attempt），沿既有 fetch-actions 检查 provider run/commit/expiry、ZIP digest/长度，再 offline verify 全部解包字节，并复验原 SDK/进程日志。默认网络预算 30 秒，单次 metadata 请求至多 5 秒；超时、无权限、过期、缺件或错身份保留拒绝并回落实际获取/编译/执行。同一 run 重跑产生的同名不同 ID 逐件复验，不因重名拒绝整个 run；过期和失败候选分别保留 ID/拒绝原件，再尝试下一件。原 artifact 的 SDK、日志、provider 和 ZIP 随新报告保留；路径映射只在内存使用，不改原件。没有有效证明不会跳过所选行为，复用不扩大可信 cache 写权限；命中不 save 输入 cache。token 只发固定 GitHub API，literal loopback 测试不携带 token，签名 URL 不落盘。

独立 `ci_evidence.py reuse --input-report FILE --commit SHA --profile engine --expected-os Linux --expected-arch x86_64 --report out/reuse.json` 仍可作只读复验；生产入口已经调用同一验证函数。远端实际调度尚未运行，本地 loopback/API 合同与实际 Linux/Windows 原件复用分别记录。

M0 不再单独调度耗时采集。分析历史运行时，保留同一 run 和 attempt 的 Actions run 与 jobs 原始 JSON，在本地执行 `python scripts/ci_evidence.py efficiency --input-response RUN_JSON --jobs-response JOBS_JSON --tier full --report out/efficiency.json`。按实测档位选择 `--tier`，分页时可重复指定 `--jobs-response`。未分配 runner 或步骤为空的等待不计入产品执行，之前 attempt 继承的作业不计新增 runner 成本。缓存、平台或归因缺失时保留 null 或 Unknown。按步骤名汇总的构建阶段含验证，不能直接从关键路径减去阶段合计。失败分类和样本限制见[审计](../reviews/qaplet-development-efficiency-review.md)。

## 封存 SDK 声明与公开能力

M3 原生工作流单独保留 TypeScript 6.0.3 供应。`m3_ci.py typescript-inputs` 按官方 npm 发布的
SHA-512 integrity 及固定 SHA-256、长度核对原 tarball。仅将该工具用于验证。原生宿主用同平台的
已验签 Node v24.21.0 执行版本检查，再对六个消费夹具分别执行 strict 全量库检查与
`skipLibCheck`。编译器文件取自该 tarball。输入的 21 份声明逐件对照 SDK ZIP、Ubuntu
配方和用封存矩阵生成的字节。

`39-typed-capabilities` 离线评分要求选择原生 `typed_capabilities` 与 `builtin_capabilities`
两份 lane 收据。另在选择文件根指定 `oracle_acquisition`、`typescript_acquisition` 和
`typescript_archive` 原件，与该工作流分别上传的签名、源码与供应材料一同保留。评分重放各次
命令的独立 capture 和实际 TypeScript 文件列表，并使用既有 CLI 静态/搬迁/注册和公开 SDK
实例查询结果。两份原生收据属于同一目标及同一工作流执行轮次。缺少选定证据时无法晋级通过。

## 独立环境验收

Integration 的 environment_checks 支持 auto、page-size、windows-offline 和 both。
自动选择结合原有合同能力、目标和变更风险。常规反馈不新增 Windows runner。
Qualification 和发行始终需要完整的原生矩阵、Guest、离线重建及 Windows 环境实测。
不允许用一次 Integration 的结果签发这些资格结论。

独立矩阵行 `windows-x64-offline` 下载同次计划和 windows-offline-payload。
仅在独立的 GitHub 托管 Windows 上执行防火墙隔离。验读需核实实际镜像、活动规则、
重命名应用、受限回环、终止及清理原件。未确认进程树退出时保留隔离并报告失败。
完整 CLI 和 Windows 诊断与网络补充由 Windows consumer 执行。Ubuntu 编译一次共享
CLI 程序，Linux 与 Windows 分别运行并在最终门禁核对编译报告。组合 Installer 的
链接与应用烟测仍在资格范围内。安装、升级和回滚由应用验收负责。发布包使用自己的
候选身份和制品重新验证。
