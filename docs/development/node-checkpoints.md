# Node tick/job 检查点

Node 模式提供 `process.nextTick(callback, ...args)`（包含 `node:process` 的同一函数导出）与全局 `queueMicrotask(callback)`。两者回调校验采用 TypeError / ERR_INVALID_ARG_TYPE；不伪造 OS 字段。CJS 根与普通外部回调先清空 nextTick FIFO，再清空全部引擎 jobs；ESM 根由实际文件判型接缝指定先清 jobs。jobs 内加入的 ticks 等全部 jobs 清空后再执行，随后继续两个队列直到检查点完成。同步 Host 返回和手动 AbortController.abort() 不制造外部交付。

私有 `node_checkpoints` 模块持有队列根、TICKS/JOBS/REPORT 续接与 immediate cutoff 接缝。每个推进片段共用 `base.limits.pump_jobs` 的剩余额度，Node 最大 256；交付最多 32、I/O 最多 256 KiB，均可配置更小。续接先于下一次事件、原生完成、timer 或 immediate；旧 M1/M2 的轮转与计时合同保持。真实 Node timer/immediate 阶段由17继续实现，精确活跃计时由18、异常/拒绝事件由21组合，当前有限累计 dispatch 与首因立即生效。

根 Promise/TLA 未结算时，同一个累计 dispatch 账本跨公开驱动、多个外部交付保留；根结算后每个回调及其完整检查点拥有独立账本。检查点完成、根仍 pending、账本保留与已完成 handoff 可退役是独立事实。quota 暂停仍保留受影响 handoff；完整检查点允许已完成 work/I/O 的容量复用，不要求整个 TLA 先结束。物理 worker/helper 退出、join 与 native quiescence 仍由原责任路径分别证明。

nextTick 的 callback/argument 根按实际保留期持有，每个 FIFO 记录与参数槽计入原生总额；可预检的总额不足只同步拒绝本次操作为 RangeError / ERR_QAPLET_LIMIT。queueMicrotask 使用引擎 job trampoline，与 Promise 共用一条队列，根及引擎存储仍计入引擎堆总额。实际 calloc/malloc 或引擎分配拒绝、累计调度耗尽保留永久核心首因。stop/FAILED 不领取后续用户工作；终止与 close 在 Context 存活时丢弃 FIFO 根，物理在用的数据继续保留并可使 destroy 返回 BUSY。

公开断言文件见 `tests/fixtures/node-checkpoints/`，固定 Node 同字节差分入口为 `scripts/node_checkpoints_acceptance.py`，三个 flags 与四个环境变量（包括哨兵剔除）均显式记录。包外纯 C 入口为 `scripts/sdk.py node-checkpoints-consume`，仅交付 header/archive 编译；覆盖一单位 quota、FIFO/饱和、累计/精确上限、同步 Host 返回、根 pending 的 handoff 复用、17 字节原生推进对应单次逻辑 I/O 交付，以及真实受控 worker 未退出的负向屏障。命名 allocator-family 故障探针独立标记，不推断普通 OS 或未实跑平台通过。

默认未捕获 nextTick/queueMicrotask 回调异常立即结束当前 Node 应用，后续 ticks、jobs 与 ready 交付均不执行；普通异常不写核心 FAILED 首因，其他 Runtime 保持可用。Promise reaction 抛错形成 rejection，仍等完整检查点允许同检查点补加处理。异常结束不会将仍 pending 的根 TLA 标成 settled，也不会免除尚在真实执行的 worker 数据；未捕获异常的监听/恢复框架继续由21实现。受控 allocator-family 用例显式观测实际 NULL 布尔事实后，才断言永久 Memory 首因；不依赖分配序号。

定向回归的旧 Abort OOM fixture 原先使用4MiB、在实际 JS 前就创建失败。相同公开 factory 参数对 accepted12 与d329fe0候选 sealed archives 的实际 A/B 均返回 MEMORY_LIMIT；8/12/16MiB 实测可创建、峰值约7.3MiB（仅当前Linux观察，并非通用最低值）。该 probe 改用有限12MiB完成创建，再由原无限保留数组 fixture 确认真正 engine refusal 与首因；产品默认/队列预算不变。逻辑 I/O 的纯C消费者在 native close 后先由原Host fstat确认实际64KiB文件与句柄，再显式fseek到结尾写自己的状态，避免Windows原生写与CRT各自cursor view让Host状态覆盖先前字节。两平台仍逐字比较完整payload及状态，没有改写输出。

根入口归属沿用实际文件判型：私有 origin 保留 CJS_ROOT/ESM_ROOT，不从扩展名或导出值猜测。CJS 的任意 Promise exports（即使永不结算）不是根 TLA，不能保持根账本或被报告为未结算入口；真实 ESM evaluation Promise 才承担该责任。相同 CJS fixture 的固定 Node CLI 与公开C root_settled/IDLE负例覆盖这一点。
CJS Promise exports 的 rejection 仍进入通常的候选/REPORT政策：无人处理会失败，同一检查点的 nextTick 中补加 catch 可正常完成；这些与任意 pending exports 不成为根等待分别验收。

原生 CI 使用锁定的 Oracle、供应 SDK 与独立回读运行七项公开检查点。CJS/ESM 根和同步 Abort 夹具须交付末尾回调后才返回成功。错误退出、环境哨兵及包外 C 检查点仍各有独立入口。
