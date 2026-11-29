# M3 第 39 票预算、错误与能力核对

## B22 逐行登记

以下 45 行与[父规格](spec.md#b22--完整默认预算与归属)同序。默认报告采用公开 POD 的零配置复制，独立验证准入、当前与峰值及退役。表中较早票据指其原始验收范围。已使用的新原件和实际宿主见本页末节。

| # | 默认值 | 责任票 | 默认与边界的实际用例或验收记录 |
| --- | --- | --- | --- |
| 1 | 堆 64 MiB，栈 1 MiB | 03、09、18、38、39 | `grouped_defaults` 读取 base；`09-buffer-public-c` 的 `heap.mjs` 验证捕获后仍失败；`sdk_resources.c` 的 `refusals` 分开测 heap/stack。 |
| 2 | native 16 MiB | 03、38、39 | `grouped_defaults`；封存包外 `m2-aggregate-native` 同时持有操作数据与记录；`metadata-budget.mjs` 的 backing 记录预检拒绝后可复用。 |
| 3 | 单源码 4 MiB，源码缓存 32 MiB，模块数 256 | 11–13、15、39 | `grouped_defaults`；[12](validation-12-merge.md) 的 raw/BOM/cache 限额；[13](validation-13-merge.md) 的数量及 resolver 压力；`sdk_m3_capabilities.c::budgets` 的注册数减一、相等、加一。 |
| 4 | 业务 256 槽，单件 1 KiB | 03、16、38、39 | `grouped_defaults`；[38 saturation](validation-38-mixed-termination.md) 的第 257 槽、超大、FIFO 顺序、业务满时的控制与原生完成。 |
| 5 | 桥接 1 MiB，Host 参数 32 | 03、38、39 | `grouped_defaults`；`sdk_resources.c::bridge` 的单值输入／返回及过多参数；第 38 票的混合 Host 交付。 |
| 6 | Node 活跃 30 s，累计 100,000 | 16、18、39 | `grouped_defaults`；[18](validation-18-merge.md) 的 active、native wait、Host dwell、cumulative dispatch 和 checkpoint。 |
| 7 | 旧模式绝对 30 s，累计 100,000 | 18、44 | `sdk_budgets.c::defaults_and_reuse`、`host_wait`；[18](validation-18-merge.md) 保留 legacy deadline 对照。 |
| 8 | Node 总 deadline 未设置 | 18、39 | `grouped_defaults`；`sdk_node_execution_config.c` 验证显式 123ms、复制、UINT64_MAX；[18](validation-18-merge.md) 的实际 elapsed deadline。 |
| 9 | Worker 2，helper 4 | 27、28、38、39 | `grouped_defaults`；封存 `m2-aggregate-counts`、`m2-work-capacity`；[38](validation-38-mixed-termination.md) 的实际 worker join。 |
| 10 | 两种线程请求栈各 1 MiB | 03、27、38、39 | `grouped_defaults`；封存 `m2-aggregate-metrics` 检查峰值、结束回收和栈字段；[38](validation-38-mixed-termination.md) 的暂停 worker 跨 CLOSED。 |
| 11 | Work 处理器 64，默认并发 1 | 38、39、44 | `grouped_defaults`；封存 `m2-work-registration`、`m2-work-capacity`；`sdk_m2_runtime.c::configuration` 拒绝并发超池。 |
| 12 | timer + immediate 共 1,024 | 06、17、38、39 | `grouped_defaults`；封存 `m2-timers-shared-limits`；[17](validation-17.md) 的 Node JS Timer/Immediate 共享及 unref。 |
| 13 | Reactor 与实际 handle 各 256 | 03、27、32、36、38、39 | `grouped_defaults`；封存 `m2-aggregate-counts`；[26](validation-26-merge.md) 的真实 fd 到期、native handle、Windows 映射保留及独立受控失败。 |
| 14 | 子进程 32，保活 64 | 20、36、38、39 | `grouped_defaults`；封存 `m2-aggregate-counts`、`m2-process-liveness`；[36](validation-36-managed-child.md) 的共享 child 限额。 |
| 15 | Work/I/O 操作或结果 128 | 27、28、36、38、39 | `grouped_defaults`；封存 `m2-aggregate-counts`；[38 shared-operation-limit](validation-38-mixed-termination.md) 的接受、发布、结果保留、release、真实 stdout 恢复。 |
| 16 | 原生操作数据 8 MiB | 27、29、30、36、38、39 | `grouped_defaults`；封存 `m2-aggregate-native` 检查元数据压住总额；[38 shared-data-limit](validation-38-mixed-termination.md) 的 3 字节交叉及取消未物理退役。 |
| 17 | 单 Work 输入和输出各 1 MiB | 38、39、44 | `grouped_defaults`；封存 `m2-work-limits`、`m2-work-retention`，以及 `sdk_m2_runtime.c::configuration` 对单项、桥接和总额组合的拒绝。 |
| 18 | Native I/O 块 64 KiB，≤桥接 | 16、22、23、29、30、36、39 | `grouped_defaults`；封存 `m2-process-pipe-defaults` 与 `m2-process-pipe-shared-limits`；`sdk_m2_runtime.c::configuration` 的超桥接块。 |
| 19 | child argv 256，argv/env/path 共 1 MiB | 07、36、39 | `grouped_defaults`；封存 `m2-process-node-limits`、`m2-process-node-admission`；[36](validation-36-admission-repair.md) 的复制前联合预算。 |
| 20 | 单推进 256 jobs、32 交付、256 KiB I/O | 16–18、39 | `grouped_defaults`；`sdk_resources.c::slices`；[16](validation-16-merge.md) 的跨 pump 续接；封存 `m2-process-pipe-backpressure`。 |
| 21 | CLI 清理累计主动等待 5 s | 30、32、38、39 | [38](validation-38-mixed-termination.md) 双宿主实际主动等待 5,000 ms 的持有写操作对照及 Linux 两段累计等待；监督保留与应用码相互独立。 |
| 22 | 单 Buffer 8 MiB，backing 16 MiB | 09、10、39 | `defaults`；`09-buffer-public-c` 的 backing、元数据、真实内存拒绝及 stop；`39-buffer-stream-aliases` 的共享 alias 及完整账目。 |
| 23 | Stream 对象 128 | 22–24、39 | `defaults`；[23](validation-23-readable.md) 的 `default-limits.mjs` 第 129 对象拒绝与退役后恢复；`sdk_node_readable.c` 所有权。 |
| 24 | 每侧字节 1 MiB，对象 256 | 22–24、39 | `defaults`；`node-readable/default-limits.mjs` 的字节、解码和对象侧边界；[22](validation-22-merge.md) 的 Writable；`39-buffer-stream-aliases` 的有总额余量但单侧拒绝。 |
| 25 | 实例队列 8 MiB、4,096 项 | 22–24、39 | `defaults`；`default-limits.mjs` 与 `writable-default-hard-limits.mjs` 跨 Stream；`39-buffer-stream-aliases` 的 Readable/Writable 交叉拒绝与排空；`39-buffer-owning-heap` 的拥有堆上限。 |
| 26 | 托管 FD 64 | 26–29、39 | `defaults`；[26](validation-26-merge.md) 的 `host-limits.mjs`、`host-native-handles.mjs`；[27](validation-21-23-27-merge.md) 的 held read 及临时高层 fd。 |
| 27 | 整文件 8 MiB，JSON 1 MiB | 15、26、27、39 | `defaults`；`host-limits.mjs`、`host-async-limits.mjs`；[15](validation-15-merge.md) 的 ESM/CJS JSON 限额、缓存桥接与恢复。 |
| 28 | 目录 4,096 项及 1 MiB 名称 | 28、39 | `defaults`；`sdk_node_files.c::directory_limits` 与 `host-directory-limits.mjs`；[28–29](validation-25-29-merge.md) 的实际目录及 async。 |
| 29 | 递归深 64、遍历 4,096 项 | 28、39 | `defaults`；`sdk_node_files.c::traversal_limits` 与 `host-traversal-limits.mjs`。 |
| 30 | 单 package.json 256 KiB | 12、13、39 | `defaults`；[13](validation-13-merge.md) 的 `budget-driver.mjs` 元文件上限及 [12](validation-12-merge.md) 的临时 native 压力。 |
| 31 | Package 256 作用域、2 MiB | 12、13、39 | `defaults`；[13](validation-13-package-resolver.md) 的 `cached-miss-quota.mjs`、`esm-selection-pressure.mjs`，保留固定元数据缓存。 |
| 32 | Resolver 1,024 项、1 MiB | 13、39 | `defaults`；[13](validation-13-review-fix.md) 的 `lookup-paths-quota.mjs`、命中／可重算淘汰和实际 POD 峰值。 |
| 33 | Env 1,024 对、1 MiB | 07、36、39 | `grouped_defaults`；[07](validation-07-merge.md) 的 `node-process-default-budgets.mjs`、`node-process-env-limits.mjs`；封存 child 另走合计。 |
| 34 | 路径 UTF-8 32 KiB | 07、08、26、28、36、39 | `grouped_defaults`；[08](validation-08-merge.md) 的 `path-budgets.mjs`／`host-limits.mjs`；`sdk_m3_runtime.c::path_budget`；本票低 backing Unicode/空格真实模块。 |
| 35 | 单对象监听 256，实例 4,096 | 05、06、33、34、39 | `defaults`；[05](validation-05-resources.md) 的 `node-events-default-limits.mjs` 与 [06](validation-06-review-fix.md) 的 `default-zero-infinity.mjs`、`mixed-listener-budget.mjs`。 |
| 36 | Readline 行 64 KiB，粘贴 256 KiB | 33、34、39 | `defaults`；[34](validation-34-readline.md) 的 `sdk-limits.mjs`、`sdk-terminal-limits.mjs`。 |
| 37 | 历史 30 项，256 KiB | 33、34、39 | `defaults`；[33](validation-33-merge.md) 的 `limits.mjs`、[34](validation-34-readline.md) 的 `sdk-terminal-limits.mjs`；history 0 与正数分别观察。 |
| 38 | 未完成 escape 4 KiB | 33、34、39 | `defaults`；[34](validation-34-readline.md) 的分块键、超时、超限与中止。 |
| 39 | Format/inspect/console 文本 1 MiB | 31、39 | `defaults`；[31](validation-31.md) 的 `defaults.mjs`／`budget.mjs`，并观察 console 的独立队列。 |
| 40 | ExecFile stdout/stderr 各 1 MiB | 37、39 | `defaults`；封存 `m3-execfile-limits`、`m3-execfile-held`、`m3-execfile-retirement`；[37](validation-37-merge.md) 区分实际 Linux 保留和两宿主受控 helper。 |
| 41 | 通用 byte HWM Windows 16 KiB，其它 64 KiB | 22–24、39 | [22](validation-22-merge.md) 的 `writable.cjs`，以及 [23](validation-23-readable.md) 的默认 HWM 及合法 0 的硬限实测。 |
| 42 | object HWM 16，fs read HWM 64 KiB，TTY read HWM 0 | 22、23、29、32、39 | [22](validation-22-merge.md) 的 `writable.cjs`；[29](validation-29-file-streams.md) 的 `fs-stream-read.mjs`；[32](validation-32-node-tty.md) 的 `tty-sdk.mjs`。 |
| 43 | 文件流 autoClose／emitClose 默认 true | 29、39 | [29](validation-29-file-streams.md) 的 fs read/write 默认覆盖和 false 的 fd 所有权。 |
| 44 | Finished cleanup 默认 false | 25、39 | [25](validation-25-29-merge.md) 的 `25-stream-composition-success`，另有 `25-stream-composition-cancellation`。 |
| 45 | Readline 500 ms、8、100 ms、30 | 33、34、39 | [34](validation-34-readline.md) 的 `terminal.mjs`、`options.mjs` 的默认、显式 50ms/2 和 Infinity，以及 [41](validation-41-merge.md) 的原始 Clack 输入。 |

封存第 37–40 票包外 Linux 报告中的 `m2-*` 和 `m3-execfile-*` 用例属于产物 `23fe288`，见[第 37 票](validation-37-merge.md)。它们提供 Work、I/O 和 child 的原有观察。第 38 票同一供应用两个低限额证明 Work 结果在发布和 C 保留阶段持续占有操作数与字节，原生调用保持到实际退出和 join，释放后可从同一标准输出入口恢复。请求栈由独立公开 POD 观察，内核缓冲、宿主存储和 RSS 没有拿来推导 runtime 限额。

## B20 通道及首因

| 公开结果与字段 | 可追溯的运行用例 |
| --- | --- |
| 同步 Buffer、Stream、Path/URL 及模块预检拒绝 | `09-buffer-public-c`、`39-buffer-stream-aliases`、`node-readable/default-limits.mjs`、[08 path](validation-08-merge.md)、[13 resolver](validation-13-merge.md)。可恢复 `RangeError/ERR_QAPLET_LIMIT`，C 采样仍 OPEN；真实分配失败走下一行。 |
| 真实引擎／SDK 分配失败，捕获后仍永久 FAILED | `09-buffer-public-c` 的 `heap.mjs`，以及 [18](validation-18-merge.md) 的 allocation、stop、clock 的两种先后记录。真实拒绝和受控触发的来源分别保存。 |
| Stream 回调、Promise、同步校验及自然失败 | [25](validation-25-29-merge.md) 的 `25-stream-composition-failures`、`25-stream-composition-cancellation` 和包外 `stream-composition-budget.mjs`。检查回调发生次序、Promise 拒绝、`code`／`cause`，并验证普通 write 的同步硬限。 |
| FS throw、回调、Promise 的 `class/code/errno/syscall/path/dest` | [26](validation-26-merge.md)、[27](validation-21-23-27-merge.md) 和 [28–29](validation-25-29-merge.md) 的实际文件、失败路径和权限；其中 rename/copy 为双路径形状。`host-cross.mjs` 对照实际 POSIX errno／Win32 open 原值和自然逻辑 FD 拒绝。 [40](validation-40-merge.md) 列出 Linux 五项相等与 Windows 实际 `path`、`ENOTDIR/-4052` 对 `ENOENT/-4058` 差异。 |
| 模块缺导出、缺方法和明确拒绝 | [04](validation-04.md) 与 `sdk_m3_capabilities.c` 的已知未提供拒绝和原生自然缺项类型。 [12](validation-12-merge.md) 的固定 Oracle 与受控 Win32 ACL/open 对照保留 JS 字段、SDK shim errno 和不同来源。 |
| Child、readline、事件和诊断 | [37](validation-37-merge.md) 的 maxBuffer、timeout、Abort、应用错误和事件顺序；[34](validation-34-readline.md) 的超限和 question；[06](validation-06-review-fix.md) 的 listener 预检；[19](validation-19-merge.md) 的安全有界诊断、getter/Proxy、独立 status。 |
| Stop、控制、清理与 CLOSED | [18](validation-18-merge.md) 的 `allocation_order_case`、`stop_before_clock`、`finish_ordering`；[38](validation-38-mixed-termination.md) 的普通两序、CLOSED 后第一原因、实际保留与独立受控 wake/late cleanup。 |

SDK 实例结果保留既有 `synchronous_files.last_native_error` 的 shim errno，同时返回 `last_raw_native_error` 的实际 Win32 值、有符号 NTSTATUS 或调用可观察的 errno。逻辑拒绝保持原有 OS 历史。来自 NT API 的错误保留调用返回的 NTSTATUS，Node 错误仍按 Win32 转换结果归一。

## B21 单一来源及适用范围

`compat/matrix.json` 按 module/export/method/option/profile/platform 枚举声明，并在 `cases` 引用具体夹具。 `scripts/capabilities.py --check` 核验生成的 SDK 静态 JSON 与封存声明，`tests/contracts/test_capabilities.py` 验证 unsupported 或受控结果无法晋级 ordinary verified。 [04](validation-04.md) 和 [40](validation-40-merge.md) 的 CLI／SDK 静态与 Node/legacy 动态实例查询按相同矩阵摘要交接。实例 stdio、fd、resolver、package、执行与错误信息来自实际 SDK 实例；注册列表包含 partial。本文沿用矩阵中的 partial、experimental 和 unsupported 声明，既有平台未跑项继续原范围。

Buffer 消费夹具 `tests/fixtures/node-buffer/types.ts` 严格检查数字、别名、`Uint8Array` 赋值、Writable 参数和 ambient interface 扩展。方法先于数组交叉，使 `slice`、`subarray` 返回类型保留 Buffer 方法。封存旧供应上 TypeScript 6.0.3 在两种库检查模式均有 TS2322，完整模式另有 TS2430。

## 本票首次执行与产物

早次红例与开发对照位于 `out/qaplet-m3/39-budget-consistency/`。真实 Linux x86_64 旧封存 SDK 的原 Buffer 测试和无 Stream 启动控制在低 backing 下均失败。仅改 backing 额度的 C 控制记录长路径在 8–512 字节内未执行首个 Host 回调，峰值逐次刚好达到额度，1,024 字节时通过且峰值 712。原生短路径通过时峰值为 184。模块 URL 只使用封闭的 engine scratch 之后，同一封存库的局部对象替换运行通过原 Buffer 用例和八个混合屏障。当前／峰值原始数字以及完整 build log 在 `engine-scratch-overlay/`。局部替换保留为诊断，不作为最终供应。

- `candidate-overlay-v4/{posix,nt}-reports.json` 保存 Linux 八项和 Windows 十一项通过结果。使用 10 MiB 堆的测试中，两宿主都在 2 MiB backing 已存在、队列仍空时观察到 9,909,259 字节堆，余量为 576,501 字节。两个重叠的 1 MiB 视图进入不同方向的队列后，逻辑合计 2 MiB、backing 仍为 2 MiB，堆为 9,913,363 字节。此后按排空、存活 alias、退役和再次准入分别取九点样本。引擎消耗只比较公开上界与相变化。
- `ntstatus-red/windows.json` 在早次候选上拒绝 `NtReadVirtualMemory` 原始状态缺失。相同受控夹具在 `ntstatus-green/windows.json` 保留 `ntstatus/-1073741819`，另两项保持独立的 section `win32/8` 与 flush `win32/5`。普通 Windows 缺失文件在固定 CRT 的实际调用显示 `win32/2`，仍以 JS `ENOENT` 和独立 shim errno 表示。该值由 `file-diagnostic/windows.json` 的首次探针读出。Linux 普通用例读取实际 errno。受控 ESM source open 的 `win32/5/32/8` 有各自通过原件。
- 第一份封存候选 `381526587cfae18af15750cc0bcf4e2c0bb788e4` 的包内 File C 夹具成功退役，但诊断在预期 stop 路径写入 stderr。该原样运行留在 `first-frozen-files/{stdout,stderr}.log`，按正式 `26-public-c` 的空 stderr 条件判为失败。后续夹具在预期 stop 时保持空 stderr。
