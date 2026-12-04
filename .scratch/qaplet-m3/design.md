# 正式 M3 设计讨论

**讨论状态**：已完成；Q1–Q53 全部确认，设计决策 frontier 已空，整体共同理解已达成。
**日期**：2026-11-06–2026-11-07；Q29–Q53 于2026-11-07确认。
**设计产出**：设计问答、领域术语及必要 ADR。2026-11-07 用户随后调用 `/to-spec`，[正式规格](spec.md)已发布为 ready-for-agent、not_started；尚未发布实施任务或开始 M3 实现。

## 已确认决策

### Q1 · 细化正式 M3

用户回复“是”，确认本轮按路线顺序细化正式 M3：Node 核心 API、ESM/CJS 互操作、Package Resolver、readline/TTY。逐轮确定兼容子集、模块身份、调度与退出语义、资源预算和差分验收，随确认记录领域文档。

M2 尚未完成的跨平台验收及最终门禁继续按原合同推进；本次 M3 设计讨论不改变 M2 的正式完成状态。

### Q2 · 十二组最低完成行为与真实应用

用户回复“全是”，确认 M3 最低验收按十二组行为展开：ESM/CJS、包解析与缓存、Buffer 编码、Events、Stream 背压、FS/Path/URL、process/OS、调度与自然退出、直接子进程、重定向 stdio、readline/TTY，以及真实 npm 文件 CLI＋Clack。每组继续明确 API 子集和正负用例；pi-tui、Terminal-Kit 是后续兼容增量，不阻塞这条最低完成线。

### Q3 · 显式、固定的 Node 兼容模式

SDK 和 CLI 显式选择 Node 兼容模式，实例创建后固定；继续使用同一套通用 Runtime/Loop，旧入口保留现有文件 ESM 语义。Node 兼容模式统一承载 Node 全局对象、模块格式判定与包解析；Q43 已确定 CLI 文件入口与独立 SDK 创建/配置/快照，C 原型由后续规格实施落实。术语记入根 GLOSSARY，取舍见 [ADR 0008](../../docs/adr/0008-node-mode-and-host-process-boundary.md)。

### Q4 · process 的实例作用域

env/cwd 修改保存在实例内；process.exit 结束当前 JS 应用，由 CLI 外层转换为进程退出，不能直接终止嵌入宿主。pid/platform/arch 等仍反映真实系统事实；退出钩子、子进程继承及信号范围已由 Q17–Q19、Q27、Q37–Q42 收口。该实例视图不构成 OS 权限隔离或安全沙箱。

### Q5 · 公开验收接缝

沿用 CLI＋包外纯 C Host，并增加固定 Node Oracle 的同用例差分。JS 合同行为通过同一组 fixtures 在两端比较；包外 C Host 验证嵌入语义；真实 npm 包和完整固定依赖验证应用闭环。TTY、重定向、取消与恢复通过真实 OS 观察，受控故障夹具单独标识；断言公开结果、错误字段、事件顺序和资源回收。

## 继承的约束与现有事实

- [正式 M3](../../docs/plans/qaplet-v1-implementation-plan-v1.5.md#m3--node-核心-api--esm-cjs--package-resolver--tty)的最低验收描述是 8–12 个精选 CLI 核心行为，不是 8–12 个项目；Q2 已选定十二组，Q21–Q52 已收口 API 首线、资源默认值、正负场景及验收门槛，后续规格展开原型与用例责任。
- [执行优化路线](../../docs/plans/qaplet-v1.5-execution-optimization.md#交付里程碑与真实应用)和[npm 路线](../../docs/plans/qaplet-npm-compatibility-roadmap.md#可交付的纵向场景)已安排 Useful CLI/Clack 优先，随后推进 pi-tui 受限场景；候选包需求调查不等于通过。
- [ADR 0005](../../docs/adr/0005-m1-runtime-lifetime-boundary.md)约定单主 Context、固定 owner、不可撤销停止；[ADR 0006](../../docs/adr/0006-m1-frozen-module-identity.md)固定文件 ESM 身份和已确定身份的失败结果；[ADR 0007](../../docs/adr/0007-m1-cooperative-resource-failure.md)约定协作式执行期限与终止首因。新合同如需改变这些边界，须明确指出。
- [M2 规格](../qaplet-m2/spec.md#out-of-scope)将 nextTick、beforeExit/exit、完整 Node API、FS/Buffer/Stream/readline/keypress 留待 M3；TCP/DNS 产品 API 属于 M4，QJB/VFS 属于 M5。
- 当前文件加载统一按 ESM 编译；已提供 host: 与 qaplet:*，尚无 Node/CJS/package resolver 实现。M2 的通用 Loop/Work/Process/stdio/TTY 可复用，不等于 Node 对应对象与时序已兼容。
- [v1.5 的 Oracle 声明](../../docs/plans/qaplet-v1-implementation-plan-v1.5.md#81-能力声明模型)写有 Node v24.21.0；已只读核实其[官方发布页](https://nodejs.org/en/blog/release/v24.21.0)、[原包目录](https://nodejs.org/download/release/v24.21.0/)及[官方摘要](https://nodejs.org/download/release/v24.21.0/SHASUMS256.txt)可读。本仓库尚无实现的 Oracle 下载锁或差分 runner，本轮未下载原包、独立验签或运行 Oracle，不称原包已本地取得或锁定。

### 下一轮所依据的事实

- Node v24.21.0 的[格式判定](https://nodejs.org/download/release/v24.21.0/docs/api/packages.html#syntax-detection)包含无明确 type 的 .js 语法探测；[require](https://nodejs.org/download/release/v24.21.0/docs/api/modules.html#all-together)与相对 ESM 的搜索/补全合同不同。裸包 legacy main 的回退不能误写为相对 ESM 的目录补全。
- 普通 CJS 执行失败会移除当前 require.cache 条目，成功条目可显式删除后重载；已成功依赖和副作用不回滚，ESM 有独立缓存。见[固定源码](https://github.com/nodejs/node/blob/v24.21.0/lib/internal/modules/cjs/loader.js#L1327-L1363)及[官方缓存说明](https://nodejs.org/download/release/v24.21.0/docs/api/modules.html#requirecache)。Q9 已确认 Node 模式采用这一边界；取舍见 [ADR 0009](../../docs/adr/0009-node-module-cache-boundaries.md)。
- [require(ESM)](https://nodejs.org/download/release/v24.21.0/docs/api/modules.html#loading-ecmascript-modules-using-require)支持同步模块图；整图含 TLA 时拒绝。[CJS namespace](https://nodejs.org/download/release/v24.21.0/docs/api/esm.html#commonjs-namespaces)的静态 named exports 不是对执行后对象的完整枚举或 live bindings。
- [Node nextTick 文档](https://nodejs.org/download/release/v24.21.0/docs/api/process.html#when-to-use-queuemicrotask-vs-processnexttick)明确 CJS 与 ESM 顶层的可观察顺序不同；不能将 nextTick 简单插到所有 Promise jobs 前面。
- 本地固定 Clack prompts/core 原包已重核 SHA 与 npm 路线相符；首个向导虽不启用 path prompt，prompts 仍静态导入 fs.existsSync/lstatSync/readdirSync，core 使用 process 默认/命名导出、readline namespace/default 和 tty.ReadStream 身份。完整传递依赖及文件 CLI 参数包尚未锁定。
- Clack prompt 返回等待输入的 Promise；当前 M2 入口期限含 TLA/原生等待，默认 30 秒。Q16/Q20 已选定 Node 的30秒累计活跃期限，Q29/Q30确定Stream队列及相关子限额；这些是设计合同，不能把底层64KiB、每方向一个未完成操作的原语直接当成Node API，实际实现与验证仍须后续完成。

## 设计树与 frontier

独立根及下游产品决策 Q1–Q52 已全部确认，Q53已确认整体共同理解并结束本轮grilling。设计决策 frontier 为空；未执行的输入核验、工程探针、API/平台测试是实施责任，不是未回答的产品选择。

| 问题 | 决策 | 确认后展开的分支 |
| --- | --- | --- |
| Q2（已确认） | 十二组最低行为、文件 CLI＋Clack | Q21–Q41确定API/预算；Q48–Q52确定应用、平台和结案门槛；后续兼容增量不阻塞首线 |
| Q3（已确认） | 显式、固定的 Node 兼容模式 | Q6–Q11、Q33–Q35、Q43–Q47确定入口、身份/缓存、旧ABI和能力声明 |
| Q4（已确认） | process 的实例作用域 | Q13–Q20、Q26–Q27、Q37–Q42、Q44确定实例视图、退出/信号、资源归属和错误边界 |
| Q5（已确认） | CLI/包外 C/Oracle/真实 OS | Q44、Q47–Q52确定差分、真实终端、故障/引擎探针、回归与严格证据 |

各根决策确认后才展开依赖它的细节；全部分支收口并由用户确认共同理解后，再进入规格或实现阶段。

## 已确认 Q6–Q16

2026-11-06，用户回复“是”，接受本轮 Q6–Q16 全部推荐答案。应用模型及期限取舍见 [ADR 0010](../../docs/adr/0010-node-application-and-active-execution.md)，模块身份/缓存取舍见 [ADR 0009](../../docs/adr/0009-node-module-cache-boundaries.md)；表中“后续/待细化”保留提问当时的分支描述，现已由后续 Q17–Q52 收口，不代表仍有未决产品选择。

| 问题 | 已满足的前置 | 已确认合同与后续分支 |
| --- | --- | --- |
| Q6 · 应用完成边界 | Q3、Q4 | Node 模式一实例承载一次应用启动；暂时无就绪工作不等于应用完成，有限 run_once/pump 返回不自行触发应用 exit。自然完成或显式应用退出最终确认后不再接受新的顶层入口，重新启动创建新 Runtime；旧模式重复求值保持原合同。beforeExit/exit/状态映射待本项确认后细化。 |
| Q7 · 文件格式 | Q2、Q3及固定 Oracle 格式事实 | Node 模式遵循 .mjs/.cjs、最近 package type 及无标记 .js 的 Node 默认语法判定；运行时异常不触发另一格式重跑。旧模式显式文件 ESM 合同保持。 |
| Q8 · 包与文件解析 | Q2、Q3及固定 Oracle 搜索事实 | require 按 Node 的文件/扩展/目录搜索，ESM 相对/绝对文件请求按 exact 规则；支持 node_modules、exports/imports、main、自引用及 import/require/node/default 条件。裸包 legacy main 仍按其单独回退规则；不隐式联网、加载 .node 或提供自定义 loader hooks。 |
| Q9 · 缓存与普通失败 | Q3及固定 Oracle 缓存事实 | Node 模式 CJS 循环先缓存，普通失败移除当前项；显式删除成功 CJS 缓存允许重新读取/执行。ESM 记录独立，不承诺依赖图或副作用回滚。为 ADR 0006 新增 Node CJS 适用范围例外，旧入口冻结合同保持；缓存注入/替换及组合场景后续细化。 |
| Q10 · ESM URL 身份 | Q3及固定 Oracle URL 身份事实 | Node 模式支持 file URL 的 query/fragment 身份；规范化后不同完整 URL 为不同模块实例并分别占模块额度。旧模式 URL 限制保持；symlink 选项和跨格式缓存组合继续细化。 |
| Q11 · 双向互操作 | Q2、Q3及固定 Oracle 互操作事实 | 最低线包含同步图 require(ESM)、整图 TLA 的 ERR_REQUIRE_ASYNC_MODULE，以及 ESM 导入 CJS 的 default/静态 named 行为；namespace、循环及特殊导出模式按固定 Oracle 的明确支持清单验收，不以运行后枚举伪造 live named bindings。 |
| Q12 · nextTick 与微任务 | Q2、Q3及固定 Oracle 顺序事实 | Node 模式采用独立 nextTick 队列，按 Oracle 的 CJS/ESM 及回调上下文验证 nextTick/Promise/queueMicrotask 顺序；配额暂停不制造假检查点或插入 I/O，无限链计入有限累计调度预算。旧 M2 模式调度保持；完整 timer/I/O 阶段及错误事件后续细化。 |
| Q13 · 实例视图的一致性 | Q4及现有 M2 frozen env/cwd 事实 | Node FS 相对路径、path.resolve 缺省基准、Node child_process 的缺省 cwd/env 与 PATH 搜索统一读取当前实例视图；已接受操作保存提交时快照。模块相对导入仍相对调用模块；旧 qaplet:runtime/process 的只读初始快照/显式路径合同保持。 |
| Q14 · 启动身份 | Q4、Q5及固定 Oracle argv/execPath 事实 | CLI 的 argv[0] 指向真实 Qaplet 启动器，文件入口 argv[1] 是规范绝对路径；SDK 显式提供应用 argv，并区分真实宿主 executable 与可重新启动 JS 的 launcher。不能把任意嵌入宿主假定为 Node 启动器；fork/IPC 暂不支持，具体字段与自启动边界继续细化。 |
| Q15 · 内建与全局身份 | Q2、Q3及固定 Clack 导入事实 | 声明的 process、Buffer 等全局对象和对应内建导出共享同一实例状态，已接入 stdio 的对象/类关系满足声明的 Stream/TTY 合同；Node 默认/命名/namespace 导出按 Oracle 验证。Clack 静态导入的名称须真实提供，即便首场景不调用；精确 API、未接入流、cache 替换与其他全局对象继续细化。 |
| Q16 · 交互等待预算模型 | Q2、Q3及 Clack 顶层等待与 M2 绝对期限事实 | Node 模式独立定义累计活跃执行期限：纯原生等待及交还宿主的停留不消耗该期限，owner 上的 JS 与同步 native 调用计入，仍不承诺 native 硬抢占。保留有限执行与调度量预算，可另设应用总 deadline；具体默认值/配置/记账检查点后续决定。旧 M1/M2 模式继续使用含等待的绝对期限，须显式记录 ADR 0007 的新模式适用范围。 |

## 退出传播及真实包的补充事实

固定 QuickJS 的 JS_SetUncatchableException 能跳过当前同步 unwind 的 catch/finally，但 async resume 和 Promise 构造器可以将 JS_EXCEPTION 转为拒绝并正常返回 Promise；interrupt 又不是逐条 opcode 检查。因此当前 SDK stop 或单次设置 uncatchable 标记不足以证明 process.exit 后外层纯 JS 无续行；强应用退出需要专门传播机制和 async/Promise/嵌套场景探针。本次仅完成源码调查，未运行上述反例或实现修复；不把当前 Host mark 被拒绝的 stop 测试等同于所有后续 JS 语句均未执行。

Node 的[普通退出路径](https://github.com/nodejs/node/blob/v24.21.0/lib/internal/process/per_thread.js#L213-L233)同步发 exit、跳过 beforeExit，且不保证异步输出排空；[自然循环](https://github.com/nodejs/node/blob/v24.21.0/src/api/embed_helpers.cc#L37-L71)可以在 beforeExit 后复活。[拒绝事件源码](https://github.com/nodejs/node/blob/v24.21.0/lib/internal/process/promises.js#L311-L405)区分默认 throw 与 strict。Q17–Q19 已确认相应首线，旧 SDK stop/FAILED/close 仍受不运行后续用户清理 JS 的原则约束；精确状态映射及钩子嵌套继续细化。

截至 2026-11-06，已只读核实 [commander@15.0.0 metadata](https://registry.npmjs.org/commander/15.0.0)：MIT、Node >=22.12.0、无 runtime/optional/peer/bundled npm 依赖，type=module，exports 指向 index.js；require 用法因而依赖已选定的同步 require(ESM)。[固定源](https://github.com/tj/commander.js/blob/ba6d13ddb4243e5913367734f8c159089ffe7834/lib/command.js)仍静态导入 node:events/child_process/path/fs/process/util。未下载或校验 Commander tarball，也未运行包；metadata/源码调查不是兼容成绩。

已核实一组满足原发布范围的 Clack 六节点精确版本，并由 Q28 选定；这是范围内最低版本的明确选择，不是 npm 默认解析结果，尚未写成锁或校验全部原件：

| 候选原件 metadata | 运行依赖候选 |
| --- | --- |
| [@clack/prompts 1.8.1](https://registry.npmjs.org/@clack%2fprompts/1.8.1) | core 1.5.1、sisteransi 1.0.5、fast-wrap-ansi 0.2.0、fast-string-width 3.0.2 |
| [@clack/core 1.5.1](https://registry.npmjs.org/@clack%2fcore/1.5.1) | sisteransi 1.0.5、fast-wrap-ansi 0.2.0 |
| [sisteransi 1.0.5](https://registry.npmjs.org/sisteransi/1.0.5) | 无 |
| [fast-wrap-ansi 0.2.0](https://registry.npmjs.org/fast-wrap-ansi/0.2.0) | fast-string-width 3.0.2 |
| [fast-string-width 3.0.2](https://registry.npmjs.org/fast-string-width/3.0.2) | fast-string-truncated-width 3.0.2 |
| [fast-string-truncated-width 3.0.2](https://registry.npmjs.org/fast-string-truncated-width/3.0.2) | 无 |

## 已确认 Q17–Q28

2026-11-06，用户回复“是”，接受 Q17–Q28 全部推荐答案。该轮提出的资源子限额、选项、错误/顺序矩阵及平台分界已在 Q29–Q52 收口；未列入支持清单的面不由模块存在自动推导为支持。表中后续分支描述保留当时语境，退出与托管取舍见 [ADR 0011](../../docs/adr/0011-node-exit-and-managed-resources.md)。

| 问题 | 前置 | 已确认合同与后续分支 |
| --- | --- | --- |
| Q17 · 自然退出钩子 | Q6、Q12 | 应用驱动在真正无保活工作时发 beforeExit，可建立工作后复活、再次空闲再触发；有限 pump/run_once 的返回不自行发出。最终 exit 只发一次且只同步执行，不能重新保活；无法继续的入口/TLA 不伪装成功，具体退出码和状态下一轮映射。 |
| Q18 · 显式退出强合同 | Q4、Q6及终止传播源码事实 | 正常 process.exit 路径同步发一次 exit、跳过 beforeExit，随后不得被 catch/finally、async/Promise 包装吞掉并继续外层 JS。引擎传播机制与差分 probes 是实施前提，做不到即阻断该合同；不以现 SDK stop 代替。exit 钩子抛错/嵌套 exit 的精确顺序和码按 Oracle 单列；SDK stop/FAILED/close 不运行用户清理钩子。 |
| Q19 · 异常与拒绝 | Q6、Q12 | Node 模式采用默认 throw 拒绝策略，支持 uncaughtExceptionMonitor、uncaughtException、unhandledRejection、rejectionHandled；普通应用异常无人处理时应用失败，已声明监听器按 Oracle 改变普通异常默认行为。核心预算/OOM/控制失败不能通过这些监听器恢复；strict/warn 等其他模式、capture callback/domain 不自动纳入。 |
| Q20 · 活跃账本与基础默认值 | Q16 | 活跃期限默认30秒、累计nextTick/jobs/交付100000；入口未结算期间共享账本，入口完成后每回调及其完整检查点单独记账，跨驱动暂停不重置。纯等待不扣活跃时间，GC和同步native计入但无硬抢占；应用总deadline默认不设，可显式配置有限值。每次推进合计256个nextTick/jobs、32交付、256KiB I/O；引擎堆64MiB/栈1MiB、原生16MiB和现有源/模块/work/IO等有限总额保持，新增子限额后续确定。 |
| Q21 · Buffer 最低线 | Q2、Q15 | alloc/from/allocUnsafe/byteLength/isBuffer/isEncoding/concat；toString/write/fill/copy/equals/compare/subarray/slice；UTF-8/UTF-16LE(UCS-2)/ASCII/latin1(binary)/hex/base64/base64url及别名，合法/截断/非法输入按Oracle。包含Int/UInt8/16/32、1–6字节LE/BE、BigInt/BigUInt64和Float/Double LE/BE读写及边界。共享视图和复制严格区分，allocUnsafe也清零并声明安全选择；长度及backing计量子限额另定。 |
| Q22 · Events 最低线 | Q2、Q15 | EventEmitter及on/addListener/once/off/removeListener/removeAllListeners/emit、prependListener/prependOnceListener、listeners/rawListeners/listenerCount/eventNames、set/getMaxListeners。同步注册顺序、this、重复监听、派发中增删、once递归、newListener/removeListener及无人监听error同步抛错均按Oracle；captureRejections、EventEmitterAsyncResource、events.on异步迭代暂不支持。 |
| Q23 · Stream 最低线 | Q2、Q15 | Readable/Writable/Duplex/Transform/PassThrough，字节与object mode，自定义核心hooks；read/push/pause/resume/pipe/unpipe/setEncoding、write/end/destroy、async iterator、callback与Promise pipeline/finished。write(false)表示已接受并要求背压，HWM不是硬上限，另设有限队列总额；drain、半关闭、销毁/错误/回调顺序及pipeline取消需验收。精确选项和数值下轮收口。 |
| Q24 · FS 最低线 | Q2、Q13 | readFile/writeFile/appendFile/stat/lstat/readdir/mkdir/rename/unlink/rm/access/realpath的callback/Promise/Sync形式及existsSync；基本Stats/Dirent、encoding/flag/mode/recursive/force/withFileTypes选项。首线路径输入选严格UTF-8字符串与file URL；async用原生工作且不在worker运行JS，Sync明确阻塞owner。低层fd/FileHandle及文件Stream工厂继续分支，watch暂不支持；Abort不承诺回滚OS副作用。 |
| Q25 · Timers/Abort/性能时钟 | Q12、Q15、Q16 | 全局和node:timers的timeout/interval/immediate及clear，Node参数转换、handle ref/unref/hasRef/refresh；Promise首线setTimeout/setImmediate，暂不纳入Promise interval迭代。基础AbortController/Signal及timeout/any，EventTarget监听按其合同而非EventEmitter替代；全局performance.now持续计算等待，选择实例创建为起点并记录与Node进程起点的差异。 |
| Q26 · SDK标准流映射 | Q3、Q4、Q15 | SDK Node模式必须由宿主显式选择每条标准流接入或忽略；忽略是真正EOF输入/丢弃输出端点，未完成映射或不安全接入在创建时明确拒绝，不暗中接管共享流。CLI默认接入。形成有效Stream/TTY对象，close不关闭借用宿主句柄、不遗留共享flags或终端模式改变；不安全管道或Console能力需真实probe与明确限制。 |
| Q27 · 子进程首线及归属 | Q2、Q4、Q13 | spawn/execFile首先提供shell=false、直接子进程与三路pipe；所有创建的子进程保持Runtime托管，unref只改变保活，不转让所有权，应用终止时仍取消并回收。detached/fork/IPC/整树管理/shell=true暂不支持；Node kill(signal)必须证明真实支持，不静默映射成M2强制cancel。具体信号、Abort/timeout/maxBuffer与退出码下一轮明确。 |
| Q28 · 真实应用输入 | Q2、Q5、Q11及精确metadata调查 | 文件CLI选commander15.0.0；Clack采用上述六节点精确候选图。实施前核验全部原tarball SRI/独立SHA、许可证、manifest和静态/动态依赖，形成可离线固定输入；不运行安装脚本、不改写上游import或换假包，未取得的字节和未验证行为保持未完成。首场景包含Commander参数/文件CLI及Clack基础向导/写配置/spinner正负路径，不启用path prompt；完整矩阵后续列明。 |


## 已确认 Q29–Q43

2026-11-07，用户回复“是”，接受Q29–Q43全部推荐答案。下表预算是已选定的Qaplet工程默认值，Node事实与Qaplet差异分开表达；错误/能力声明与正式验收已由Q44–Q52收口，Q53已进一步确认整体共同理解。

本轮事实依据：[Node Stream平台默认](https://github.com/nodejs/node/blob/v24.21.0/lib/internal/streams/state.js)、[文件流覆盖默认](https://github.com/nodejs/node/blob/v24.21.0/lib/internal/fs/streams.js)、[Readline选项](https://nodejs.org/download/release/v24.21.0/docs/api/readline.html#readlinecreateinterfaceoptions)、[TTY raw模式](https://nodejs.org/download/release/v24.21.0/docs/api/tty.html#readstreamsetrawmodemode)、[可变CJS缓存](https://nodejs.org/download/release/v24.21.0/docs/api/modules.html#requirecache)、[package缓存分类](https://github.com/nodejs/node/blob/v24.21.0/src/node_modules.cc#L88-L156)、[JSON桥接](https://github.com/nodejs/node/blob/v24.21.0/lib/internal/modules/esm/translators.js#L448-L506)、[信号事件](https://nodejs.org/download/release/v24.21.0/docs/api/process.html#signal-events)、[Node输出同步性](https://nodejs.org/download/release/v24.21.0/docs/api/process.html#a-note-on-process-io)。身份与辅助API分别参见固定[process](https://nodejs.org/download/release/v24.21.0/docs/api/process.html#processversions)、[OS](https://nodejs.org/download/release/v24.21.0/docs/api/os.html#oshomedir)、[URL](https://nodejs.org/download/release/v24.21.0/docs/api/url.html#the-whatwg-url-api)、[util](https://nodejs.org/download/release/v24.21.0/docs/api/util.html#utilstyletextformat-text-options)。它们证明来源合同和可见源码，不替代Qaplet/Oracle实际运行或真实OSprobe。

### 已确认新增默认值（Q29）

| 类别 | 默认值 | 计量边界 |
| --- | --- | --- |
| Buffer | 单个 8 MiB；受管理 backing 合计 16 MiB | 包含在引擎堆64MiB；共享backing只计实际一次，仍存活别名不提前免账 |
| Stream | 128个；每侧硬队列1MiB或256项；实例队列8MiB/4096项 | 队列与backing重叠部分不重复增加总额度，object模式另计条目 |
| FS | 管理FD64；整文件8MiB；目录4096项且名称1MiB | FD含高层临时打开，属于native handles256；work/IO仍共用128与既有pool |
| 递归FS | 最大深度64；每次遍历最多4096项 | 预检/途中超限有稳定错误，不承诺回滚已发生文件操作 |
| Package metadata | 单package.json256KiB；缓存256作用域/2MiB | 属于native16MiB；不和module256混淆 |
| Resolver | 1024缓存条目/1MiB | 属于native16MiB；只淘汰允许重算的项，不能改变已选身份/固定元数据 |
| 实例env/path | env1024项/1MiB；单路径UTF8 32KiB | 同时受OS真实限制；child argv/env/path继续既有合计1MiB/argv256 |
| 监听 | 每EventEmitter/EventTarget256项；实例合计4096 | 硬限与Node警告阈值分开，setMaxListeners不解除硬限 |
| Readline | 单行64KiB UTF8；单次粘贴256KiB；history30项/256KiB；未完成escape4KiB | 属于引擎堆；无截断伪成功，超限与EOF/取消分开 |
| 辅助格式化 | 单次格式化/inspect/console文本1MiB UTF8 | 属于引擎堆；console仍受流硬限 |
| 已有原生总额 | 16MiB，操作数据子额8MiB；单native IO块64KiB | 沿用M2，总额不因Node队列或Buffer额外扩大 |

### 已确认合同

| 问题 | 已满足前置 | 已确认合同 |
| --- | --- | --- |
| Q29 · 新增预算默认值 | Q20–Q28 | 采用上述新增默认值；它们是Qaplet有限工程上限，不冒称Node硬上限。JS backing/队列包含在64MiB引擎堆内，原生数据/metadata包含在16MiB原生总额内，不能重复增加总预算；物理未退役、仍被引用的数据继续计费。配置0取默认，Node方法自身合法的0/Infinity参数不据此解除资源硬限。 |
| Q30 · Stream选项、背压与取消 | Q23、Q25 | 通用字节HWM按Oracle为Windows16KiB/其他64KiB，object16；fs.ReadStream64KiB、tty.ReadStream0分别覆盖。支持双侧objectMode/HWM、encoding/decodeStrings/defaultEncoding、autoDestroy/emitClose/signal、allowHalfOpen及已选核心hooks。新增硬限预检在不接收/不改队列前同步RangeError+ERR_QAPLET_LIMIT；正常write(false)仍是接受数据。destroy不等于end排空；pipeline Abort销毁链，finished Abort只取消等待；finished保留Oracle默认cleanup=false及显式清理。 |
| Q31 · FD、FileHandle及文件流 | Q23、Q24 | 首线增加open/read/write/close的callback/Sync、Promise open和FileHandle.fd/read/write/close/stat，以及路径/FileHandle文件流工厂；高层文件API支持已声明fd/handle重载，按Oracle保留cursor和实际短读/短写。只接受当前实例打开或明确映射的逻辑fd，关闭/失效fd不能别名到后来资源；不承诺它等于宿主OS fd。FileHandle.close等在途结束；流autoClose=true、emitClose=true，autoClose=false由调用方关闭；已有fd传入高层整文件API不被代关。readv/writev、sync/datasync、WebStream、自定义fs和windowsHandle暂不支持。 |
| Q32 · Readline与TTY最低完整行为 | Q23、Q25、Q26 | 提供Clack实际createInterface/prompt/write/line/cursor/terminal/close、keypress、emitKeypressEvents/moveCursor/clearLine及readline/promises.question基础；非TTY行拆分、CR/LF/CRLF、末尾残行和EOF不混同取消。默认escapeCodeTimeout500ms/tabSize8/crlfDelay100ms/history30，遵循Clack显式50ms/2列等配置；cursor按Node字符串索引而非承诺grapheme编辑。raw支持boolean/'raw'，首线排除'io'；中文/组合字符/emoji、分块UTF8/按键、粘贴、resize与真实完整恢复是新增LinuxPTY/WindowsConsole门槛，终端显示按固定profile验收，不外推任意字体。 |
| Q33 · 可变缓存与配置稳定性 | Q9–Q11 | 支持require.cache普通条目的读取/插入/替换/删除及Oracle的bare builtin可覆盖、node:绕过规则；全局/ESM不会因此一起替换。CJS执行缓存删除不清package元数据，首次成功/缺失package配置按Oracle固定；普通缺文件、无效配置、已建ESM job失败分别probe，不统一永久负缓存。显式CJS重载回收不再持有的缓存/source，逃逸JS对象和未退役原生记录按实际持有计费；不提供ESM卸载/热更新。 |
| Q34 · JSON与module补充接口 | Q8–Q11 | 支持CJS JSON和带with {type:'json'}的ESM JSON，只有default，单JSON1MiB；无query/hash的file URL按Oracle桥接CJS缓存，带后缀URL保持独立。提供node:module.createRequire/isBuiltin/builtinModules/syncBuiltinESMExports及require.resolve的声明核心选项；ESM特殊'module.exports'导出及静态CJS named/reexport识别按固定Oracle清单验收。Node文件源码/JSON解码行为单独按Oracle验证，旧M1源码入口保持；不提供loader hooks或ESM图重置。 |
| Q35 · 解析条件与符号链接profile | Q8、Q11 | 默认启用node、对应import/require及module-sync，default按包条件对象规则兜底；明确禁用node-addons，Oracle对应flags单独锁定并记录与默认Node差异。模块身份默认realpath，首线不提供preserve-symlinks/preserve-symlinks-main或自定义conditions；文件/URL/symlink失败与成功身份按实际OS证明。 |
| Q36 · Path、URL与辅助API闭包 | Q2、Q15、Q21–Q25、Q28 | path提供常用basename/dirname/extname/format/parse/isAbsolute/join/normalize/relative/resolve/toNamespacedPath及posix/win32、sep/delimiter；URL/URLSearchParams构造/访问器/标准查询迭代及fileURLToPath/pathToFileURL（含windows选择），拒绝Buffer原始字节路径，legacy URL/Blob URL暂不支持。util首线styleText/stripVTControlCharacters/format/inspect/inherits/promisify/callbackify；os首线platform/arch/type/release/endianness/EOL/homedir/tmpdir。全局增加声明的console五方法、queueMicrotask、Event/EventTarget、TextEncoder与UTF8/UTF16LE TextDecoder及已选Abort/timers/performance；node:perf_hooks.performance与全局同一对象，额外API按矩阵明确排除。 |
| Q37 · process身份、env与cwd | Q4、Q13、Q14、Q28 | process.version/release使用真实Qaplet身份，versions只提供真实Qaplet/QuickJS信息，不伪造Node/V8/原生addon ABI；Oracle兼容目标单独查询，真实包若因版本探测受阻保持blocked。env字符串化/delete及Windows大小写行为按Oracle，在实例内修改；homedir/tmpdir读取当前实例env覆盖并按OS回退。Windows维护实例每盘cwd视图，chdir不修改宿主，drive-relative/UNC/root-relative必须实际差分；argv/execPath沿用已选真实启动身份。 |
| Q38 · 可观察调度偏序 | Q12、Q25 | 承诺Oracle确定的偏序而非任意唯一trace：同批immediate FIFO、回调内新immediate下一轮、I/O回调内immediate先于同时建立的timeout等；顶层timeout/immediate及独立IO竞争比较允许结果集/因果约束。SDK配额暂停不创建新阶段或改写轮次；原生64KiB分块不能凭空增加JS回调次数或改变已声明的顺序。Node模式中的host:/qaplet:保留各自输入和资源接口，外部就绪回调进入声明的IO就绪类别并执行Node检查点，混用行为单独验证；旧模式调度保持。 |
| Q39 · 信号接收与raw输入 | Q17–Q19、Q26 | CLI经signal-safe入口保留信号身份，owner派发已声明SIGINT/SIGTERM；SDK仅由宿主显式路由，不自动安装全局handlers。对应listener不保活，安装后替换默认应用终止；没有listener按已验平台默认路径结束且不冒发exit/beforeExit，raw CtrlC走字节/keypress。Windows首线仅宣称实际可接收的Console SIGINT，SIGTERM订阅/宿主注入与真实OS投递分开；控制信号不依赖满业务队列，可按OS语义合并而不承诺逐次计数。 |
| Q40 · child_process信号、取消与缓冲 | Q13、Q25、Q27 | 首线ChildProcess.kill支持真实验证的SIGTERM/SIGKILL，其他信号明确unsupported；任意PID process.kill首线不支持。execFile默认stdout/stderr各1MiB maxBuffer，溢出/Abort/timeout保留部分输出、只结算一次并按Oracle回调/事件顺序；timeout不是硬抢占，物理未退出继续占容量。stdio inherit使用实例映射，不能继承的Host流明确拒绝；shell/detached/IPC范围不变，最终托管回收不冒称温和信号。 |
| Q41 · 输出排空与关闭 | Q17、Q18、Q23、Q26 | 自然完成等待已接受输出及其回调交接；显式exit发完同步exit钩子后封住JS，不保证排空，不把取消/回收记作drain。首线标准输出采用统一异步队列，明确记录与Node平台同步写矩阵的差异；测试慢读、断管、末尾大输出及exit钩子输出。TTY原生恢复在清理责任内，CLI沿用累计5秒原生清理等待，未完成报告失败而不unsafe destroy，应用码与清理错误分别保存。 |
| Q42 · 应用结果与Runtime状态 | Q6、Q17–Q20 | 应用状态/完成原因/有符号exitCode与SDK生命周期、核心首因、native清理分开；普通exit(7)是应用完成而非core FAILED，也不自动CLOSED。最终完成拒收新JS入口/业务投递，宿主仍显式close/quiesce/destroy；核心失败/宿主stop保留旧状态。exitCode转换、Int32读回、钩子修改及TLA13按固定Oracle/实际OS对照；TLA未结算原因即使最终码被改0也不记入口成功。 |
| Q43 · CLI与SDK启用接口 | Q3、Q6、Q26 | CLI首线 `qaplet run --compat=node <file> [-- args]`，旧run/eval默认保持；Node eval首线明确unsupported，CLI以模式/参数错误2拒绝，SDK不为Node模式提供eval（仍先执行既有生命周期/线程校验），不会在启动应用后开放，避免悄加未定义source上下文。SDK使用独立M3创建/配置/快照、复用公共驱动和文件入口，不扩展旧结构中段或改旧枚举值/保留位。显式stdio映射、可查询限制/兼容目标/应用结果，结构size/ABI校验及调用方所有权继续原合同；具体C原型由规格实施确定。 |


## 已确认 Q44–Q52

2026-11-07，用户回复“是”，接受Q44–Q52全部推荐答案。错误/能力语义和M3自身验收门槛已收口，单一事实源与内建身份边界见 [ADR 0012](../../docs/adr/0012-node-capability-source-and-api-shape.md)；Q53已确认整体共同理解，设计确认不表示已实施或验收。

依据：[Node内建ID集合](https://github.com/nodejs/node/blob/v24.21.0/lib/internal/bootstrap/realm.js#L195-L206)、[内建模块发现](https://nodejs.org/download/release/v24.21.0/docs/api/module.html#modulebuiltinmodules)、[Node错误字段](https://nodejs.org/download/release/v24.21.0/docs/api/errors.html#class-systemerror)、[阶段分层](../../docs/plans/qaplet-v1.5-execution-optimization.md#已落地的验证分层)、[证据合同](../../docs/development/evidence.md)、[审查材料约束](../../docs/agents/review.md)。Node身份集合不等于加载必成功或API全部可用；下方选择Qaplet自己的已注册集合及查询方式，不伪装Oracle原版完整名单。

| 问题 | 前置 | 已确认合同 |
| --- | --- | --- |
| Q44 · 错误字段、通道与安全诊断 | Q1–Q43及已核实来源 | Node支持行为的错误类型/code/errno/syscall/path/dest仅在相应来源实际存在时按同平台Oracle验证，不强迫普通JS错误拥有这些字段。新增定量资源预检使用RangeError+ERR_QAPLET_LIMIT；识别到的未支持模块/选项/模式使用ERR_QAPLET_UNSUPPORTED；各API保留同步throw/回调/Promise的已声明通道，不能把Promise API偷换成同步throw。容量拒绝不变成core FAILED，真实分配/核心故障沿用不可恢复首因；SDK保留原生域/原值并用有界安全复制，不能执行getter/Proxy/toString。 |
| Q45 · 内建发现与缺失API形状 | Q1–Q43及已核实来源 | module.builtinModules/isBuiltin反映Qaplet已注册提供的Node模块身份（含partial），沿用bare/node:别名与仅前缀名称规则，不保证模块初始化或所有API/选项可用。已知但未提供的Node模块由resolver明确拒绝，不借同名npm包悄悄替代；其余模块/实例/选项能力查矩阵。没有实现的导出/方法保持缺失，不增加占位函数或万能Proxy；缺导出SyntaxError、缺方法TypeError等自然JS形状保留，不能假定统一unsupported code。 |
| Q46 · 单一支持事实源 | Q1–Q43及已核实来源 | 以compat/matrix.json记录模块/导出/方法/选项/profile/platform的verified/partial/experimental/unsupported、Node目标/flags、来源测试、差异和证据。qaplet capabilities --json、SDK可查询信息和声明类型由同源生成或校验；CLI静态能力与SDK实例动态能力分开，未实现API不进入可调用类型定义，未验不标verified。资源限制、真实身份、逻辑fd、托管child、异步stdio和其他已确认差异均可查询且有对应case。 |
| Q47 · 差分与已知差异规则 | Q1–Q43及已核实来源 | 同一原始fixture在固定Node v24.21.0与Qaplet运行，Oracle原包/摘要/签名状态/OS/arch/pagesize/flags及产品输入分别锁定。优先同OS/arch，对计时/竞态比较范围、允许结果集和因果，不只比较stdout；路径根/PID/时钟等仅按明确字段规范化。已知差异按具体API/选项/profile/platform/case登记，不整模块屏蔽；Qaplet特有预算另测，unsupported负测通过不晋级支持。缺任一端实跑保留not_run，不能用文档/旧源报告冒充；64K产品覆盖与Oracle运行页信息独立记录。 |
| Q48 · 十二组必需验收与真实应用 | Q1–Q43及已核实来源 | 采用下方十二组必需验收；它们不是仅十二个测试，已声明方法/选项及生命周期正负边界都有实际case。Commander覆盖正确文件转换/参数、未知/缺参、help/version、权限/路径、stderr/退出与重定向；Clack覆盖text/confirm/select、校验/重试、写配置/spinner、取消符号/CtrlC/EOF、Unicode/resize及恢复，取消不写最终配置。原发布包/全依赖图不改写，bundle不能替代原生resolver验收，case适用矩阵明确排除已选Out of Scope。 |
| Q49 · 本地与正式平台门槛 | Q1–Q43及已核实来源 | Useful CLI可先在Linux/Windows同供应字节上独立local_complete，正式M3保留Linux x64/Windows x64/macOS x64/macOS ARM64/Linux ARM64五原生及实际ARM64 64K的适用合同；不因本地成功改写M2欠项。原生优先、固定完整系统QEMU补64K，qemu-user不算；TTY/信号/路径等按真实backend适用性验收，不把不支持项伪装成功。缺必需平台保持正式未完成，local/formal/release分开。 |
| Q50 · M3循环与长测数值 | Q1–Q43及已核实来源 | 五原生目标及实际64K分别至少1000次Node应用创建/关闭/销毁和100次混合资源场景；Linux/Windows Full各另做10000次Node混合生命周期及1小时持续OPEN单应用idle/load/cancel交替。小时场景使用合法保活并最终退出，不复用FINISHED应用；固定warmup基线，实际次数/时长/原件单列，资源无累积泄漏且原生清理完成。CPU/RSS/延迟为带来源测量，不造通用阈值；24h仍属M8。 |
| Q51 · 引擎敏感探针与回归 | Q1–Q43及已核实来源 | process.exit必须覆盖同步/嵌套/async/IIFE/Promise executor/then与catch/finally、钩子抛错和嵌套exit；观察纯JS续行，不能仅以Host mark被拒绝证明。活跃账本覆盖顶层等待超过30秒、宿主停留、跨驱动/检查点、同步native/GC、无限链及可选总deadline；同时测关闭后迟到完成/资源复用。独立引擎/故障probe与公开产品case各自绑定身份。必要引擎补丁显式版本化并更新输入/recipe，不能静默升级上游或删旧回归；新输入重新取得适用M0/M1/M2证据。 |
| Q52 · 可搬迁分发与结案证据 | Q1–Q43及已核实来源 | CLI/SDK供应包携带所需Node内建实现、声明/能力信息及包外纯C Node模式例子，在搬迁目录、无运行时Node/npm依赖与离线条件下消费；不靠系统Node执行应用。第三方应用源码/node_modules仍按M3文件输入交付，不提前要求QJB/应用APE。产品/消费者/Oracle/npm/SDK/APE/loader/provider ZIP/raw日志分别绑定，严格reader拒绝错源/坏摘要/缺日志/重复矛盾及必需skip/fail/not_run/timeout。正式结案前按仓库要求生成验证独立两轴packet后审查；网络/QJB/编译器/24h/长期镜像保持后续阶段和独立发布门禁，M3通过不自动release-ready。 |

### 已确认十二组最低验收明细（Q48）

| 分组 | 范围 | 必须观察的行为 |
| --- | --- | --- |
| AC-M3-01 | 入口与格式 | 文件ESM/CJS、type/语法判定、动态import/TLA、主模块元数据、旧入口隔离 |
| AC-M3-02 | 解析与缓存 | exports/imports/conditions、createRequire/resolve、JSON、循环/失败/重载、symlink/URL身份、cache覆盖 |
| AC-M3-03 | Buffer | 编码和非法/截断输入、数值边界、共享与复制、backing别名与资源拒绝 |
| AC-M3-04 | Events | 同步顺序、增删/once递归、error、warning与硬限、清理监听 |
| AC-M3-05 | Stream | 背压与跨块解码、两侧队列、pipeline/finished取消区别、半关闭/销毁/错误/回调与限额 |
| AC-M3-06 | 文件与路径 | 短读写/游标/FD ownership、文件流、递归/目录/权限/缺失、Path/URL/UNC/盘符与字符边界 |
| AC-M3-07 | process与辅助 | 双实例env/cwd隔离、argv/真实身份、os目录、util颜色/格式、EventTarget/编解码/performance |
| AC-M3-08 | 调度与应用结束 | nextTick/Promise/阶段偏序、beforeExit复活、exit/TLA/异常/拒绝、活跃/总deadline与检查点 |
| AC-M3-09 | 子进程 | 路径搜索/argv/env/cwd/继承、双输出与EOF/reap、信号/Abort/timeout/maxBuffer、托管结束 |
| AC-M3-10 | stdio | 文件/管道/忽略端点、二进制NUL与Unicode、慢读/断管/大尾输出、自然排空/显式退出、借用状态 |
| AC-M3-11 | Readline与TTY | 非TTY尾行/EOF、真实PTY/Console编辑和Unicode、CtrlC与信号、resize、异常/stop/失败/关闭恢复 |
| AC-M3-12 | 真实应用 | Commander参数/文件CLI及Clack向导/写配置/spinner的完整固定原包正负场景 |

## 已确认 Q53 · 整体共同理解与设计收口

2026-11-07，用户回复“是”，确认Q1–Q52完整表达共同理解并结束本轮grilling。以下为已确认完整边界的摘要，不新增功能、默认值或验收要求：

- 显式固定Node兼容模式，一Runtime运行一次应用；旧M1/M2入口、ABI及正式欠项保持原范围，Node process不结束嵌入宿主。
- 十二组已声明Node兼容子集、分格式模块身份/缓存、实例env/cwd、托管资源与强退出合同均已确定；CLI首线run --compat=node，Node eval暂不支持。
- 活跃期限默认30秒/100000累计调度量，纯等待不计入；有限内存/队列/FD/监听/缓存等完整默认值、错误通道及原生清理责任按已确认表执行，应用结果与核心状态分开。
- 固定Node v24.21.0 Oracle、Commander15.0.0及Clack六节点图；公开CLI/包外C、差分、真实终端和独立故障/引擎探针分别留证，能力/类型/查询同源且真实反映partial/unsupported。
- 正式门槛为五原生及实际ARM64 64K，各1000生命周期＋100混合；Linux/Windows Full各10000混合生命周期＋1小时单应用长测，独立审查与严格原件核验后才可宣告通过。

**Q53确认结果**：已达成整体共同理解，结束本轮grilling，以本文及GLOSSARY/ADR作为后续正式规格的设计输入。本轮设计确认不等于M3已经实现、输入已全部取得、平台已通过或授权立即开始实现；后续工作由新的规格/实施指令承接。

原包下载/签名与本地哈希、强退出传播机制、完整API差分、真实OS/Unicode/信号、循环和长测成绩均是后续必须实际完成的验证，不能用本设计或已有M0/M1/M2成绩代替。

## Comments

2026-11-06：用户调用 grill-with-docs 要求“下一项”，并明确确认 Q1 为正式 M3。

2026-11-06：用户回复“全是”，接受 Q2–Q5 推荐答案。已记录术语及 ADR 0008；未发布 M3 实施规格、领取任务或修改产品实现。

2026-11-06：只读核对固定 Node 官方版本文档/源及 Clack 发布原件，形成下一轮 Q6–Q16。新模式应用完成、CJS 缓存及时间预算均仍是待确认推荐，不得从事实调查推导为已接受合同。

2026-11-06：用户回复“是”，接受 Q6–Q16 全部推荐答案；已补充 ADR 0009/0010 以及旧 ADR 的适用范围说明。beforeExit/exit、异常、计时默认值、缓存组合与各 API 子集继续讨论，整体共同理解尚未确认。

2026-11-06：完成只读退出传播、API最低面及npm原始metadata调查；提出Q17–Q28，仍待用户回答。未修改引擎/SDK/CLI实现、构建锁或产品输入，也未运行产品测试。

2026-11-06：用户回复“是”，接受Q17–Q28全部推荐答案，包含强应用退出、异常政策、基础默认值、API首线、标准流显式映射、托管子进程及精确真实包输入。新增ADR0011，未将源码调查提升为实现或通过；资源子限额、完整API选项、readline/TTY、错误及验收矩阵仍待细化。

2026-11-06：完成固定Node缓存/路径、信号/顺序、Stream/TTY/FS及辅助身份只读核对；提出Q29–Q43。具体资源值为待确认工程默认，不冒称原生Node上限或已跑过的成绩。Qaplet身份、模块条件、逻辑FD与标准流同步性差异均须显式确认。

2026-11-07：用户回复“是”，接受Q29–Q43全部推荐答案。同步新增预算、逻辑fd/文件流、readline/TTY、缓存/JSON/条件、辅助API/真实身份、调度/信号/子进程、输出/状态和CLI/SDK启用合同；Node eval仅消除歧义，没有新增支持。设计仍未整体结案，未发布实施规格或开始实现。

2026-11-07：只读核对剩余合同、内建发现/错误字段及验收连续性，提出Q44–Q52和十二组具体验收明细；仍待用户确认。新循环/长测次数是M3提案，不从M2数字自动继承，也不冒称已执行。

2026-11-07：用户回复“是”，接受Q44–Q52全部推荐答案；已同步五原生/实际64K、M3循环长测、真实应用、错误/能力形状及可搬迁分发门槛。设计决策frontier已空，Q53整体确认待回答，未发布实施规格或开始实现。

2026-11-07：用户回复“是”，确认Q53整体共同理解。Q1–Q53全部确认，grill-with-docs已完成，设计、GLOSSARY、ADR及索引/计划同步；后续正式规格沿用Q5/Q47/Q53的公开验收接缝。尚未发布实施规格、创建实施票、修改产品代码或签发M3验收结论。

2026-11-07：用户随后调用 `/to-spec`，明确沿用 Q5／Q47／Q53。已将全部确认决策整理并发布[正式 M3 规格](spec.md)：接口合同、生命周期、完整预算、140 条用户故事、十二组验收及横切门槛。此为规格发布，未启动实现或宣告新增验收通过；以上各轮“尚未发布”保留当时历史。

