# M3 第 38 票混合终止与两阶段关闭验证

本票新增包外纯 C Host、Node 文件入口夹具和复跑入口。产品基线为集成提交 `ae441b21b67c6c065fff78174a212f88a1a9dff0`，已封存供应源码为 `23fe2889f6ee42b1617dca7f9ad7b879b5c41562`。两者的产品和供应配方输入逐字一致。C Host 只从封存 ZIP 提取并验证公开 `qaplet.h` 及两架构静态归档，在源码树外由 Ubuntu 22.04 编译、链接、核查两个架构的链接映射和符号以及 PE 导入。Windows 复用同一份 Host 和 JS 字节。新增内容只用于消费者验收。本轮没有 npm 输入，也无需生成新的 SDK。

| 对象 | SHA-256 |
| --- | --- |
| SDK 供应配方 | `10ec3f4d395048f6d85d8489551bb5216768782a069ae9a137011a10d4030682` |
| SDK 内容聚合 | `87dc84348848ba4139f21c7a4060622ae67cd54511ce340572f35382e0941efb` |
| SDK ZIP | `5884d73176589bb0d648f3b9b724b0840f376fb9b7fb842fcfcbee2a2f9a7345` |
| 普通 CLI APE | `222f7f0b4bd663dd49f0ad2eda3628222ee713d46fc66becacfa20b0247145f5` |
| 包外 Node 混合 Host APE | `19ab33b8b202052a607c33e38706ea515a0ac800b771bd0b8120e88696fb3adc` |
| `tests/native/sdk_node_mixed.c` | `82b48825efa191ec78890f6149468943213ee4045d3be6769863eec5bb6b61a3` |
| `tests/fixtures/modules/node-mixed-sdk.mjs` | `e5c23434e6f020cb50eedf6377b826cef8a8d6f36246ca7758e693f0f7ef3eb8` |
| `scripts/sdk_node_mixed.py` | `4f126938ddf0eb51c2b726774c25efb15dd47476d5cdd0255f4b4a33850aa95f` |

## 普通 Node 模式

Ubuntu WSL x86_64 和原生 Windows x86_64 均以实际 4 KiB 页通过六项。每个用例由既有 supervisor 启动，完成时监督器清理前已无其所属保留进程。Linux 对认领过 PID 的直接子进程核对 ESRCH 和 ECHILD，Windows 在 child 存活时取得独立同步 HANDLE，核对真正结束并关闭观察 HANDLE。Linux 证实 SDK 已收取 wait status，Windows 证实直接子进程已真正退出。

| 用例 | 公开结果 |
| --- | --- |
| `saturation` | 默认 256 个业务槽和 1 KiB 单事件载荷逐字复制。无处理器、超大和满队列拒绝。真实 Timer、文件 ReadStream → WriteStream、stdout、直接子进程和 Host 操作共存。满时接受 SIGTERM 和 native work，owner 推进前已发布可靠完成并保留输入／输出账。完成先于取消，取消得到 `ALREADY_COMPLETED`。所有 FIFO 槽按接受顺序交付，写入实际文件／stdout，owner 的输出回调先于自然 `beforeExit`、`exit`。自然完成仍为 OPEN。 |
| `stop-before-claim` | 满队列先接受信号，再由宿主生产线程发布 stop。事件立即拒收，owner 推进前为 `STOP_REQUESTED`，timer 与 child 仍存活。owner 确认后为 `STOPPED`，关闭 Context 前已退役 child；无业务、信号或 JS 清理交付。 |
| `stop-after-claim` | owner 已进入第一个业务回调，宿主生产线程再发布 stop。该回调余下 JS、后续业务以及退出 hooks 均缺席。生产线程已 join，child 在关闭 Context 前退役。 |
| `strong-exit` | 第一个业务回调内的 Promise executor 调用 `process.exit(7)`。只执行同步 `exit` hook。外层 `finally`、Promise 链、nextTick、后续业务及 `beforeExit` 均缺席。应用码 7，core 仍 OPEN，终止首因与清理错误均为零。 |
| `core-failure` | 第一个业务回调耗尽实际活跃执行期限。`FAILED` 与 `DEADLINE_EXCEEDED` 保持，追加 stop 不改变首因；关闭前已退役 child。无用户 cleanup JS。 |
| `pending-close` | 直接关闭仍 PENDING 的 Node 根入口。close 两次成功；无业务、jobs、finally 或退出 hooks；child 已退役。 |

五个非自然用例均刻意让原生 worker 在 close 时仍执行。此时引擎持有与队列已为零，`CLOSED` 不重开，native 仍 `CLEANING`。0/10/10 ms 的 `quiesce` 分别返回等待超时，且 `destroy` 三次均为 `BUSY`。公开统计保留至少一个操作记录、4,097 字节输入／预留输出和 1 MiB 请求 worker 栈。放行后，仍活着的 worker 读取自己的 userdata、复制后的原输入并写入预留缓冲。再次 quiesce 见到真实 join，操作、数据、worker/helper 栈计量和 native 句柄退役，然后才能 destroy。校验 64 MiB 引擎、16 MiB SDK native 存储、8 MiB 共享操作数据和 128 操作的公开默认值。请求栈、SDK 操作数据、系统控制存储和 RSS 的计量边界各自保留。

首次 Ubuntu tracer 把接受后的入口状态误写为 DONE。改为经显式 JS `ready` 证明资源已接受后通过。Windows 初次将 Cosmopolitan 转换的 `/D/...` 参数用于 Node 文件和子进程接口，得到实际 ENOENT。回放保留传给这些接口的原生盘符路径。Windows 的 C 日志与应用 stdout 还曾使用同一个底层文件的不同写入位置，修正后 owner 日志独立，stdout 原件为 `stdio\n`，文件 pipeline 输出与包含 NUL 的输入逐字相同。保留失败原件用于区分这些夹具改动。

## 同一封存供应的独立证据

- 复用 Node signal Host 的受控 `send`／`poll` 用例，两宿主分别证明发布成功后 wake 返回 `ERRNO/EIO`，后续 stop 不覆盖 `CONTROL_FAILURE`，以及 owner 清 wake 至进入实际系统等候间的信号仍可读并交付。这不是普通 OS 报错测试。
- 复用旧 native mixed Host，两宿主分别证明取消先于完成、完成先于取消、同槽新 generation 隔离，以及宿主外部生产者撤下后 join。旧受控 mixed faults 覆盖 stop 先于后来控制错误、关闭清理失败保持 stop 首因，仍不能安全关闭的对象一直保留，继续回收可安全退役的其他资源。
- 使用冻结 CLI 源和包内 stdio observer 重链受控制品。Ubuntu 与 Windows 分别重放普通应用码 0、17 并核对实际输出。受控保留写入时，两种应用码的实际 OS 结果均为 1，独立诊断 `native cleanup incomplete code=4`。主动等待计量为 5,000 ms，保留一个原生操作、20 字节和一个 helper，未继续写、不得记作 drain，观察器未看到 destroy。另用 Linux legacy relay 受控夹具实测两段累计 4.999084418 秒主动等待，原生线程仍保留，报告 `native_cleanup_complete: false`。Linux 独立普通 CLI `strong` 夹具验证真实 SIGINT/SIGTERM 到达未让出 JS 栈且已创建实际直接子进程的目标，仍完成原生 reap。这些证据分别归属对应控制点。
- 普通冻结 CLI 在 Linux controlling PTY 和 Windows 私有 Console 接收真实 OS 信号，原始模式和共享 flags 或 Console 模式及两个代码页恢复。两端默认 raw 终止均跳过退出 hooks。固定 Node v24.21.0 同一夹具，参数 `--require-module --no-addons --unhandled-rejections=throw`。Linux 也通过。Windows 固定 Node 的进程结果、raw 字节与退出 hooks 检查符合预期，模式和代码页恢复检查单独为失败。Windows 产品实际恢复 `[503,936,936] → [504,65001,65001] → [503,936,936]`。固定 Oracle 和产品原件独立保存。

无新增产品资源、声明或能力面。GX-05 的完整子额度矩阵继续归第 39 票。本记录覆盖两个原生 x86_64 Host，其他原生宿主、实际 64 KiB 和耐久仍待后续验收。

## 原件及复跑

原件根为主工作区 `out/qaplet-m3/`。供应 `fixed-23fe288-retained/` 的映射和封存报告与[第 37 票](validation-37-execfile.md)相同。消费者命令含验过的输入、完整 argv、raw 日志、退出与监督器清理结果。普通 Host 的 `owner.log` 另外保留实际偏序及每次等待的观测。

| 原件（目录内 `report.json`，另行列出的文件除外） | SHA-256 |
| --- | --- |
| `38-final-linux/` | `7d3904c7acdd62e466bc362acd0c3e49de9e41e638a9fb8d6504859fbc9e4d05` |
| `38-final-windows/` | `f667418389dba1ef436bce8d3429e14f1ab31eb8be2f61a7a150f74ee05a011c` |
| `38-dependency-node-wake-linux/` | `ed4279ee9cbd3ce3d9f32ad620b2315bf0c3d2388b091e24298e6497451d9ab7` |
| `38-dependency-node-wake-windows/` | `04416e27f044af018d4066db30776a1d697bb39f428dc9df4747fa6c8b104503` |
| `38-dependency-legacy-mixed-linux/` | `e69cbfd26d4e922f7550336c1a2cffe989f93a310680f1ff78b2ba6251ffad7a` |
| `38-dependency-legacy-mixed-windows/` | `58f55c3cca28b6584d4678585c2401a7a46f7e1268cad8db585c6c74f8970d63` |
| `38-dependency-legacy-fault-linux/` | `d8b2af11657973d7b2e0157b277d62778ab1a9658be3bcdac1282fe7f4a0d73e` |
| `38-dependency-legacy-fault-windows/` | `585dffb968984434456f9615b6cb9f9f47c6d304abdba32f9f1978e4fee38159` |
| `38-dependency-cli-budget-linux/` | `b55ed56f141995caa956dcb0a72e00b1fe742e54075ee47fbe7808f165898709` |
| `38-dependency-cli-budget-windows/` | `7375da5f23de84831e8226f618212649a715e6ebacb352c6cf762db1c3ddc79f` |
| `38-dependency-relay-budget-linux/relay-budget.json` | `c67e59f7cfc1ea896c95c24fda47174a7f88d7a04648c2131aaf7ad61266bd93` |
| `38-dependency-arm-linux/strong.json` | `83a4ec10a50e6c77f4594cea2450d23a638271c4a6efb6f54b7309d20627adb3` |
| `38-dependency-tty-linux/` | `6c9d3ced4f232ca8f95013a6f12124796ff23a0e36310baaa3f70b9b779f7534` |
| `38-dependency-tty-windows-2/` | `ae544e0baea3955de464ea10b9d3b0893410aff85a4342675e855165467d705e` |
| `38-oracle-tty-linux/` | `4aa02a58b43a33aafecf531cf79502c505c463b5f98bd5ba6b3c97cc3414ca17` |
| `38-oracle-tty-windows/`（恢复不通过） | `5d3b8b9df8cdd55d1aa16d27e3e6615c9af37e4896d165a99be05c728db0c1d1` |
| `38-dependencies.py` | `8128ee45544541251241bfea4c07cb7e893b3b6bf96fe447d70b37b405b63a16` |

Ubuntu 复跑 `python3 -B scripts/sdk_node_mixed.py --supplier SEALED/sdk-build.json --archive SEALED/qaplet-sdk.zip --loader NATIVE_APE_LOADER --output-dir NEW_OUT`。其他宿主消费同一 Host，加入 `--replay UBUNTU_OUT/report.json`，平台需要时指定其原生 loader。`--case` 可选择一个或多个用例。给定供应必须来自成功冻结的 Ubuntu SDK。

## 独立审查修复后的复验

消费者修复沿用上面的 `23fe2889f6ee42b1617dca7f9ad7b879b5c41562` 封存 SDK ZIP 和普通 CLI。上一轮六项原件保留其初始消费者身份。本轮 Ubuntu 新编译并审计包外 C Host，原生 Windows 复跑同一 Host 和 JS，两个宿主各通过八项。

- 文件 pipeline 的 Promise 完成和 stdio 的写回调始终记录到 C owner。Host 在发布 stop 前或关闭 PENDING Context 前开启检查，拥有回调时在认领标记处开启。Windows `stop-after-claim` 实际有一次认领前的 stdout 回调，保留为合法观察。五项非自然路径均未观察到界线后的回调，也未观察到禁止的其他 JS 续行。释放 worker 后直接从已经关闭的状态调用 quiesce，核对返回、保留数据读写和真实退役后才 destroy。故障路径上 worker 借用的跟踪存储具有进程生命周期。
- 自然 stdout 实际使用空的正则文件。C owner 在输出回调中以 `fstat` 读回其大小为六字节，早于自然 `beforeExit`、`exit`。监督器随后核对实际 `stdio\n` 字节和包含 NUL 的文件 pipeline 输出。
- 强退出探针在 Promise executor、同步 `finally`、外层及 Promise handler 布置无宿主调用的纯 JS 循环。正常路径仍只运行同步 `exit` hook，应用码 7，无核心失败。单独灵敏度对照将立即退出改为 `exitCode = 7`，循环触发实际应用 deadline，消费者以驱动码 17 拒绝。另一份夹具仅在认领后插入文件回调标记，消费者在独立的界线断言拒绝。两份夹具修改仅用于验证消费者断言，不属于产品通过结果。
- 两个新增 C 用例分别配置 1 操作／64 字节和 4 操作／3 字节。已发布但未经 owner handoff 的 Work 占用一个记录和两个字节。真实 stdout 写入在共享额度下当场拒绝，输出 token 不变，I/O 接受计数仍为零。Work handoff 后保留的结果仍占用额度。释放该结果后，同一写入入口接受并完成两个字节，原始 stdout 仅包含 `OK`。两项拒绝均保持 OPEN 且无首因或清理错误。
- Ubuntu 命令刻意传入相对 `--loader`。解析后的绝对路径同时用于 supervisor 启动与 Host 转发给真实 child 的参数，运行前后核对同一 loader 字节。

| 修复后对象 | SHA-256 |
| --- | --- |
| `38-review-repair-v2-linux/report.json` | `f4b2635038b7e15f617547ed530f323dd09c39f9047cded3a236f5e47afc0551` |
| `38-review-repair-v2-windows/report.json` | `24df4d952e06ce4c557a35657a8e1ddf0195999e96010c00ce724fd63e02389c` |
| `38-review-sensitivity-linux/report.json` | `c8ee31e164e897877ad5540d1b54e7d370a570a485b1a63beef05c4acc556a55` |
| `38-review-negative.py` | `ca4c9ce1b93577d600e2549c974a4681d7d651f15ac97cfd8fb002f5f9062457` |
| 包外 Node 混合 Host APE | `7953c4bae648744062838423c0074d6d7b71592c1dd2584c5e5c833f7d822683` |
| `tests/native/sdk_node_mixed.c` | `e9847f59b1a05a0cd97cb16a485876459111463d58b25d2ec5a46e35842d5313` |
| `tests/fixtures/modules/node-mixed-sdk.mjs` | `380ed24c51e537b9621bdf8293901424b8935934f2009c010ca62bc1b8ae1d8b` |
| `scripts/sdk_node_mixed.py` | `c9bcc8d73865c85e190930ee75cf48dd202ffd99fb505f18fb846a0f1d74e71f` |

## 第 43 票 · 原生 CI 组合验收

目录项 `38-resource-termination` 对应 AC-M3-08，适用于五个原生目标。Ubuntu 供应作业在 SDK 包外链接并审计公开 C Host，验证公开头文件和两架构静态归档。各目标消费同一个 Host 和包内原有的 `node-mixed-sdk.mjs`。POSIX 主机和其测试子进程都使用适用的同一加载器，Windows 直接运行同一 PE。工作流保留普通文件的 stdin、stdout、stderr 和独立的 owner 观察。

八种模式全部进入该目录项。读取器逐项核对真实命令、原始文件、宿主及监督器原件。五种终止模式先记录仍存活的直接子进程，再核对规定阶段的同一 PID 退役。强退出的应用码为 7，真实期限失败的核心首因为 17，两个 stop 的首因为 23。关闭后，三次 `0/10/10 ms` 检查记录 `WAIT_TIMEOUT` 和 `BUSY`，并核对仍被执行者占用的操作、数据和栈。释放后记录 worker 已返回且仍能读取所持数据，核对操作、数据、端点、线程、栈及 native 句柄均已退役，最终执行 destroy。自然路径还检查事件交付和文件、stdout 的逐字结果，两个共享额度模式检查拒绝及释放后写入。读取器拒绝摘要更新后内容仍有偏差的原件，缺少模式时保留 `not_run`。

本机使用 Ubuntu WSL x64 编译，并在 Ubuntu WSL x64 和 Windows x64 各运行八项。两端 `pending-close` 的三次检查均观测到一项操作、4,097 字节和 1 MiB worker 栈。两端都在 close 后核对仍被跟踪的子进程已退役，释放 worker 后核对上述计数归零。冻结供件为 `93dc8bf145eae88d0050cd2349c64a35b6b2777d`，配方为 `ad7a688f564edf2b1317067bf0abc2adef94dfe405e24b8ade52cbd09f803b5a`，两端本机 Host SHA-256 为 `cc6826ee2f60531a7f49f3624892c6e7bd0d5725f6dc210719b920f22dcbd0bb`。Linux ARM64、macOS x64 和 macOS ARM64 等待 CI 实跑。独立受控故障、真实 TTY／Console、CLI 五秒和实际 64 KiB 保持各自的证据路线。

[封存原件](F:/qaplet-m3-build-work-20261201/m3-combined-resource-close-ci-proof/originals.zip) · [SDK 与编译输入身份](F:/qaplet-m3-build-work-20261201/m3-combined-resource-close-ci-proof/source-and-payload-identity.json) · [Ubuntu 原件](F:/qaplet-m3-build-work-20261201/m3-combined-resource-close-ci-proof/linux-x64/resource-termination-c/lane.json) · [Windows 原件](F:/qaplet-m3-build-work-20261201/m3-combined-resource-close-ci-proof/win-x64/resource-termination-c/lane.json)
