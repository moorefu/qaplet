# CI 编排与证据收集

[ci.yml](../../.github/workflows/ci.yml) 用[事件与差异](../../scripts/ci_tiers.py)生成[语义计划](../../scripts/verification_plan.py)。PR 必需检查为 `build`，重算计划和矩阵，独立核对测试合并树的原件。Push 或手动运行不能替代它。

| 事件或意图 | 验证范围 |
| --- | --- |
| 分支 Push | 开发反馈通常为 Linux x64。Docs Smoke 保留工程检查和独立回读。同头 PR 确实覆盖时可记录其运行，观察记录不授予准入 |
| 默认分支非纯文档 Push，或推送提交尾段 `Verification-Intent: integration` | Integration 覆盖 Linux x64、Windows x64、Linux ARM64，按需选环境 |
| PR 打开、更新或重开，含草稿 | 按影响选合同。产品源码、示例、高风险、未知影响或带 `ci:full-replay` 标签时升级到三端 Product Qualification。仅加标签或切换草稿状态不触发，下一次本行所列事件才重算 |
| 手动 `developer_feedback` 或 `integration` | 前者为 Linux x64 的 smoke，后者为三端集成，可加选环境 |
| 每日定时或手动 `development_full` | 三端扩大观察，不能签发完整资格。`extended_endurance` 另测 Linux 与 Windows x64 |
| 手动 `qualification` | `product` 选三端，`auto` 或 `all` 加 Darwin x64 和 ARM64 共五端。`darwin`、`darwin-arm64`、`darwin-x64` 仅补测指定平台 |
| 手动 `release_candidate` | 五端 release 验证，仍须通过发行合同并另获发布授权 |
| 标签与发行 | `v*rc*`、`v*RC*` 走 [m0.yml](../../.github/workflows/m0.yml)。其余 `v*` 走五端发行验证。预览另核[冻结供件与标签](tag-routing.md)。[release.yml](../../.github/workflows/release.yml) 仅手动演练，不发布 |

## 如何判断文档改动的 CI 成本

普通 PR 和分支 Push 依据[共享路径规则](../../scripts/ci_doc_impact.py)和完整 Git 差异判断。普通非可执行 Markdown 的新增或修改可走 Docs Smoke，受控范围包括双语 README、CHANGELOG、架构和指定开发指南、历史归档及三个已登记的项目技能。路线图还要核对两端 R1-03 至 R1-04 前及 §11 至 §13 前的原文、唯一标题与次序。SDK 配方文档、随包 ADR、删除、移动、变更模式、符号链接、未知或不完整的差异均不能据此免验。混合改动保留原有升级规则。

核对 PR 或主线 Push 时，先打开同一次运行、同一次尝试的 `verification-plan-*`。即使 `plan.json` 的 `targets` 包含 `linux-x64`，也可能只在该平台执行工程检查。按以下步骤确认 Docs Smoke。

1. 在 `plan.json` 中确认 `change_scope=["docs"]` 且 `verification_level="smoke"`。此时规划器输出 `needs_producer=false`。核对相同 `plan_id` 的 `matrix.json`，其中 `include` 和 `variants` 都应为空数组。
2. 在 `plan` 和独立回读作业（PR 的 `build`、主线的 `push evidence`）日志中查看 `documentation` 的文件清单、链接数和代码块数。[离线检查](../../scripts/ci_docs.py)会按改动关联双语示例与指南、套件版本与 CHANGELOG 发行记录、技能元数据、引用和 AGENTS 路由。
3. `checks` 必须通过工程合同和输入锁核验。供件、原生消费者、环境变体及独立重建应明确显示 `skipped`，缺少结果会阻断准入。在 `evidence-bundle-*` 的 `gate.json` 中核对 `status="pass"` 和 `conclusion="no_product_execution_selected"`。这次通过不授予产品资格。

## CI 查询与故障定位

1. 固定受测 SHA、run ID 与 attempt。用 `gh run view RUN --attempt N` 找首个失败作业，再用 `gh run view RUN --attempt N --log-failed` 看原始步骤。区分排队、执行和继承的结果。
2. 仅门禁失败时，在同轮 `evidence-bundle-*` 对照 `plan.json`、`gate.json`、`failure-inventory.json` 和选中的原始回执。需供件时核对 `hosted/manifest.json`。仅在原生矩阵非空且未选 `darwin_native` 时核对 `lineage.json`。缺件先查 Producer 和上传。必需项缺失、重复、跳过、取消或身份冲突都阻断。未选平台记 `not_selected`。
3. 先复用已保存的 API 响应。查询失败有限重试一次，仍失败就报告缺口。404 分别检查身份和仓库可见性。仅在状态未终结、重跑或需刷新时再查。详见[证据收集和离线回放](ci-history.md#小输出与可重放结果)。
4. 同一提交重试看原运行及其工作流，保留旧失败。不得拼接不同提交、运行或尝试。修复后按影响重验。判定器、共享资源所有权、ABI、锁、工具链、启动和未知影响按 [ADR 0015](../adr/0015-ci-verification-scope.md) 和选择器升级。缺少身份阻断。

## 从开发分支到候选

先做[本地检查](../development.md#新功能从这里开始)。需要扩围且已获调度授权时，按任务选一条命令。Darwin 专用改动在审查中写明影响和待测目标。替换 BRANCH 后按需增加 `-f platform_scope=darwin` 等资格选项。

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

## Embed SDK 候选装配演练

`profile=embed-sdk` 核对默认 CLI、SDK ZIP 与 ARM64 ELF loader。应用预览使用带匹配 Host 的 CLI，另按[预览合同](tag-routing.md)核验。`portable-preview.yml` 只验证指定冻结试用。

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

新的验证代码读取[合同与策略](../../scripts/catalog/)、语义计划和[独立回读](../../scripts/verification_evidence.py)，不依赖旧 `run_full`、`run_cross` 或阶段布尔值。Ubuntu 生成同一份可分发供件，保留完整 Loader 包。各端核验原始字节并分别记录结果。Guest 只补页大小，不占原生槽位。无范围字段的旧完整资格仍要求五端。

### 断网生产与独立重建

Producer 先准备并检查计划选中的固定归档。正式构建由非 root 子进程在独立网络命名空间中完成。仅启用本地回环供内置模块和应用测试使用，外部地址探针必须得到 ENETUNREACH。Runner 在外层保持通信、封存并上传。普通构建检查供件中的 `core/isolation/producer.json`。完整资格从 `m0-build-*` 原件读取 `isolation/producer.json`。两台构建机分别保存和回读 Core 构建前后的锁定缓存清单。包外 SDK 现编消费的原件在各自的 `_executions` 目录内。缺少输入须修复获取阶段，禁止在构建脚本中补下载。

`reproducibility` 由计划明确选择。消费者和独立重建都在 Producer 后启动。正式供件是 A，另一台 Ubuntu Runner 从原始缓存输入重新编译 B。资格运行比较六个 Core 文件、两个辅助程序、三个 SDK 交付文件及全部包成员，回读网络和进程跟踪。缺件、损坏和冲突仍要经过实际构建入口的 14 个拒绝检查。配方变化仍须执行 SDK 比较。

```sh
gh workflow run ci.yml --ref BRANCH -f delivery_intent=integration -f environment_checks=windows-only
gh workflow run ci.yml --ref BRANCH -f delivery_intent=integration -f environment_checks=guest-only
```

这两项各生成一个环境 Job 和零个原生矩阵 Job。只认对应的 Windows 隔离原件或 ARM64 64 KiB 系统记录，不授予跨页覆盖或资格判定。普通 Integration 仍可追加环境验证。

Ubuntu 只生产一份可分发供件。独立离线任务先核对同次运行的编译缓存摘要，再按锁复核 QuickJS、工具链和 APE helper 源码，单独准备 Zig，断网重建。缺失或污染的缓存直接拒绝。[ADR 0020](../adr/0020-arm64-page-variant.md) 将架构验证交给真实 Linux ARM64。日常 Qualification 由三个平台承担产品合同，手动全量及发行验证覆盖全部五个平台，包括适用的 SDK、签名 Node 对照、公共 C 消费者、单进程 1000 次生命周期及 100 次混合负载。核对原生 ARM64 和系统模拟的实测页大小集合，缺少真实平台或无法确定页大小时阻断。旧版完整 Guest 仅供显式深度回归及历史 RC 职责使用。10000 mixed 和一小时 soak 保留为手动 `extended_endurance`。

复核同一 run 和 attempt 的 `evidence-bundle-*`，核对 `plan.json` 的 head、commit、tree、inputs 和 plan_id，检查 `gate.json`、`failure-inventory.json` 与计划选中的来源链和负向回放。产品与完整资格还需 `core.json`、`m0-page-gap-*` 页专项原件及 Windows 试运行。Core 仅在显式指定 `--page-variant-digest` 时采用新配置，按实测结果要求对应的原生深探针或独立回读摘要。按提供方 ID、字节数与 SHA-256 重算各 ZIP。

`consumers` 和 `variant-consumers` 都直接等待 plan 和 producer。前者每个目标只执行一次 startup，Linux x64 同时执行原有公共合同和负向用例。后者只下载计划和该环境的专用输入，分别交付隔离的 `pages/variant.json` 和 `isolated/variant.json`。门禁逐个核对提交、运行、尝试、工作负载、供件和原件摘要。缺件、重复、跳过、取消均阻断必要执行。

产品、完整资格及选择 `page-size` 或 `both` 的 Integration 默认并行启动 x64 宿主上的 ARM64 64 KiB Guest。原生 ARM64 在首份 startup 回执中记录实际测量。两端必须覆盖 4096 和 65536。若原生变为 64 KiB，默认运行阻断。用 `gh workflow run ci.yml --ref <分支> -f delivery_intent=qualification -f page_size=4096` 完整重跑。Integration 还要明确选择环境。不得拼接不同运行或用手动结果替代 PR。64 KiB Guest在一次系统启动内运行 17 条命令，含 8 个镜像的独立页观测。缺少 4 KiB 时核对原生 64 KiB 深探针和 4 KiB 系统内的启动、I/O、串口、journal 及 initramfs。两种配置均需门禁和发行消费端独立回读原件。64 KiB 系统补测保留 `readback.json`、`delta/` 下的清单、Guest 报告、串口、journal、原始输出和同包 `initramfs.cpio.gz`。

完整 Qualification 的 Linux x64 consumer 另行核验原始 19 字节 Readline 输入、Writable 异步销毁、权限和元数据权限，使用 UID 65534 与锁定 Node 对照。保留 `results/linux-x64/_executions/linux-fixtures.json` 供最终门禁和无发布装配复核。

默认工程检查使用 unittest 发现普通用例。依赖留存原件的 SDK 闭包和 Guest 用例可通过以下入口选择。显式选择时必须提供真实输入，缺件或严格回读跳过时不能通过。

- SDK 闭包使用 `scripts/check_evidence.py` 的 `m1-evidence` 配置，按实测页大小选择 Guest 导入。
- 单独回放时将 `tests/contracts` 加入 `PYTHONPATH`。用 `python -m unittest evidence_sdk_guest.ActualSDKGuestExport` 核对 `QAPLET_SDK_BUILD`，或用 `evidence_sdk_guest.ActualSDKGuestImport` 核对 `QAPLET_SDK_GUEST_INPUTS`。
- CLI 使用 [Guest 回放](m2-64k.md) 中的 `QAPLET_M2_GUEST_REPORT` 和 `evidence_cli_guest`。

foundation、m3-acceptance、svc-job、svc-scm 仅支持复用或手动调用。portable-preview 仅供手动运行。acquire-nightly 的 nightly 仅供手动运行，main 上命中该工作流 paths 列表的变更还会自动预热固定输入。页专项优先核验 runner 的 QEMU 文件摘要和版本，缺失时复用与独立回读相同的 Jammy DEB，安装同版本的 common 和 data。其余系统依赖仍由签名 APT 索引解析。断网重建前核验 Noble 的 strace 6.8-0ubuntu2，缺少时才安装指定版本。

## 独立环境验收

Integration 的 environment_checks 支持 auto、page-size、windows-offline 和 both。
自动选择结合原有合同能力、目标和变更风险。常规反馈不新增 Windows runner。
产品与完整资格及发行须覆盖对应的原生矩阵、Guest、离线重建及 Windows 环境实测。
不允许用一次 Integration 的结果签发这些资格结论。

独立矩阵行 `windows-x64-offline` 下载同次计划和 windows-offline-payload。
仅在独立的 GitHub 托管 Windows 上执行防火墙隔离。验读需核实实际镜像、活动规则、
重命名应用、受限回环、终止及清理原件。未确认进程树退出时保留隔离并报告失败。
完整 CLI 和 Windows 诊断与网络补充由 Windows consumer 执行。Ubuntu 编译一次共享
CLI 程序，Linux 与 Windows 分别运行并在最终门禁核对编译报告。组合 Installer 的
链接与应用烟测仍在资格范围内。安装、升级和回滚由应用验收负责。发布包使用自己的
候选身份和制品重新验证。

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

## 历史与专项入口

<a id="fast--cross--full"></a>

- [Fast / Cross / Full 与历史矩阵](ci-history.md#历史-ci-v3-验证范围与准入) · [工作流迁移样本](ci-workflows.md) · [重跑与长周期命令](ci-history.md#重跑与长周期命令)
- [固定 Guest 输入](ci-history.md#显式固定-guest-输入供给) · [封存 SDK 声明](ci-history.md#封存-sdk-声明与公开能力)

<a id="m3-分支验收"></a>

- [M3 分支验收与原件回读](ci-history.md#m3-分支验收)

<a id="本地快速入口复用与效率观测"></a>

- [本地快速入口、复用与效率观测](ci-history.md#本地快速入口复用与效率观测)
