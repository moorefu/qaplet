# 正式 M3：任务与直接依赖

**Published:** 2026-11-08。用户确认48张拆分，已按依赖顺序发布一票一文件。
**Execution state:** in_progress。2026-11-18 用户要求先提交规划后从01/02/03推进；规划基线为`679061c`，各票实际执行/验收状态及[实施记录](implementation.md)继续更新，不表示正式M3完成。
**Parent:** [正式M3规格](spec.md)；保留原文/状态，不因拆票修改或关闭父规格。
**Coverage:** [Q1–Q53、140条故事、24节合同、12组验收、12项横切门槛和完整预算](coverage.md)。

## 任务与直接阻塞

表中仅列直接前置，均为已确认提案；不存在循环、冗余传递边或仅因共用文件而添加的依赖。每张票自己的What to build和验收条件是实施入口，本表只是索引。

| 编号 | 任务 | Blocked by | Status |
| --- | --- | --- | --- |
| 01 | [固定 Node Oracle 差分闭环](issues/01-node-oracle-differential.md) | 无 | ready-for-agent |
| 02 | [真实 npm 原包与离线依赖闭包](issues/02-npm-offline-input-closure.md) | 无 | ready-for-agent |
| 03 | [显式 Node 模式与最小文件应用](issues/03-node-mode-file-entry.md) | 无 | ready-for-agent |
| 04 | [内建发现、能力查询与真实 API 形状](issues/04-builtin-capability-discovery.md) | [01](issues/01-node-oracle-differential.md)、[03](issues/03-node-mode-file-entry.md) | ready-for-agent |
| 05 | [EventEmitter 事件闭环](issues/05-event-emitter.md) | [04](issues/04-builtin-capability-discovery.md) | ready-for-agent |
| 06 | [EventTarget 与 Abort 组合取消](issues/06-event-target-abort.md) | [04](issues/04-builtin-capability-discovery.md) | ready-for-agent |
| 07 | [实例 process 视图与 OS 身份](issues/07-process-instance-view.md) | [05](issues/05-event-emitter.md) | ready-for-agent |
| 08 | [Path 与 WHATWG URL](issues/08-path-whatwg-url.md) | [07](issues/07-process-instance-view.md) | ready-for-agent |
| 09 | [Buffer 构造、文本与共享 backing](issues/09-buffer-text-backing.md) | [04](issues/04-builtin-capability-discovery.md) | ready-for-agent |
| 10 | [Buffer 数值读写](issues/10-buffer-numeric.md) | [09](issues/09-buffer-text-backing.md) | ready-for-agent |
| 11 | [CJS 文件加载、循环与可变缓存](issues/11-cjs-cache-cycles.md) | [04](issues/04-builtin-capability-discovery.md) | ready-for-agent |
| 12 | [Node 文件判型与完整 ESM URL 身份](issues/12-node-format-esm-identity.md) | [08](issues/08-path-whatwg-url.md)、[11](issues/11-cjs-cache-cycles.md) | ready-for-agent |
| 13 | [包解析、条件与配置缓存](issues/13-package-resolver-cache.md) | [12](issues/12-node-format-esm-identity.md) | ready-for-agent |
| 14 | [ESM/CJS 双向互操作](issues/14-esm-cjs-interop.md) | [12](issues/12-node-format-esm-identity.md) | ready-for-agent |
| 15 | [JSON 模块与缓存桥接](issues/15-json-module-cache.md) | [12](issues/12-node-format-esm-identity.md) | ready-for-agent |
| 16 | [nextTick 与可续接 Node 检查点](issues/16-nexttick-checkpoints.md) | [12](issues/12-node-format-esm-identity.md) | ready-for-agent |
| 17 | [Node timers 与阶段偏序](issues/17-node-timers-phases.md) | [06](issues/06-event-target-abort.md)、[16](issues/16-nexttick-checkpoints.md) | ready-for-agent |
| 18 | [活跃账本、总期限与 performance](issues/18-active-budget-performance.md) | [16](issues/16-nexttick-checkpoints.md) | ready-for-agent |
| 19 | [process.exit 强终止传播](issues/19-strong-process-exit.md) | [12](issues/12-node-format-esm-identity.md) | ready-for-agent |
| 20 | [自然完成、退出钩子与应用结果](issues/20-natural-finish-app-result.md) | [17](issues/17-node-timers-phases.md)、[19](issues/19-strong-process-exit.md) | ready-for-agent |
| 21 | [普通异常与拒绝事件](issues/21-exception-rejection-events.md) | [20](issues/20-natural-finish-app-result.md) | ready-for-agent |
| 22 | [Writable 背压与有限队列](issues/22-writable-backpressure.md) | [06](issues/06-event-target-abort.md)、[09](issues/09-buffer-text-backing.md)、[16](issues/16-nexttick-checkpoints.md) | ready-for-agent |
| 23 | [Readable 消费、解码与迭代](issues/23-readable-decoding-iterator.md) | [06](issues/06-event-target-abort.md)、[09](issues/09-buffer-text-backing.md)、[16](issues/16-nexttick-checkpoints.md) | ready-for-agent |
| 24 | [Duplex、Transform 与管道连接](issues/24-duplex-transform-pipe.md) | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md) | ready-for-agent |
| 25 | [pipeline 与 finished 终结责任](issues/25-pipeline-finished.md) | [24](issues/24-duplex-transform-pipe.md) | ready-for-agent |
| 26 | [逻辑 fd 与同步文件读写](issues/26-logical-fd-sync-files.md) | [08](issues/08-path-whatwg-url.md)、[09](issues/09-buffer-text-backing.md) | ready-for-agent |
| 27 | [异步文件与 FileHandle](issues/27-async-files-filehandle.md) | [06](issues/06-event-target-abort.md)、[16](issues/16-nexttick-checkpoints.md)、[26](issues/26-logical-fd-sync-files.md) | ready-for-agent |
| 28 | [目录、元数据与文件变更](issues/28-directory-metadata-mutation.md) | [06](issues/06-event-target-abort.md)、[16](issues/16-nexttick-checkpoints.md)、[26](issues/26-logical-fd-sync-files.md) | ready-for-agent |
| 29 | [文件 Stream 与 fd 所有权](issues/29-file-stream-ownership.md) | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[27](issues/27-async-files-filehandle.md) | ready-for-agent |
| 30 | [Node 标准流与真实重定向](issues/30-stdio-redirection.md) | [20](issues/20-natural-finish-app-result.md)、[22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md) | ready-for-agent |
| 31 | [util 与 console 实用闭环](issues/31-util-console.md) | [30](issues/30-stdio-redirection.md) | ready-for-agent |
| 32 | [TTY 类型、raw、resize 与 Unicode](issues/32-tty-unicode-restoration.md) | [30](issues/30-stdio-redirection.md) | ready-for-agent |
| 33 | [readline 非 TTY 行与 question](issues/33-readline-nontty-question.md) | [30](issues/30-stdio-redirection.md) | ready-for-agent |
| 34 | [readline 交互编辑与 keypress](issues/34-readline-editing-keypress.md) | [32](issues/32-tty-unicode-restoration.md)、[33](issues/33-readline-nontty-question.md) | ready-for-agent |
| 35 | [保留信号身份的 CLI/SDK 路由](issues/35-signal-routing.md) | [32](issues/32-tty-unicode-restoration.md) | ready-for-agent |
| 36 | [Node spawn 与托管直接子进程](issues/36-spawn-managed-child.md) | [30](issues/30-stdio-redirection.md) | ready-for-agent |
| 37 | [execFile 超时、取消与输出上限](issues/37-execfile-cancel-maxbuffer.md) | [36](issues/36-spawn-managed-child.md) | ready-for-agent |
| 38 | [混合资源终止与两阶段关闭](issues/38-mixed-termination-close.md) | [18](issues/18-active-budget-performance.md)、[21](issues/21-exception-rejection-events.md)、[25](issues/25-pipeline-finished.md)、[29](issues/29-file-stream-ownership.md)、[35](issues/35-signal-routing.md)、[37](issues/37-execfile-cancel-maxbuffer.md) | ready-for-agent |
| 39 | [完整预算、错误与能力一致性](issues/39-budgets-errors-capability-consistency.md) | [10](issues/10-buffer-numeric.md)、[13](issues/13-package-resolver-cache.md)、[14](issues/14-esm-cjs-interop.md)、[15](issues/15-json-module-cache.md)、[28](issues/28-directory-metadata-mutation.md)、[31](issues/31-util-console.md)、[34](issues/34-readline-editing-keypress.md)、[38](issues/38-mixed-termination-close.md) | ready-for-agent |
| 40 | [真实 Commander 文件 CLI](issues/40-commander-file-cli.md) | [02](issues/02-npm-offline-input-closure.md)、[13](issues/13-package-resolver-cache.md)、[14](issues/14-esm-cjs-interop.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[31](issues/31-util-console.md)、[36](issues/36-spawn-managed-child.md) | ready-for-agent |
| 41 | [真实 Clack 配置向导](issues/41-clack-config-wizard.md) | [02](issues/02-npm-offline-input-closure.md)、[13](issues/13-package-resolver-cache.md)、[14](issues/14-esm-cjs-interop.md)、[18](issues/18-active-budget-performance.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[31](issues/31-util-console.md)、[34](issues/34-readline-editing-keypress.md)、[35](issues/35-signal-routing.md) | ready-for-agent |
| 42 | [可搬迁 CLI/SDK 与包外 C 应用](issues/42-relocatable-sdk-c-host.md) | [39](issues/39-budgets-errors-capability-consistency.md)、[40](issues/40-commander-file-cli.md)、[41](issues/41-clack-config-wizard.md) | ready-for-agent |
| 43 | [五原生合同与生命周期验收](issues/43-native-platform-matrix.md) | [42](issues/42-relocatable-sdk-c-host.md) | ready-for-agent |
| 44 | [新输入的 M0/M1/M2 回归连续性](issues/44-new-input-regression-continuity.md) | [42](issues/42-relocatable-sdk-c-host.md) | ready-for-agent |
| 45 | [实际 ARM64 64K 验收](issues/45-arm64-64k-validation.md) | [42](issues/42-relocatable-sdk-c-host.md) | ready-for-agent |
| 46 | [Linux/Windows 混合长测](issues/46-linux-windows-soak.md) | [42](issues/42-relocatable-sdk-c-host.md) | ready-for-agent |
| 47 | [严格证据读取与全范围判定](issues/47-strict-evidence-reader.md) | [43](issues/43-native-platform-matrix.md)、[44](issues/44-new-input-regression-continuity.md)、[45](issues/45-arm64-64k-validation.md)、[46](issues/46-linux-windows-soak.md) | ready-for-agent |
| 48 | [正式两轴审查与最终集成验收](issues/48-final-independent-review.md) | [47](issues/47-strict-evidence-reader.md) | ready-for-agent |

## 当前 frontier

2026-12-01，M3 已接收 45/48 票。第 44 票完成 `0536911` 固定供应的适用旧阶段验收。第 43 票继续补验正式原生 Node 合同，第 47 票仍等待第 43 票，第 48 票等待第 47 票。后续产品或配方变更需刷新受影响原件。[第 44 票第十轮验收](validation-44-round10-verified.md)

2026-11-29，第 44 票的双宿主旧模式回归记录以 `2383f60` 合入，执行状态为 `in_progress`。累计接收 01–42 共 42/48 票。第 43、45、46 票继续消费第 42 票的固定供应，第 47 票等待 43–46。Linux ARM64、macOS x64／ARM64 和旧模式完整 64 KiB 矩阵记录为 `not_run`。见[第 44 票本地验证](validation-44-continuity.md)。

2026-11-29，第 42 票以 `3db73d3` 无快进合入并完成声明本地验收。累计接收 01–42 共 42/48 票。第 43–46 票已解锁，共同消费第 42 票的固定 Ubuntu 供应。第 47 票等待 43–46，第 48 票等待 47。见[第 42 票合入验收](validation-42-merge.md)。

2026-11-29，第 39 票以 `5e45ef0` 无快进合入并完成声明本地验收。已接收 01–41 共 41/48 票。第 42 票已解锁。见[第 39 票合入验收](validation-39-merge.md)。

2026-11-29，第 39 票已从第 38 票验收后的集成基线领取，累计接收 40/48 票。第 42 票等待第 39 票。

2026-11-29，第 38 票以 `86ec187` 合入评审修复并完成声明本地验收。已接收 01–38、40–41 共 40/48 票。第 39 票已解锁，第 42 票等待第 39 票。见[第 38 票合入验收](validation-38-merge.md)。

2026-11-29，第 41 票以 `0d23682` 合入评审补证并完成声明本地验收。已接收 01–37、40–41 共 39/48 票。第 38 票进入独立审查，第 39 票等待第 38 票，第 42 票等待第 39 票。见[第 41 票合入验收](validation-41-merge.md)。

2026-11-29，第 40 票以 `ac1e40c` 合入评审补证并完成声明本地验收。已接收 01–37、40 共 38/48 票。第 38、41 票继续实施，第 39 票等待第 38 票，第 42 票等待第 39、41 票。见[第 40 票合入验收](validation-40-merge.md)。

2026-11-29，第 38 票已从第 37 票验收后的集成基线领取。第 40 票补验预算和错误字段，第 41 票已取得双宿主定向原件。累计接收 37/48 票。

2026-11-29，第 37 票完成声明本地验收，供应源码为 `23fe288`，封存交接以 `d433e97` 合入。已接收 01–37 共 37/48 票。第 38 票已解锁，第 40、41 票继续实施。见[第 37 票合入验收](validation-37-merge.md)。

2026-11-29，第 41 票已从第 34 票验收后的集成基线领取。第 37、40、41 票在独立工作树推进，累计接收 36/48 票。

2026-11-29，第 34 票完成声明本地验收，以 `e44fb85` 合入。已接收 01–36 共 36/48 票。第 41 票已解锁，第 37、40 票继续实施，第 38 票等待第 37 票。见[第 34 票合入验收](validation-34-merge.md)。

2026-11-29，第 35 票完成声明本地验收，以 `2cf71a1` 合入。已接收 01–33、35、36 共 35/48 票。第 34、37、40 票继续实施，第 38 票等待第 37 票，第 41 票等待第 34 票。见[第 35 票合入验收](validation-35-merge.md)。

2026-11-29，第 34、35、37、40 票均已在独立工作树领取，累计接收 34/48 票。

2026-11-29，第 31、36 票完成 Linux／Windows x86_64 声明范围的本地验收，以 `f2443af` 合入。已接收 01–33、36 共 34/48 票。第 34、35 票已领取，第 37、40 票的直接前置已满足，可领取。见[第 31、36 票合入验收](validation-31-36-merge.md)。

2026-11-29，第 34、35 票已在独立工作树领取。第 31、36 票从已验证的组合候选继续修复独立审查中的选项声明和子进程准入问题。已本地接收 32/48 票。见[组合候选续审](review-32-33-36-continuation.md#31-32-33-36-组合候选)。

2026-11-29，第 32 票完成真实 TTY／Console 的声明本地验收。已接收 01–30、32、33 共 32/48 票，第 34、35 票已解锁，第 31、36 票继续推进。见[第 32 票合入验收](validation-32-merge.md)。

2026-11-29，第 33 票完成非 TTY readline 的声明本地验收。已接收 01–30、33 共 31/48 票。第 34 票等待第 32 票完成。第 31、32、36 票继续推进。见[第 33 票合入验收](validation-33-merge.md)。

2026-11-29，第 31 票已领取。第 32、33、36 票已有固定候选和双宿主定向原件。独立 Windows CLI 的启动前 Console 恢复，以及第 33、36 票复审中的超限通道和物理退役补验继续推进。已本地接收 30/48 票。见[候选续审](review-32-33-36-continuation.md)。

2026-11-29，第 25、29 票完成组合验收，01–30 共 30/48 票已接收。第 32、33、36 票已从第 30 票完成后的集成基线领取，第 31 票可领取。见[第 25、29 票合入验收](validation-25-29-merge.md)。

2026-11-29，第 30 票完成声明本地验收，已接收 28/48 票，即 01–24、26–28、30。第 31、32、33、36 票的前置已满足。第 25、29 票的修复候选继续做组合验收。见[第 30 票的组合验证](review-24-28-29-30-continuation.md#30-组合验证)。

2026-11-29，第 28 票完成声明本地验收，已接收 27/48 票，即 01–24、26–28。第 25、29、30 票已有独立候选和定向原件，正在进行独立复审与组合复验。见[本轮续审](review-24-28-29-30-continuation.md)。

2026-11-29，第 24 票经独立两轴审查后完成声明本地验收，已接收 26/48 票，即 01–24、26、27。第 25 票的直接前置已满足，尚待领取。正式 M3、其余原生目标、实际 64 KiB、耐久、严格证据、旧 M2 欠项和发布门禁待验。见[第 24 票的合入记录](issues/24-duplex-transform-pipe.md#comments)。

2026-11-28，已从 `cdc630d` 在独立工作树领取第 24、29 票。第 24 票的固定 Node 对照记录了 Duplex 类身份和 `allowHalfOpen: false` 的半关闭顺序。第 30 票已保留文件重定向、EOF 和二进制输出的双宿主对照。第 28 票的 `c567d34` 同步文件用例在 Ubuntu 通过 8 项、Windows 通过 7 项，真实 Linux 符号链接和 Windows junction 另有通过记录。`e1bef00` 的 callback／Promise `stat` 和 `lstat` 在两端完成首轮对照。已接收票数为 25/48。

2026-11-28，第 21、23、27 票在 Ubuntu 和 Windows x86_64 完成各自声明本地验收。已接收 25/48 票，即 01–23、26、27。第 24、29、30 票的直接前置已接收，第 28 票在独立工作树推进。正式 M3、其余原生目标、实际 64 KiB、耐久、严格证据、旧 M2 欠项和发布门禁待验。见[合入验收](validation-21-23-27-merge.md)。

2026-11-28，已复核第 21、23、27 票的固定供应和独立两轴材料。第 23 票的 Readable 队列账本及解码额度、第 27 票的异步文件编码已用固定 Node 和 Ubuntu 供应复现，待修复后接收。第 28 票从 `041eb7c` 在 `codex/qaplet-m3-28` 领取，首个公开 `statSync`／`lstatSync` 对照在固定 Node 通过，在第 26 票供应复现缺失。已接收范围为 22/48 票。见[本轮复审](review-21-23-27-continuation.md)。

2026-11-28：第 21 票有三处已复现的拒绝事件偏差，修复工作树为 `codex/qaplet-m3-21-rejection-repair`。[复审与反例](review-21-rejection-batches.md)

第 27 票 `455395d` 已组合第 14 票的内建同步，在 Ubuntu 和 Windows 各通过 5 项对照，Linux 包外 C 完成 FIFO 持有与 Abort 部分写入验证。本票仍在独立分支 `codex/qaplet-m3-27`。第 23 票 `9d3a54d` 的首个 Readable 对照在两端匹配，扩展候选 `e037eee` 在 Windows 通过生命周期、跨块解码和默认额度检查，继续在 `codex/qaplet-m3-23` 验证。

2026-11-28，第 14 票以 `90fb596` 无快进合入并完成声明的 Ubuntu 和 Windows x86_64 本地互操作验收。已接收 22/48 票，即 01–20、22、26。固定供应同时通过第 22 票 Writable 定向回归。正式 M3、其余原生目标、实际 64 KiB 页、耐久、严格证据、旧 M2 欠项和发布门禁待验。见[第 14 票合入验收](validation-14-merge.md)。

2026-11-28，第 22 票以 `5562c29` 无快进合入，完成声明本地范围验收。已接收 21/48 票，即 01–13、15–20、22、26。正式 M3、其余原生目标、实际 64 KiB 页、耐久、严格证据、旧 M2 欠项和发布门禁待验。见[第 22 票合入验收](validation-22-merge.md)。

2026-11-28：第 14、21、22 票的固定候选已建立独立审查材料。第 22 票的双轴复审确认 `_final` 错误偏序和 stop 负测观测缺口，修复在 `codex/qaplet-m3-22-final-order` 推进，见[复审与公开复现](review-22-final-order.md)。第 27 票已从 `a554360` 在独立工作树领取，固定 Node 与旧 Ubuntu 制品已取得 `fs.open` 回调的公开对照红线。

第 14 票复审确认同步 `require(ESM)` 缺少 `require.cache` 条目，固定 Node 与 Ubuntu 供应的 Windows APE 已复现。候选进入修复，见[复审与公开复现](review-14-require-cache.md)。

2026-11-27：已接收 20/48 票的声明本地范围，即 01–13、15–20、26。20 以 `ffbe06d5` 无快进合入并解锁 21。14 和 22 在独立工作树实施或复审。正式 M3、其余原生目标、实际 64 KiB 页、耐久、严格证据、旧 M2 欠项和发布门禁待验。见[20 合入验收](validation-20-merge.md)、[15 合入验收](validation-15-merge.md)。

2026-11-19：19完整候选4f68b5a（产品4ca040a）经fresh完整Standards／Spec零发现，以0080c2d955ed32efdd51f561ddc924ab7d4f1c19无快进合入并完成声明local范围验收，见[19合入验收](validation-19-merge.md)。01–12、16、19及26已接收各自范围；13／17／18仍in_progress，14／15仍not_started。20的直接前置19已满足，但仍blocked by 17；原DAG、Status ready-for-agent及其他已解锁未领取票状态保持。父M3及正式五原生／实际64KiB／耐久／严格证据／旧M2／发布门禁不由此完成。

初始frontier 01/02/03已合入9326cbe，04合入23e3c46，05合入eec8b23，11已审组件合入cada15a3，06合入42fbd888。09最终候选4e0a1a0经有效两轴零发现复审，以557ee3d无快进合入；[合入验收](validation-09-merge.md)记录其Buffer/text/backing/input/error/retirement声明范围。Status仍ready-for-agent，Execution state按各票单独记录。05/06/11此前组合成绩与09新037c22c定向成绩保持各自实际源码，不重签旧结果。

07完整process实例视图及OS身份以c8dab572无快进合入，本票声明范围completed，见[07合入验收](validation-07-merge.md)。01–11均已接收各自声明范围；10的NaN sign/payload差异仍为精确partial/not_run，不声称Oracle字节一致。12与26均已接收声明范围并保留表列直接依赖；其余票按各自直接前置推进。父M3与正式五平台/耐久/严格证据/实际64K/发布门禁保持未完成。

40/41按其真实能力前置推进，43/44/45/46在42交接固定供应输入后可并行；47汇总严格判定，48完成独立审查与最终集成。M2旧欠项不是虚构的统一开发阻塞，也不由M3成绩抹除。

## 每票的完成方式

- 从[父规格](spec.md)、本票coverage字段和[覆盖表](coverage.md)读取完整合同。必要prefactor先在相关纵向票内保持旧模式检查为绿，不预设全仓大改。
- 本票是可独立演示/复验的纵向交付，包含公开接口、实际行为和正负验收；使用新鲜上下文时无需重新问Q5／Q47／Q53的测试边界。
- 首次接入即执行B22适用有限预算、B20错误/首因、B21能力/类型，以及stop/close/物理退役安全。38/39负责混合与一致性核验，不承接被延后的基本安全。
- 功能票记录自己的适用定向检查、已验平台和缺失项；43–48负责正式全范围门禁。local_complete、formal_complete、release_ready分别报告，未实跑不verified，不用旧原件填当前成绩。
- 预算、背压、逻辑取消/结果交付、owner handoff、物理退出及native quiescence分别核对；至少保留一个执行者尚未退出的负向例，不能为测试提前释放。
- 使用公开CLI、包外纯C和固定Node同fixture差分；真实OS/TTY/信号/重定向与受控故障/引擎probe各自留证，不断言私有字段、分配次数或全文消息。
- Ubuntu构建/供应CLI、SDK和示例，其他宿主消费供应字节；复用[开发入口](../../docs/development.md)及仓库根缓存。票据发布不触发CI、不推送、不改变环境或输入锁。
- 更新本票领取/执行/验收状态与Comments；不因子票局部成功关闭父规格。当前没有任何实现或平台通过的新增声明。

## 范围与领域依据

使用[领域术语](../../GLOSSARY.md)，遵守[ADR0005](../../docs/adr/0005-m1-runtime-lifetime-boundary.md)、[0006](../../docs/adr/0006-m1-frozen-module-identity.md)、[0007](../../docs/adr/0007-m1-cooperative-resource-failure.md)及Node模式[0008](../../docs/adr/0008-node-mode-and-host-process-boundary.md)、[0009](../../docs/adr/0009-node-module-cache-boundaries.md)、[0010](../../docs/adr/0010-node-application-and-active-execution.md)、[0011](../../docs/adr/0011-node-exit-and-managed-resources.md)、[0012](../../docs/adr/0012-node-capability-source-and-api-shape.md)。正式审查前按[独立材料规则](../../docs/agents/review.md)生成并验证两轴packet。

## Comments

2026-11-07：用户调用to-tickets后确认48张提案；发布至43时因C盘空间不足中断。

2026-11-08：用户释放空间后恢复，补齐44–48及索引/覆盖表；保持批准的标题/直接依赖/交付范围。48票均ready-for-agent，父规格与设计原字节保持，未开始实施。

2026-11-19：12以f7360e99无快进合入并在2c51b22完成声明范围验收，01–12及26已接收。直接frontier为13／14／15／16／19；其中13与16已由fresh上下文从2c51b22领取并行实施，Execution为in_progress，14／15／19保持not_started。表中Status继续ready-for-agent，原DAG不变。参见[12合入验收](validation-12-merge.md)；父M3与正式门禁仍未完成。

2026-11-19：利用可用并行槽，已解锁19由fresh implement_19_strong_exit领取，Execution为in_progress；当前13／16／19在独立工作树推进，14／15仍not_started。原DAG、Status及各票公开验证／独立审查／根验收责任不变。

2026-11-19：16通过完整独立两轴及根合入验收，Execution completed。当前已接收01–12、16、26；13／19继续独立in_progress，14／15及新解锁17／18／22／23／27／28未领取。其余状态和原DAG保持，参见[16根验收](validation-16-merge.md)。

2026-11-19：16已在85c99ce完成声明范围验收；当前01–12、16、26已接收。直接解锁17／18／22／23／27／28，其中17由fresh implement_17_timers从已验集成基线正式领取，Execution为in_progress，其他新解锁票仍not_started；13／19继续独立实施，14／15仍not_started。Status和原DAG保持，父M3及正式门禁未完成。

2026-11-19：18的直接前置16已完成声明范围接收，fresh implement_18_active_budget正式领取，Execution为in_progress。当前已接收01–12、16、26；13处于独立修整，19最终候选处于完整两轴审查，17保存第三检查点仍in_progress。14／15及其他解锁未领取票不由此推进；新18先源码／公开red，编译由root协调。原DAG、Status、父spec与正式门禁保持。

2026-11-19：19声明local范围接收，完整审查及根验收见[validation-19-merge](validation-19-merge.md)。当前接收01–12、16、19、26；13／17／18仍in_progress、14／15仍not_started，20仍等待17，直接依赖与Status不变。

2026-11-19：19在8ea4374完成本地声明范围验收；当前已接收01–12、16、19、26，13／17／18继续in_progress。14由fresh implement_14_interop从已验8ea4374正式领取，Execution为in_progress；15及其他解锁未领取票仍not_started，20继续等待17。原DAG、Status、父spec和正式门禁保持。

2026-11-27：18 以 `d24c06e` 合入并完成声明的 Linux/Windows x86_64 本地范围验收，见[18 合入验收](validation-18-merge.md)。已接收 01–12、16、18、19、26 各自声明范围。正式 M3、其余原生目标、实际 64 KiB、耐久、严格证据及发布门禁待验。

2026-11-28，第 21、23、27 票 Execution 为 `completed`。组合行为 `cc78447` 与能力查询跟进 `3d6d076` 保留各自供应和执行身份。见[合入验收](validation-21-23-27-merge.md)。

2026-11-29，第 45 票完成 `e559ef4` 固定供应的实际 ARM64 64 KiB 验收。同一产品通过单进程 1000 生命周期、100 混合及真实 POSIX、包外 C、原版应用和固定 Oracle 合同。执行状态跟踪下一固定产品的补验，见[只读证据选择与重放](validation-45-arm64-64k.md)。

2026-12-01，M3 已接收 44/48 票。第 43、44 票继续收集固定供件的正式原件，第 47 票等待两票，第 48 票等待第 47 票。第八轮代码 `26c6c63` 已在 `codex/m3-acceptance` 触发 GitHub 验收。[已执行结果与原件](validation-github-ci.md#第七轮-github-验收) · [第八轮候选](validation-github-ci.md#第八轮候选)

2026-12-01，M3 已接收 45/48 票。第 43 票的第十四轮五原生验收已独立回放八份原件，各目标尚有 167–175 项必需合同待执行。第 47 票等待第 43 票，第 48 票等待第 47 票。[第十四轮原件和回读](validation-43-round14-verified.md)
