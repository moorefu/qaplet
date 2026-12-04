# 正式 M3：任务覆盖与完整默认预算

**Published:** 2026-11-08。依据用户确认的48张提案及[正式规格](spec.md)生成；这是分工/追踪，不是实现或测试成绩。
**Scope:** Q1–Q53、US-001–140、B01–24、AC-M3-01–12、GX-01–12及B22全部45行默认值均有责任票。共享合同需相关票共同完成，表中编号不是单票替代全部父需求的声明。
**Execution state:** in_progress。2026-11-18从01/02/03开始实施；本覆盖表仍仅记录分工，实际case与完成状态见[实施记录](implementation.md)及各票证据，不据本表签发通过。

## 决策覆盖

| 决策 | 主题 | 责任票 |
| --- | --- | --- |
| Q1 | 正式 M3 范围及 M2 连续性 | [03](issues/03-node-mode-file-entry.md)、[44](issues/44-new-input-regression-continuity.md)、[48](issues/48-final-independent-review.md) |
| Q2 | 十二组与真实应用最低线 | [40](issues/40-commander-file-cli.md)、[41](issues/41-clack-config-wizard.md) |
| Q3 | 显式固定 Node 模式 | [03](issues/03-node-mode-file-entry.md) |
| Q4 | process 实例边界 | [07](issues/07-process-instance-view.md)、[19](issues/19-strong-process-exit.md) |
| Q5 | 公开验收接缝 | [01](issues/01-node-oracle-differential.md)、[42](issues/42-relocatable-sdk-c-host.md)、[48](issues/48-final-independent-review.md) |
| Q6 | 一次应用及有限返回 | [03](issues/03-node-mode-file-entry.md)、[20](issues/20-natural-finish-app-result.md) |
| Q7 | 格式判定 | [12](issues/12-node-format-esm-identity.md) |
| Q8 | 文件/包解析 | [11](issues/11-cjs-cache-cycles.md)、[13](issues/13-package-resolver-cache.md) |
| Q9 | CJS 缓存/失败 | [11](issues/11-cjs-cache-cycles.md) |
| Q10 | 完整 URL 身份 | [12](issues/12-node-format-esm-identity.md)、[15](issues/15-json-module-cache.md) |
| Q11 | 双向互操作 | [14](issues/14-esm-cjs-interop.md) |
| Q12 | nextTick 与检查点 | [16](issues/16-nexttick-checkpoints.md) |
| Q13 | 当前实例视图/快照 | [07](issues/07-process-instance-view.md)、[08](issues/08-path-whatwg-url.md)、[36](issues/36-spawn-managed-child.md) |
| Q14 | argv/真实启动身份 | [07](issues/07-process-instance-view.md) |
| Q15 | 内建/全局身份 | [04](issues/04-builtin-capability-discovery.md)、[07](issues/07-process-instance-view.md)、[09](issues/09-buffer-text-backing.md)、[14](issues/14-esm-cjs-interop.md)、[30](issues/30-stdio-redirection.md)、[32](issues/32-tty-unicode-restoration.md) |
| Q16 | 活跃执行模型 | [18](issues/18-active-budget-performance.md) |
| Q17 | beforeExit/自然完成 | [20](issues/20-natural-finish-app-result.md) |
| Q18 | 强 exit/不跑 SDK 清理 JS | [19](issues/19-strong-process-exit.md)、[20](issues/20-natural-finish-app-result.md)、[38](issues/38-mixed-termination-close.md) |
| Q19 | 异常/拒绝默认 throw | [21](issues/21-exception-rejection-events.md) |
| Q20 | 活跃账本/基础默认 | [16](issues/16-nexttick-checkpoints.md)、[18](issues/18-active-budget-performance.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Q21 | Buffer 子集 | [09](issues/09-buffer-text-backing.md)、[10](issues/10-buffer-numeric.md) |
| Q22 | EventEmitter 子集 | [05](issues/05-event-emitter.md) |
| Q23 | Stream 子集 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[25](issues/25-pipeline-finished.md) |
| Q24 | FS 子集/异步边界 | [26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md) |
| Q25 | Timers/Abort/时钟 | [06](issues/06-event-target-abort.md)、[17](issues/17-node-timers-phases.md)、[18](issues/18-active-budget-performance.md)、[37](issues/37-execfile-cancel-maxbuffer.md) |
| Q26 | SDK stdio 映射 | [03](issues/03-node-mode-file-entry.md)、[30](issues/30-stdio-redirection.md)、[32](issues/32-tty-unicode-restoration.md) |
| Q27 | 直接 child 托管 | [36](issues/36-spawn-managed-child.md) |
| Q28 | 精确真实 npm 输入 | [02](issues/02-npm-offline-input-closure.md)、[40](issues/40-commander-file-cli.md)、[41](issues/41-clack-config-wizard.md) |
| Q29 | 新增完整预算 | [05](issues/05-event-emitter.md)、[06](issues/06-event-target-abort.md)、[09](issues/09-buffer-text-backing.md)、[22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[26](issues/26-logical-fd-sync-files.md)、[28](issues/28-directory-metadata-mutation.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Q30 | Stream 选项/取消/硬限 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[25](issues/25-pipeline-finished.md)、[29](issues/29-file-stream-ownership.md) |
| Q31 | 逻辑 fd/FileHandle/流 | [26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[29](issues/29-file-stream-ownership.md) |
| Q32 | Readline/TTY/Unicode | [32](issues/32-tty-unicode-restoration.md)、[33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[41](issues/41-clack-config-wizard.md) |
| Q33 | cache/配置/失败分类 | [11](issues/11-cjs-cache-cycles.md)、[13](issues/13-package-resolver-cache.md)、[15](issues/15-json-module-cache.md) |
| Q34 | JSON/module/解码 | [12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[14](issues/14-esm-cjs-interop.md)、[15](issues/15-json-module-cache.md) |
| Q35 | 条件/symlink profile | [12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md) |
| Q36 | Path/URL/辅助闭包 | [06](issues/06-event-target-abort.md)、[08](issues/08-path-whatwg-url.md)、[09](issues/09-buffer-text-backing.md)、[28](issues/28-directory-metadata-mutation.md)、[31](issues/31-util-console.md) |
| Q37 | 真实身份/env/cwd | [07](issues/07-process-instance-view.md)、[08](issues/08-path-whatwg-url.md) |
| Q38 | 调度偏序/混用 | [16](issues/16-nexttick-checkpoints.md)、[17](issues/17-node-timers-phases.md) |
| Q39 | 信号/raw 输入 | [35](issues/35-signal-routing.md) |
| Q40 | child 信号/超时/缓冲 | [36](issues/36-spawn-managed-child.md)、[37](issues/37-execfile-cancel-maxbuffer.md) |
| Q41 | 异步输出/排空/清理 | [30](issues/30-stdio-redirection.md)、[32](issues/32-tty-unicode-restoration.md)、[38](issues/38-mixed-termination-close.md) |
| Q42 | 应用码/核心/native 分轴 | [03](issues/03-node-mode-file-entry.md)、[19](issues/19-strong-process-exit.md)、[20](issues/20-natural-finish-app-result.md)、[38](issues/38-mixed-termination-close.md) |
| Q43 | CLI/独立 SDK/无 eval | [03](issues/03-node-mode-file-entry.md)、[42](issues/42-relocatable-sdk-c-host.md) |
| Q44 | 错误字段/通道/安全诊断 | [04](issues/04-builtin-capability-discovery.md)、[21](issues/21-exception-rejection-events.md)、[25](issues/25-pipeline-finished.md)、[27](issues/27-async-files-filehandle.md)、[31](issues/31-util-console.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Q45 | 内建身份/缺失 API 形状 | [04](issues/04-builtin-capability-discovery.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Q46 | 矩阵/查询/类型同源 | [04](issues/04-builtin-capability-discovery.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Q47 | 差分/精确差异 | [01](issues/01-node-oracle-differential.md)、[47](issues/47-strict-evidence-reader.md) |
| Q48 | 十二组/真实应用正负场景 | [02](issues/02-npm-offline-input-closure.md)、[34](issues/34-readline-editing-keypress.md)、[40](issues/40-commander-file-cli.md)、[41](issues/41-clack-config-wizard.md) |
| Q49 | 本地/五原生/实际 64K | [43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[47](issues/47-strict-evidence-reader.md) |
| Q50 | 循环/小时长测 | [43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[46](issues/46-linux-windows-soak.md) |
| Q51 | 强退出/活跃敏感 probe/新输入 | [18](issues/18-active-budget-performance.md)、[19](issues/19-strong-process-exit.md)、[38](issues/38-mixed-termination-close.md)、[44](issues/44-new-input-regression-continuity.md) |
| Q52 | 搬迁/供应/严格证据/审查 | [02](issues/02-npm-offline-input-closure.md)、[42](issues/42-relocatable-sdk-c-host.md)、[44](issues/44-new-input-regression-continuity.md)、[47](issues/47-strict-evidence-reader.md)、[48](issues/48-final-independent-review.md) |
| Q53 | 共同理解/固定测试边界 | [01](issues/01-node-oracle-differential.md)、[48](issues/48-final-independent-review.md) |

## 用户故事覆盖

保留父规格原编号与文字；同一故事涉及多个增量时，由所列票共同交付，最终由39及正式门禁核验完整性。

| 故事 | 父规格用户故事 | 责任票 |
| --- | --- | --- |
| US-001 | 作为 CLI 用户，我希望显式选择 Node 兼容模式，以便运行声明支持的 Node 文件应用。 | [03](issues/03-node-mode-file-entry.md) |
| US-002 | 作为既有用户，我希望旧 run/eval 保持原合同，以便升级后不会重新解释旧应用。 | [03](issues/03-node-mode-file-entry.md) |
| US-003 | 作为 SDK 集成者，我希望独立创建 Node 模式 Runtime，以便清楚选择新增语义。 | [03](issues/03-node-mode-file-entry.md) |
| US-004 | 作为 SDK 集成者，我希望旧结构、枚举及 ABI 保持兼容，以便既有 C Host 继续消费 SDK。 | [03](issues/03-node-mode-file-entry.md) |
| US-005 | 作为宿主开发者，我希望创建后模式固定，以便全局环境和解析规则不会运行中切换。 | [03](issues/03-node-mode-file-entry.md) |
| US-006 | 作为宿主开发者，我希望单 Runtime 只启动一次 Node 应用，以便应用状态具有明确归属。 | [03](issues/03-node-mode-file-entry.md) |
| US-007 | 作为宿主开发者，我希望多次驱动推进同一应用，以便接入自己的事件循环。 | [03](issues/03-node-mode-file-entry.md) |
| US-008 | 作为宿主开发者，我希望暂时空闲与最终完成可区分，以便不会提前丢弃交互应用。 | [03](issues/03-node-mode-file-entry.md) |
| US-009 | 作为 SDK 使用者，我希望 Node eval 明确拒绝，以便不会依赖未定义的源码上下文。 | [03](issues/03-node-mode-file-entry.md) |
| US-010 | 作为 SDK 使用者，我希望线程和重入规则保持稳定，以便拒绝路径不会执行 JS。 | [03](issues/03-node-mode-file-entry.md) |
| US-011 | 作为宿主开发者，我希望显式配置每条标准流，以便 Runtime 不意外接管宿主输入输出。 | [03](issues/03-node-mode-file-entry.md) |
| US-012 | 作为宿主开发者，我希望创建输入被安全复制、借用资源保留期明确，以便不会留下悬空引用。 | [03](issues/03-node-mode-file-entry.md) |
| US-013 | 作为 SDK 使用者，我希望查询有效限额、兼容目标和应用结果，以便判断实例实际能力。 | [03](issues/03-node-mode-file-entry.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| US-014 | 作为 SDK 使用者，我希望应用结束后仍显式 close/quiesce/destroy，以便掌握最终释放时机。 | [03](issues/03-node-mode-file-entry.md)、[38](issues/38-mixed-termination-close.md) |
| US-015 | 作为应用作者，我希望 .mjs/.cjs/package type 按声明规则选择格式，以便模块不会被错误执行。 | [12](issues/12-node-format-esm-identity.md) |
| US-016 | 作为应用作者，我希望无标记 .js 使用固定 Oracle 的语法判定，以便 ESM/CJS 行为可预测。 | [12](issues/12-node-format-esm-identity.md) |
| US-017 | 作为应用作者，我希望运行时异常不会触发另一格式重跑，以便副作用不会重复。 | [12](issues/12-node-format-esm-identity.md) |
| US-018 | 作为应用作者，我希望 require 与 ESM 使用各自的文件搜索规则，以便错误路径符合声明合同。 | [11](issues/11-cjs-cache-cycles.md) |
| US-019 | 作为包作者，我希望 exports/imports/main、自引用及 node_modules 可用，以便原发布包无需改写。 | [13](issues/13-package-resolver-cache.md) |
| US-020 | 作为包作者，我希望解析条件和符号链接 profile 固定，以便不同消费端选择一致入口。 | [13](issues/13-package-resolver-cache.md) |
| US-021 | 作为应用作者，我希望完整 file URL 区分 query/fragment，以便模块身份符合 Node 模式约定。 | [12](issues/12-node-format-esm-identity.md) |
| US-022 | 作为 CJS 作者，我希望循环加载先缓存部分导出，以便循环图可正确工作。 | [11](issues/11-cjs-cache-cycles.md) |
| US-023 | 作为 CJS 作者，我希望普通执行失败后可重试当前模块，以便不会被旧 ESM 失败策略永久阻断。 | [11](issues/11-cjs-cache-cycles.md) |
| US-024 | 作为 CJS 作者，我希望读取、注入、替换和删除 require.cache，以便使用声明的缓存控制。 | [11](issues/11-cjs-cache-cycles.md) |
| US-025 | 作为应用作者，我希望配置缓存与执行缓存各有边界，以便重载不会意外重解析固定元数据。 | [13](issues/13-package-resolver-cache.md) |
| US-026 | 作为应用作者，我希望同步图 require(ESM) 可用而 TLA 图明确拒绝，以便互操作没有隐藏等待。 | [14](issues/14-esm-cjs-interop.md) |
| US-027 | 作为包作者，我希望 CJS namespace、静态 named 和特殊导出按清单验收，以便不会收到伪造 live exports。 | [14](issues/14-esm-cjs-interop.md) |
| US-028 | 作为应用作者，我希望 JSON、createRequire、require.resolve 和内建导出同步可用，以便完成真实包加载闭环。 | [13](issues/13-package-resolver-cache.md)、[14](issues/14-esm-cjs-interop.md)、[15](issues/15-json-module-cache.md) |
| US-029 | 作为嵌入宿主，我希望 env 修改限于当前实例，以便多个应用不会互相污染。 | [07](issues/07-process-instance-view.md) |
| US-030 | 作为嵌入宿主，我希望 cwd 修改不改变宿主进程，以便宿主其他线程继续安全工作。 | [07](issues/07-process-instance-view.md) |
| US-031 | 作为 Windows 应用作者，我希望盘符相对路径、UNC 和根相对路径经过真实验证，以便不会套用 POSIX 假设。 | [07](issues/07-process-instance-view.md) |
| US-032 | 作为应用作者，我希望 FS、path 和子进程读取当前实例视图，以便修改 env/cwd 后行为一致。 | [07](issues/07-process-instance-view.md) |
| US-033 | 作为应用作者，我希望已接受操作保存提交时视图，以便后续修改不会改变在途工作。 | [07](issues/07-process-instance-view.md) |
| US-034 | 作为模块作者，我希望相对导入仍相对调用模块，以便 chdir 不改变模块依赖。 | [07](issues/07-process-instance-view.md) |
| US-035 | 作为既有用户，我希望 qaplet:* 的初始快照及显式路径合同保持，以便混用时边界明确。 | [07](issues/07-process-instance-view.md) |
| US-036 | 作为 CLI 用户，我希望 argv 指向真实启动器与规范文件入口，以便参数和重启身份可诊断。 | [07](issues/07-process-instance-view.md) |
| US-037 | 作为 SDK 集成者，我希望显式提供应用 argv 并区分宿主与 JS launcher，以便不会误启动任意宿主。 | [07](issues/07-process-instance-view.md) |
| US-038 | 作为应用作者，我希望看到真实 Qaplet/QuickJS 版本，以便正确识别运行环境。 | [07](issues/07-process-instance-view.md) |
| US-039 | 作为维护者，我希望 Oracle 兼容目标单独查询，以便版本身份不会掩盖部分支持。 | [04](issues/04-builtin-capability-discovery.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| US-040 | 作为应用作者，我希望 os.homedir/tmpdir 使用当前环境覆盖及 OS 回退，以便配置目录可预测。 | [07](issues/07-process-instance-view.md) |
| US-041 | 作为应用作者，我希望 process、Buffer、performance 与内建导出共享正确身份，以便跨导入状态一致。 | [07](issues/07-process-instance-view.md) |
| US-042 | 作为宿主开发者，我希望 process.exit 仅结束应用，以便嵌入进程继续服务其他 Runtime。 | [19](issues/19-strong-process-exit.md) |
| US-043 | 作为应用作者，我希望 nextTick 与 Promise 在 CJS/ESM/回调中保持声明顺序，以便异步逻辑稳定。 | [16](issues/16-nexttick-checkpoints.md) |
| US-044 | 作为应用作者，我希望配额暂停不改变检查点或 I/O 阶段，以便短驱动与连续驱动语义一致。 | [16](issues/16-nexttick-checkpoints.md) |
| US-045 | 作为应用作者，我希望 timer/immediate/I/O 按因果偏序验收，以便合理竞争不会被误判。 | [17](issues/17-node-timers-phases.md) |
| US-046 | 作为交互应用作者，我希望纯输入等待不消耗活跃期限，以便用户可以停留超过三十秒。 | [18](issues/18-active-budget-performance.md) |
| US-047 | 作为 SDK 使用者，我希望交还宿主的停留不消耗活跃期限，以便宿主调度不会误杀应用。 | [18](issues/18-active-budget-performance.md) |
| US-048 | 作为宿主开发者，我希望 JS、GC 与同步 native 计入活跃账本，以便同步工作不能绕过预算。 | [18](issues/18-active-budget-performance.md) |
| US-049 | 作为宿主开发者，我希望无限 nextTick/jobs 链受累计额度约束，以便不会无限占用 owner。 | [18](issues/18-active-budget-performance.md) |
| US-050 | 作为宿主开发者，我希望可另设应用总 deadline，以便需要时限制总体等待。 | [18](issues/18-active-budget-performance.md) |
| US-051 | 作为应用作者，我希望 beforeExit 可建立新工作并再次触发，以便自然结束前完成合法收尾。 | [20](issues/20-natural-finish-app-result.md) |
| US-052 | 作为应用作者，我希望最终 exit 只同步执行一次，以便不会被异步工作再次复活。 | [20](issues/20-natural-finish-app-result.md) |
| US-053 | 作为宿主开发者，我希望 process.exit 穿过 async/Promise 包装后仍阻止续行，以便强退出合同真实有效。 | [19](issues/19-strong-process-exit.md) |
| US-054 | 作为应用作者，我希望普通异常和拒绝事件按默认 throw 策略工作，以便监听器行为可预测。 | [21](issues/21-exception-rejection-events.md) |
| US-055 | 作为 SDK 使用者，我希望 exitCode、应用原因、核心首因及原生清理分别报告，以便识别失败来源。 | [20](issues/20-natural-finish-app-result.md)、[38](issues/38-mixed-termination-close.md) |
| US-056 | 作为维护者，我希望未结算 TLA 即使最终码为零也不被记成入口成功，以便结果不会失真。 | [20](issues/20-natural-finish-app-result.md) |
| US-057 | 作为应用作者，我希望声明的 Buffer 构造与静态方法可用，以便操作真实二进制内容。 | [09](issues/09-buffer-text-backing.md) |
| US-058 | 作为应用作者，我希望文本编码及非法/截断输入按 Oracle 处理，以便跨端数据一致。 | [09](issues/09-buffer-text-backing.md) |
| US-059 | 作为应用作者，我希望整数、BigInt 和浮点读写验证边界，以便不会产生静默越界。 | [10](issues/10-buffer-numeric.md) |
| US-060 | 作为应用作者，我希望 Buffer 共享视图与复制有明确语义，以便修改与内存持有可预测。 | [09](issues/09-buffer-text-backing.md) |
| US-061 | 作为宿主开发者，我希望 allocUnsafe 也清零并公开这一差异，以便不暴露未初始化存储。 | [09](issues/09-buffer-text-backing.md) |
| US-062 | 作为宿主开发者，我希望单 Buffer 和 backing 总量受限，以便别名不会绕过实际持有计费。 | [09](issues/09-buffer-text-backing.md) |
| US-063 | 作为应用作者，我希望 EventEmitter 按同步注册顺序及正确 this 派发，以便已有事件代码可用。 | [05](issues/05-event-emitter.md) |
| US-064 | 作为应用作者，我希望 once、重复监听和派发中增删保持合同，以便重入时不会重复或遗漏。 | [05](issues/05-event-emitter.md) |
| US-065 | 作为应用作者，我希望监听查询、prepend 和删除通知可用，以便管理监听生命周期。 | [05](issues/05-event-emitter.md) |
| US-066 | 作为应用作者，我希望无人监听的 error 正确抛错，以便错误不会被静默吞掉。 | [05](issues/05-event-emitter.md) |
| US-067 | 作为宿主开发者，我希望警告阈值与监听硬限分开，以便 setMaxListeners 不解除资源上限。 | [05](issues/05-event-emitter.md) |
| US-068 | 作为应用作者，我希望 EventTarget 与 EventEmitter 各遵循自身合同，以便 Abort 等 API 正常协作。 | [06](issues/06-event-target-abort.md) |
| US-069 | 作为 SDK 使用者，我希望预检超限仅拒绝当前操作，以便仍可处理错误并退出。 | [21](issues/21-exception-rejection-events.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| US-070 | 作为 SDK 使用者，我希望实际分配或核心失败保留不可恢复首因，以便捕获异常不能掩盖损坏状态。 | [21](issues/21-exception-rejection-events.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| US-071 | 作为应用作者，我希望五种声明 Stream 类型及继承关系可用，以便组合真实数据管线。 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md) |
| US-072 | 作为 Stream 作者，我希望核心 hooks、字节和对象模式可用，以便实现自定义流。 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md) |
| US-073 | 作为应用作者，我希望 read/push/pause/resume/pipe/unpipe 按合同工作，以便控制消费速度。 | [23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md) |
| US-074 | 作为应用作者，我希望 write(false) 仍代表已接受数据，以便不会错误重试造成重复。 | [22](issues/22-writable-backpressure.md) |
| US-075 | 作为应用作者，我希望 HWM 与硬队列限额区分，以便正确处理背压和容量拒绝。 | [22](issues/22-writable-backpressure.md)、[24](issues/24-duplex-transform-pipe.md) |
| US-076 | 作为宿主开发者，我希望双侧及实例队列在接受前受限，以便大量流不能无限累积。 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md) |
| US-077 | 作为应用作者，我希望跨块解码保留字符边界，以便 Unicode 不会因分块损坏。 | [23](issues/23-readable-decoding-iterator.md) |
| US-078 | 作为应用作者，我希望 end、drain、半关闭和 destroy 有不同结果，以便选择正确结束方式。 | [22](issues/22-writable-backpressure.md)、[24](issues/24-duplex-transform-pipe.md) |
| US-079 | 作为应用作者，我希望 async iterator 和 pipeline 可用，以便逐步消费数据并传播错误。 | [23](issues/23-readable-decoding-iterator.md)、[25](issues/25-pipeline-finished.md) |
| US-080 | 作为应用作者，我希望 callback 与 Promise pipeline/finished 保留各自通道，以便错误不会同步偷换。 | [25](issues/25-pipeline-finished.md) |
| US-081 | 作为应用作者，我希望 pipeline Abort 销毁管线而 finished Abort 仅停止等待，以便取消责任明确。 | [25](issues/25-pipeline-finished.md) |
| US-082 | 作为应用作者，我希望 finished 默认保留监听及显式 cleanup 可验证，以便不依赖错误的自动清理假设。 | [25](issues/25-pipeline-finished.md) |
| US-083 | 作为应用作者，我希望正常输出排空包含 owner 回调交接，以便最后一段输出不会提前丢失。 | [30](issues/30-stdio-redirection.md)、[38](issues/38-mixed-termination-close.md) |
| US-084 | 作为宿主开发者，我希望内部原生分块不凭空增加 JS 回调，以便 Stream 语义不受实现块大小影响。 | [23](issues/23-readable-decoding-iterator.md)、[38](issues/38-mixed-termination-close.md) |
| US-085 | 作为应用作者，我希望声明的高层 FS 有 callback/Promise/Sync 形式，以便选择合适调用方式。 | [26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md) |
| US-086 | 作为应用作者，我希望 Stats/Dirent、编码、flag、mode 和目录选项可用，以便处理真实文件。 | [28](issues/28-directory-metadata-mutation.md) |
| US-087 | 作为宿主开发者，我希望异步 FS 不在 worker 执行 JS，以便保持 owner 边界。 | [27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md) |
| US-088 | 作为应用作者，我希望 Sync FS 明确阻塞 owner，以便判断活跃预算及响应性。 | [26](issues/26-logical-fd-sync-files.md)、[28](issues/28-directory-metadata-mutation.md) |
| US-089 | 作为应用作者，我希望 open/read/write/close 保留短读写及游标，以便正确处理部分完成。 | [26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[29](issues/29-file-stream-ownership.md) |
| US-090 | 作为应用作者，我希望 FileHandle 提供声明操作及在途关闭等待，以便不会提前释放文件资源。 | [27](issues/27-async-files-filehandle.md)、[29](issues/29-file-stream-ownership.md) |
| US-091 | 作为宿主开发者，我希望仅接受实例管理或明确映射的逻辑 fd，以便宿主 OS fd 不被误用。 | [26](issues/26-logical-fd-sync-files.md) |
| US-092 | 作为宿主开发者，我希望失效逻辑 fd 不命中新资源，以便关闭后复用没有别名风险。 | [26](issues/26-logical-fd-sync-files.md) |
| US-093 | 作为应用作者，我希望文件流与 autoClose/emitClose 责任清晰，以便选择由谁关闭文件。 | [29](issues/29-file-stream-ownership.md) |
| US-094 | 作为应用作者，我希望高层 API 不代关传入 fd，以便保留调用方所有权。 | [26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[29](issues/29-file-stream-ownership.md) |
| US-095 | 作为宿主开发者，我希望整文件、目录、递归和打开文件数都有限，以便资源消耗可控。 | [26](issues/26-logical-fd-sync-files.md)、[28](issues/28-directory-metadata-mutation.md) |
| US-096 | 作为应用作者，我希望中途失败或 Abort 不假装回滚文件副作用，以便正确安排补偿。 | [27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md) |
| US-097 | 作为应用作者，我希望严格 UTF-8 字符串与 file URL 路径正确处理，以便字符和 URL 边界可诊断。 | [08](issues/08-path-whatwg-url.md) |
| US-098 | 作为应用作者，我希望 path 两种平台风格及 WHATWG URL 辅助可用，以便进行可移植路径操作。 | [08](issues/08-path-whatwg-url.md) |
| US-099 | 作为应用作者，我希望 timers、句柄 ref/unref/refresh 与参数转换可用，以便控制存活和定时工作。 | [17](issues/17-node-timers-phases.md) |
| US-100 | 作为应用作者，我希望 Promise timers 与 AbortSignal 基础能力可用，以便组合超时和取消。 | [06](issues/06-event-target-abort.md)、[17](issues/17-node-timers-phases.md) |
| US-101 | 作为应用作者，我希望 performance.now 包含等待并明确实例起点，以便测量真实经过时间。 | [18](issues/18-active-budget-performance.md) |
| US-102 | 作为 SDK 使用者，我希望 ignore 标准流形成 EOF/丢弃端点，以便对象身份完整且无隐藏接管。 | [30](issues/30-stdio-redirection.md) |
| US-103 | 作为宿主开发者，我希望不安全或缺失的标准流映射在创建时拒绝，以便不会留下半接管状态。 | [30](issues/30-stdio-redirection.md) |
| US-104 | 作为宿主开发者，我希望借用流关闭后保留宿主句柄及原 flags，以便宿主继续使用资源。 | [30](issues/30-stdio-redirection.md)、[38](issues/38-mixed-termination-close.md) |
| US-105 | 作为 CLI 用户，我希望文件、管道和终端重定向都真实验证，以便输出行为可依赖。 | [30](issues/30-stdio-redirection.md) |
| US-106 | 作为 CLI 用户，我希望二进制 NUL、Unicode、短写和断管正确报告，以便内容与错误不丢失。 | [30](issues/30-stdio-redirection.md) |
| US-107 | 作为 CLI 用户，我希望慢消费者和大尾输出形成有限背压，以便不会无界缓冲。 | [30](issues/30-stdio-redirection.md) |
| US-108 | 作为应用作者，我希望统一异步 stdio 差异可查询，以便理解显式 exit 的输出限制。 | [30](issues/30-stdio-redirection.md) |
| US-109 | 作为宿主开发者，我希望自然排空与显式 exit/stop 取消分开，以便不会误报输出已发送。 | [30](issues/30-stdio-redirection.md)、[38](issues/38-mixed-termination-close.md) |
| US-110 | 作为终端用户，我希望正常、异常、stop、失败和 close 都恢复模式，以便退出后终端可用。 | [32](issues/32-tty-unicode-restoration.md)、[38](issues/38-mixed-termination-close.md) |
| US-111 | 作为终端用户，我希望 resize、分块 UTF-8 和 emoji 经过真实终端验证，以便交互不会损坏输入。 | [32](issues/32-tty-unicode-restoration.md)、[34](issues/34-readline-editing-keypress.md) |
| US-112 | 作为宿主开发者，我希望五秒原生清理未完成明确失败，以便不会用 unsafe destroy 掩盖后台占用。 | [38](issues/38-mixed-termination-close.md) |
| US-113 | 作为应用作者，我希望 spawn/execFile 使用当前实例 PATH/env/cwd，以便子进程与应用配置一致。 | [36](issues/36-spawn-managed-child.md) |
| US-114 | 作为应用作者，我希望 argv、Unicode、空格和 pipe/inherit/ignore 经真实验证，以便命令不被错误转义。 | [36](issues/36-spawn-managed-child.md) |
| US-115 | 作为宿主开发者，我希望只继承授权的实例标准流，以便内部句柄不会泄漏或延迟 EOF。 | [36](issues/36-spawn-managed-child.md) |
| US-116 | 作为应用作者，我希望区分进程退出、输出 EOF、owner 交接和最终 reap，以便读完输出并正确回收。 | [36](issues/36-spawn-managed-child.md) |
| US-117 | 作为宿主开发者，我希望 unref 子进程仍受 Runtime 托管，以便应用结束时不留下孤立责任。 | [36](issues/36-spawn-managed-child.md) |
| US-118 | 作为应用作者，我希望 kill 只提供真实验证的信号，以便不会把温和信号静默变成强制取消。 | [36](issues/36-spawn-managed-child.md) |
| US-119 | 作为应用作者，我希望 execFile 超时、Abort 和 maxBuffer 保留部分输出并只结算一次，以便竞争结果可靠。 | [37](issues/37-execfile-cancel-maxbuffer.md) |
| US-120 | 作为应用作者，我希望 readline 行拆分、尾行和 EOF 区分取消，以便非交互输入也可用。 | [33](issues/33-readline-nontty-question.md) |
| US-121 | 作为 Clack 用户，我希望 prompt、write、光标、keypress 和 Promise question 可用，以便完整运行基础向导。 | [33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md) |
| US-122 | 作为终端用户，我希望编辑、粘贴及 escape 超限不会静默截断，以便输入结果可信。 | [33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md) |
| US-123 | 作为应用作者，我希望 raw Ctrl+C 走输入路径，以便与 OS 信号处理明确区分。 | [34](issues/34-readline-editing-keypress.md)、[35](issues/35-signal-routing.md) |
| US-124 | 作为 CLI 用户，我希望 SIGINT/SIGTERM 经安全入口交给 owner，以便满业务队列时仍可处理控制请求。 | [35](issues/35-signal-routing.md) |
| US-125 | 作为宿主开发者，我希望 SDK 仅接收显式路由信号，以便不会安装影响进程的全局 handlers。 | [35](issues/35-signal-routing.md) |
| US-126 | 作为 Windows 用户，我希望 Console SIGINT 与宿主注入 SIGTERM 分开声明，以便不会收到虚假的平台承诺。 | [35](issues/35-signal-routing.md) |
| US-127 | 作为应用作者，我希望固定原版 Commander 完成参数与文件转换，以便证明真实 npm CLI 可用。 | [40](issues/40-commander-file-cli.md) |
| US-128 | 作为 Clack 用户，我希望 text/confirm/select、校验重试和 spinner 可用，以便完成交互配置。 | [41](issues/41-clack-config-wizard.md) |
| US-129 | 作为 Clack 用户，我希望取消、Ctrl+C 或 EOF 不写最终配置，以便失败不会留下伪成功结果。 | [41](issues/41-clack-config-wizard.md) |
| US-130 | 作为维护者，我希望锁定原发布包及完整传递依赖，以便离线复验无需安装脚本或上游改写。 | [02](issues/02-npm-offline-input-closure.md) |
| US-131 | 作为维护者，我希望 builtinModules/isBuiltin 表示实际注册身份，以便不把模块存在当成完整 API。 | [04](issues/04-builtin-capability-discovery.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| US-132 | 作为应用作者，我希望未实现的方法和导出保持缺失，以便自然能力探测及错误形状正确。 | [04](issues/04-builtin-capability-discovery.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| US-133 | 作为 SDK 使用者，我希望错误类型、字段、通道和原生错误域明确，以便诊断并采取正确恢复动作。 | [31](issues/31-util-console.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| US-134 | 作为维护者，我希望 CLI、SDK、类型和能力矩阵同源，以便支持声明不会漂移。 | [04](issues/04-builtin-capability-discovery.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| US-135 | 作为维护者，我希望同一 fixture 在固定 Node Oracle 与 Qaplet 实跑，以便兼容结论可复验。 | [01](issues/01-node-oracle-differential.md)、[47](issues/47-strict-evidence-reader.md) |
| US-136 | 作为维护者，我希望已知差异按 API/选项/平台/case 记录，以便不会整模块屏蔽回归。 | [01](issues/01-node-oracle-differential.md)、[47](issues/47-strict-evidence-reader.md) |
| US-137 | 作为消费者，我希望搬迁后的 CLI/SDK 在离线且无运行时 Node/npm 时可用，以便独立分发。 | [42](issues/42-relocatable-sdk-c-host.md) |
| US-138 | 作为维护者，我希望本地完成、正式完成和 release-ready 分开，以便不掩盖缺失平台或后续门禁。 | [42](issues/42-relocatable-sdk-c-host.md)、[43](issues/43-native-platform-matrix.md)、[47](issues/47-strict-evidence-reader.md)、[48](issues/48-final-independent-review.md) |
| US-139 | 作为维护者，我希望五原生及实际 64K 有循环与混合资源成绩，以便验证长期资源责任。 | [43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[46](issues/46-linux-windows-soak.md) |
| US-140 | 作为维护者，我希望原件、强退出探针、长测和两轴审查严格绑定输入，以便缺失或矛盾证据不能签发通过。 | [44](issues/44-new-input-regression-continuity.md)、[47](issues/47-strict-evidence-reader.md)、[48](issues/48-final-independent-review.md) |

## 接口与生命周期合同覆盖

B20错误、B21能力、B22预算也是所有适用功能票的共同要求；以下列主要交付/集成责任。T01–T07沿用父规格测试/证据合同，43–48逐项正式收口。

| 合同 | 主题 | 责任票 |
| --- | --- | --- |
| B01 | 显式模式与兼容基线 | [03](issues/03-node-mode-file-entry.md) |
| B02 | 公开 CLI 与 C SDK 接口合同 | [03](issues/03-node-mode-file-entry.md)、[04](issues/04-builtin-capability-discovery.md)、[07](issues/07-process-instance-view.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[42](issues/42-relocatable-sdk-c-host.md) |
| B03 | 状态轴与可接受操作 | [03](issues/03-node-mode-file-entry.md)、[19](issues/19-strong-process-exit.md)、[20](issues/20-natural-finish-app-result.md)、[38](issues/38-mixed-termination-close.md) |
| B04 | 队列、停止与两阶段关闭 | [03](issues/03-node-mode-file-entry.md)、[38](issues/38-mixed-termination-close.md) |
| B05 | 自然结束、beforeExit 与结果 | [20](issues/20-natural-finish-app-result.md)、[30](issues/30-stdio-redirection.md)、[38](issues/38-mixed-termination-close.md) |
| B06 | process.exit 强合同与异常策略 | [19](issues/19-strong-process-exit.md)、[20](issues/20-natural-finish-app-result.md)、[21](issues/21-exception-rejection-events.md)、[38](issues/38-mixed-termination-close.md) |
| B07 | 活跃执行账本与调度 | [16](issues/16-nexttick-checkpoints.md)、[17](issues/17-node-timers-phases.md)、[18](issues/18-active-budget-performance.md) |
| B08 | 文件格式、主模块与解析 profile | [11](issues/11-cjs-cache-cycles.md)、[12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[15](issues/15-json-module-cache.md) |
| B09 | 分格式缓存、互操作与 JSON | [11](issues/11-cjs-cache-cycles.md)、[12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[14](issues/14-esm-cjs-interop.md)、[15](issues/15-json-module-cache.md) |
| B10 | process、env/cwd 与启动身份 | [07](issues/07-process-instance-view.md)、[08](issues/08-path-whatwg-url.md)、[36](issues/36-spawn-managed-child.md) |
| B11 | Buffer 合同 | [09](issues/09-buffer-text-backing.md)、[10](issues/10-buffer-numeric.md) |
| B12 | EventEmitter 与 EventTarget | [05](issues/05-event-emitter.md)、[06](issues/06-event-target-abort.md) |
| B13 | Stream、背压与终结 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[25](issues/25-pipeline-finished.md)、[29](issues/29-file-stream-ownership.md) |
| B14 | FS、FileHandle 与逻辑 fd | [26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[29](issues/29-file-stream-ownership.md) |
| B15 | Timers、Abort 与经过时间 | [06](issues/06-event-target-abort.md)、[17](issues/17-node-timers-phases.md)、[18](issues/18-active-budget-performance.md)、[37](issues/37-execfile-cancel-maxbuffer.md) |
| B16 | child_process 与托管结束 | [36](issues/36-spawn-managed-child.md)、[37](issues/37-execfile-cancel-maxbuffer.md) |
| B17 | 标准流、借用与输出清理 | [03](issues/03-node-mode-file-entry.md)、[30](issues/30-stdio-redirection.md)、[32](issues/32-tty-unicode-restoration.md)、[38](issues/38-mixed-termination-close.md) |
| B18 | Readline、TTY 与信号 | [32](issues/32-tty-unicode-restoration.md)、[33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[35](issues/35-signal-routing.md)、[41](issues/41-clack-config-wizard.md) |
| B19 | 辅助 API 与内建闭包 | [06](issues/06-event-target-abort.md)、[07](issues/07-process-instance-view.md)、[08](issues/08-path-whatwg-url.md)、[09](issues/09-buffer-text-backing.md)、[28](issues/28-directory-metadata-mutation.md)、[31](issues/31-util-console.md) |
| B20 | 错误类型、通道与首因 | [04](issues/04-builtin-capability-discovery.md)、[05](issues/05-event-emitter.md)、[08](issues/08-path-whatwg-url.md)、[10](issues/10-buffer-numeric.md)、[13](issues/13-package-resolver-cache.md)、[16](issues/16-nexttick-checkpoints.md)、[19](issues/19-strong-process-exit.md)、[21](issues/21-exception-rejection-events.md)、[22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[25](issues/25-pipeline-finished.md)、[26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[30](issues/30-stdio-redirection.md)、[31](issues/31-util-console.md)、[35](issues/35-signal-routing.md)、[36](issues/36-spawn-managed-child.md)、[37](issues/37-execfile-cancel-maxbuffer.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| B21 | 能力发现与单一事实源 | [04](issues/04-builtin-capability-discovery.md)、[11](issues/11-cjs-cache-cycles.md)、[14](issues/14-esm-cjs-interop.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[47](issues/47-strict-evidence-reader.md) |
| B22 | 完整默认预算与归属 | [03](issues/03-node-mode-file-entry.md)、[05](issues/05-event-emitter.md)、[06](issues/06-event-target-abort.md)、[07](issues/07-process-instance-view.md)、[08](issues/08-path-whatwg-url.md)、[09](issues/09-buffer-text-backing.md)、[11](issues/11-cjs-cache-cycles.md)、[12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[15](issues/15-json-module-cache.md)、[16](issues/16-nexttick-checkpoints.md)、[17](issues/17-node-timers-phases.md)、[18](issues/18-active-budget-performance.md)、[22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[29](issues/29-file-stream-ownership.md)、[30](issues/30-stdio-redirection.md)、[31](issues/31-util-console.md)、[32](issues/32-tty-unicode-restoration.md)、[33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[36](issues/36-spawn-managed-child.md)、[37](issues/37-execfile-cancel-maxbuffer.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| B23 | 固定真实 npm 应用输入 | [02](issues/02-npm-offline-input-closure.md)、[40](issues/40-commander-file-cli.md)、[41](issues/41-clack-config-wizard.md) |
| B24 | 可搬迁供应与实施完成边界 | [42](issues/42-relocatable-sdk-c-host.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[47](issues/47-strict-evidence-reader.md)、[48](issues/48-final-independent-review.md) |

## 十二组功能验收覆盖

每组是多个API/选项/生命周期case，不能缩成12个示例。43/45负责适用平台整组覆盖，其余票实现/验证相应分支。

| 分组 | 范围 | 责任票 |
| --- | --- | --- |
| AC-M3-01 | 入口与格式 | [03](issues/03-node-mode-file-entry.md)、[11](issues/11-cjs-cache-cycles.md)、[12](issues/12-node-format-esm-identity.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[42](issues/42-relocatable-sdk-c-host.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md) |
| AC-M3-02 | 解析、缓存与互操作 | [04](issues/04-builtin-capability-discovery.md)、[11](issues/11-cjs-cache-cycles.md)、[12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[14](issues/14-esm-cjs-interop.md)、[15](issues/15-json-module-cache.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md) |
| AC-M3-03 | Buffer | [09](issues/09-buffer-text-backing.md)、[10](issues/10-buffer-numeric.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md) |
| AC-M3-04 | Events | [05](issues/05-event-emitter.md)、[06](issues/06-event-target-abort.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md) |
| AC-M3-05 | Stream | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[25](issues/25-pipeline-finished.md)、[29](issues/29-file-stream-ownership.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md) |
| AC-M3-06 | 文件与路径 | [08](issues/08-path-whatwg-url.md)、[26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[29](issues/29-file-stream-ownership.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md) |
| AC-M3-07 | process 与辅助 API | [04](issues/04-builtin-capability-discovery.md)、[06](issues/06-event-target-abort.md)、[07](issues/07-process-instance-view.md)、[08](issues/08-path-whatwg-url.md)、[09](issues/09-buffer-text-backing.md)、[18](issues/18-active-budget-performance.md)、[31](issues/31-util-console.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md) |
| AC-M3-08 | 调度与应用结束 | [06](issues/06-event-target-abort.md)、[16](issues/16-nexttick-checkpoints.md)、[17](issues/17-node-timers-phases.md)、[18](issues/18-active-budget-performance.md)、[19](issues/19-strong-process-exit.md)、[20](issues/20-natural-finish-app-result.md)、[21](issues/21-exception-rejection-events.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[46](issues/46-linux-windows-soak.md) |
| AC-M3-09 | 子进程 | [36](issues/36-spawn-managed-child.md)、[37](issues/37-execfile-cancel-maxbuffer.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[46](issues/46-linux-windows-soak.md) |
| AC-M3-10 | stdio | [30](issues/30-stdio-redirection.md)、[32](issues/32-tty-unicode-restoration.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[46](issues/46-linux-windows-soak.md) |
| AC-M3-11 | Readline 与 TTY | [32](issues/32-tty-unicode-restoration.md)、[33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[35](issues/35-signal-routing.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[46](issues/46-linux-windows-soak.md) |
| AC-M3-12 | 真实应用 | [02](issues/02-npm-offline-input-closure.md)、[40](issues/40-commander-file-cli.md)、[41](issues/41-clack-config-wizard.md)、[42](issues/42-relocatable-sdk-c-host.md)、[43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md) |

## 横切门槛覆盖

| 门槛 | 范围 | 责任票 |
| --- | --- | --- |
| GX-01 | SDK/ABI/所有权 | [03](issues/03-node-mode-file-entry.md)、[07](issues/07-process-instance-view.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[42](issues/42-relocatable-sdk-c-host.md) |
| GX-02 | 饱和与控制 | [35](issues/35-signal-routing.md)、[38](issues/38-mixed-termination-close.md) |
| GX-03 | 物理退休 | [20](issues/20-natural-finish-app-result.md)、[25](issues/25-pipeline-finished.md)、[26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[29](issues/29-file-stream-ownership.md)、[30](issues/30-stdio-redirection.md)、[32](issues/32-tty-unicode-restoration.md)、[36](issues/36-spawn-managed-child.md)、[37](issues/37-execfile-cancel-maxbuffer.md)、[38](issues/38-mixed-termination-close.md) |
| GX-04 | 错误与首因 | [08](issues/08-path-whatwg-url.md)、[10](issues/10-buffer-numeric.md)、[13](issues/13-package-resolver-cache.md)、[14](issues/14-esm-cjs-interop.md)、[21](issues/21-exception-rejection-events.md)、[25](issues/25-pipeline-finished.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[31](issues/31-util-console.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| GX-05 | 完整预算 | [05](issues/05-event-emitter.md)、[06](issues/06-event-target-abort.md)、[09](issues/09-buffer-text-backing.md)、[11](issues/11-cjs-cache-cycles.md)、[12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[15](issues/15-json-module-cache.md)、[17](issues/17-node-timers-phases.md)、[22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[26](issues/26-logical-fd-sync-files.md)、[28](issues/28-directory-metadata-mutation.md)、[31](issues/31-util-console.md)、[33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[37](issues/37-execfile-cancel-maxbuffer.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| GX-06 | 强退出 | [19](issues/19-strong-process-exit.md) |
| GX-07 | 活跃账本 | [16](issues/16-nexttick-checkpoints.md)、[18](issues/18-active-budget-performance.md) |
| GX-08 | 能力形状 | [04](issues/04-builtin-capability-discovery.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| GX-09 | 固定差分输入 | [01](issues/01-node-oracle-differential.md)、[02](issues/02-npm-offline-input-closure.md)、[40](issues/40-commander-file-cli.md)、[41](issues/41-clack-config-wizard.md)、[47](issues/47-strict-evidence-reader.md) |
| GX-10 | 平台与耐久 | [43](issues/43-native-platform-matrix.md)、[45](issues/45-arm64-64k-validation.md)、[46](issues/46-linux-windows-soak.md)、[47](issues/47-strict-evidence-reader.md) |
| GX-11 | 分发与证据 | [42](issues/42-relocatable-sdk-c-host.md)、[47](issues/47-strict-evidence-reader.md) |
| GX-12 | 新输入与审查 | [19](issues/19-strong-process-exit.md)、[44](issues/44-new-input-regression-continuity.md)、[47](issues/47-strict-evidence-reader.md)、[48](issues/48-final-independent-review.md) |

## 完整默认预算与责任

以下逐行沿用父规格B22的45行资源/行为默认值和计量边界，不新增限额。配置0取有限默认，创建后不扩容；Node方法自身合法0/Infinity不解除硬限。应用总deadline默认未设置是独立选项。计量按实际持有，JS与native子额不重复扩大总预算；操作预检与真实分配失败后果分开。

| 项目 | 默认值 | 父规格归属/边界 | 首次接入及核验责任 |
| --- | --- | --- | --- |
| 引擎堆 / 引擎栈 | 64 MiB / 1 MiB | 包含受管理 JS backing/队列；不等于 OS 线程栈或 RSS | [03](issues/03-node-mode-file-entry.md)、[09](issues/09-buffer-text-backing.md)、[18](issues/18-active-budget-performance.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| SDK 原生存储 | 16 MiB | 包含实例元数据、环境、注册、队列/任务记录及原生操作数据；源码缓存独立计量 | [03](issues/03-node-mode-file-entry.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 单源码 / 模块源码缓存 / 模块数 | 4 MiB / 32 MiB / 256 | 沿用声明内建/Host/失败身份计量；Node URL 新身份分别占额 | [11](issues/11-cjs-cache-cycles.md)、[12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[15](issues/15-json-module-cache.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 业务事件 / 单事件载荷 | 256 槽 / 1 KiB | 可靠原生完成与控制不竞争此空槽 | [03](issues/03-node-mode-file-entry.md)、[16](issues/16-nexttick-checkpoints.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 桥接单值 / 同步 Host 参数数 | 1 MiB / 32 | 输入复制及结果有界 | [03](issues/03-node-mode-file-entry.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Node 执行账本 | 活跃 30 秒 / nextTick+jobs+交付累计 100,000 | 根入口未结算共享，之后每回调及完整检查点；跨驱动不重置 | [16](issues/16-nexttick-checkpoints.md)、[18](issues/18-active-budget-performance.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 旧 M1/M2 执行账本 | 含等待绝对期限 30 秒 / jobs+交付累计 100,000 | 不被 Node 新模式覆盖，不是 Runtime 寿命 | [18](issues/18-active-budget-performance.md)、[44](issues/44-new-input-regression-continuity.md) |
| Node 应用总 deadline | 默认未设置；可显式配置有限值 | 独立于活跃账本，计应用经过时间 | [18](issues/18-active-budget-performance.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Worker / 平台辅助线程上限 | 2 / 4 | 每 Runtime；worker 按需启动 | [27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Worker / 辅助线程请求栈 | 各 1 MiB | OS 管理并单独报告，不藏入引擎栈/SDK 堆 | [03](issues/03-node-mode-file-entry.md)、[27](issues/27-async-files-filehandle.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| work 处理器 / 每处理器默认并发 | 64 / 1 | 显式并发不超过池容量 | [38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[44](issues/44-new-input-regression-continuity.md) |
| timer+immediate 合计 | 1,024 | 活跃或尚未安全回收记录都计入 | [06](issues/06-event-target-abort.md)、[17](issues/17-node-timers-phases.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Reactor 注册 / SDK 持有 native 句柄 | 各 256 | 注册和实际 fd/HANDLE 分别计，包含平台内部资源 | [03](issues/03-node-mode-file-entry.md)、[27](issues/27-async-files-filehandle.md)、[32](issues/32-tty-unicode-restoration.md)、[36](issues/36-spawn-managed-child.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 托管直接子进程 / 宿主保活令牌 | 32 / 64 | unref 不归还物理资源额度 | [20](issues/20-natural-finish-app-result.md)、[36](issues/36-spawn-managed-child.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| work/I/O 在途或保留结果 | 合计 128 | 含排队、运行、待交付、保留结果及物理未退役 | [27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[36](issues/36-spawn-managed-child.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 原生操作输入/输出/I/O 数据 | 合计 8 MiB | 16 MiB 原生总额的子额，不额外增加 8 MiB | [27](issues/27-async-files-filehandle.md)、[29](issues/29-file-stream-ownership.md)、[30](issues/30-stdio-redirection.md)、[36](issues/36-spawn-managed-child.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 单 work 输入 / 输出 | 各 1 MiB | 接受前复制/预留，仍受 8 MiB 子额及 16 MiB 总额 | [38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md)、[44](issues/44-new-input-regression-continuity.md) |
| 单 native I/O 块 | 64 KiB，且不大于桥接单值限制 | 不等于一次 Node JS 回调块或 Stream HWM | [16](issues/16-nexttick-checkpoints.md)、[22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[29](issues/29-file-stream-ownership.md)、[30](issues/30-stdio-redirection.md)、[36](issues/36-spawn-managed-child.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| child argv 项数 / argv+env+path 总字节 | 256 / 1 MiB | 编码后校验复制，环境快照同时计 native 存储 | [07](issues/07-process-instance-view.md)、[36](issues/36-spawn-managed-child.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 每次推进 nextTick+jobs / 交付 / I/O | 256 / 32 / 256 KiB | 续接同一检查点，不能借 quota 重置执行账本 | [16](issues/16-nexttick-checkpoints.md)、[17](issues/17-node-timers-phases.md)、[18](issues/18-active-budget-performance.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| CLI native 主动清理等待 | 累计 5 秒 | 不是硬抢占/析构时限；未完成必须保留并报告 | [30](issues/30-stdio-redirection.md)、[32](issues/32-tty-unicode-restoration.md)、[38](issues/38-mixed-termination-close.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 单 Buffer / 受管理 backing 合计 | 8 MiB / 16 MiB | 在引擎堆 64 MiB 内，共享实际 backing 一次计量，别名持有不提前免账 | [09](issues/09-buffer-text-backing.md)、[10](issues/10-buffer-numeric.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Stream 对象数 | 128 | 每实例 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Stream 每侧硬队列 | 字节模式 1 MiB / object 模式 256 项 | 独立于 HWM，双侧分别检查 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| Stream 实例队列合计 | 8 MiB / 4,096 项 | JS 堆内；与 backing 重叠不重复增加可用总额 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 管理文件 FD | 64 | 含高层临时打开，是 native 句柄 256 子限额，共享 work/I/O 128 | [26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[28](issues/28-directory-metadata-mutation.md)、[29](issues/29-file-stream-ownership.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 整文件 / 单 JSON | 8 MiB / 1 MiB | 各操作数据同时遵守堆/native 实际归属及总预算 | [15](issues/15-json-module-cache.md)、[26](issues/26-logical-fd-sync-files.md)、[27](issues/27-async-files-filehandle.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 目录列表 | 4,096 项且名称合计 1 MiB | 条目和编码后名称字节同时限制 | [28](issues/28-directory-metadata-mutation.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 递归 FS | 深度 64、每操作遍历 4,096 项 | 途中超限不保证回滚 | [28](issues/28-directory-metadata-mutation.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 单 package.json | 256 KiB | metadata 存储在 native 总额内 | [12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| package 元数据缓存 | 256 作用域 / 2 MiB | 与模块数 256 不混淆，固定语义不能因淘汰改变 | [12](issues/12-node-format-esm-identity.md)、[13](issues/13-package-resolver-cache.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| resolver 缓存 | 1,024 项 / 1 MiB | native 总额内，只淘汰可重算项 | [13](issues/13-package-resolver-cache.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 实例 env | 1,024 对 / 1 MiB | 编码后字节；child 合计 1 MiB 仍另行检查 | [07](issues/07-process-instance-view.md)、[36](issues/36-spawn-managed-child.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 单路径 | UTF-8 32 KiB | 真实 OS 更低限制仍可报错，不承诺 OS 一定接受 | [07](issues/07-process-instance-view.md)、[08](issues/08-path-whatwg-url.md)、[26](issues/26-logical-fd-sync-files.md)、[28](issues/28-directory-metadata-mutation.md)、[36](issues/36-spawn-managed-child.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 每 EventEmitter/EventTarget / 实例监听合计 | 256 / 4,096 项 | 与 Node warning/setMaxListeners 分开 | [05](issues/05-event-emitter.md)、[06](issues/06-event-target-abort.md)、[33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| readline 单行 / 单次粘贴 | UTF-8 64 KiB / 256 KiB | 引擎堆内，无静默截断 | [33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| readline history | 30 项 / UTF-8 256 KiB | 项数和实际保留字节同时限制 | [33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 未完成 escape 序列 | 4 KiB | 与超时、EOF、取消区分 | [33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 单次 format/inspect/console 文本 | UTF-8 1 MiB | 引擎堆内，console 另受 Stream 硬限 | [31](issues/31-util-console.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| execFile maxBuffer | stdout/stderr 各 1 MiB | 每路独立；保留部分输出仍计实际总预算 | [37](issues/37-execfile-cancel-maxbuffer.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 通用 byte HWM | Windows 16 KiB，其他 64 KiB | 背压阈值，不是硬队列上限 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[24](issues/24-duplex-transform-pipe.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| object HWM / fs.ReadStream HWM / tty.ReadStream HWM | 16 项 / 64 KiB / 0 | 类别覆盖，合法 0 不解除资源硬限 | [22](issues/22-writable-backpressure.md)、[23](issues/23-readable-decoding-iterator.md)、[29](issues/29-file-stream-ownership.md)、[32](issues/32-tty-unicode-restoration.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| 文件流 autoClose / emitClose | true / true | false 的所有权责任按 B14 | [29](issues/29-file-stream-ownership.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| finished cleanup | false | 与 pipeline Abort 销毁区别见 B13 | [25](issues/25-pipeline-finished.md)、[39](issues/39-budgets-errors-capability-consistency.md) |
| readline escapeCodeTimeout / tabSize / crlfDelay / history | 500 ms / 8 / 100 ms / 30 项 | 尊重已声明选项，Clack 50 ms/2 列单独验证 | [33](issues/33-readline-nontty-question.md)、[34](issues/34-readline-editing-keypress.md)、[39](issues/39-budgets-errors-capability-consistency.md) |

39核对全表与跨模块相互约束；38核对物理保留/混合终止；43–48取得当前输入的正式平台/耐久/回归/证据/审查，不把本表当成通过证明。旧M1/M2模式与正式欠项、后续网络/QJB/编译器/24h/长期镜像门禁保持原范围。

## 发布核验

发布时机械检查48张一票一文件、编号/标题/直接依赖与批准提案一致、无循环/冗余边、每票ready-for-agent/not_started、全部覆盖非空、本地链接有效，以及父规格/设计原字节未变。产品构建与平台测试不在本次发布执行。

## Comments

2026-11-08：随48张已确认票据完成发布覆盖表；后续实际case与原件须在实施/验收中取得，不能将本表覆盖行数当作测试通过数。
