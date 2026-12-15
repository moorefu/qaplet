# QuickJS 1cbb32a0 同步调查与补丁核对

2026-12-14，U05 静态调查。当时 U06–U08 等待 B 正式验收。[B 已于次日通过](qaplet-m31-full-validation.md)，文末另记 C1 实测。A/B 仍使用 `2833510432045f72915919cef680ba59e5153b16`，Tree `b2763aa1a9395672adc131322f17d7fad7383053`。本次查询 [Bellard master](https://github.com/bellard/quickjs/commit/1cbb32a0b5d235b04cfffb55889958b4ea147fed) 指向指定的 2026-12-12 开发提交 `1cbb32a0b5d235b04cfffb55889958b4ea147fed`，Tree `d08f3db052d423cc263fb5509a2c78b7fe03920f`。两端 VERSION 同为 `2026-06-04`。后续只用完整提交，禁用跨源码、补丁、编译选项及表示的对象和字节码复用。

## 上游变化及适用性

在隔离 Git 库 `.cache/quickjs/m32-audit.git` 核对 [完整差异](https://github.com/bellard/quickjs/compare/2833510432045f72915919cef680ba59e5153b16...1cbb32a0b5d235b04cfffb55889958b4ea147fed)，共 76 个提交、30 个文件、增加 2,260 行、删除 1,499 行。可用 `git log --reverse --oneline 28335104..1cbb32a0` 和 `git show <提交>` 复查。下表按影响分组，每个提交列一次。U05 记录时 C 行为测试均为 `not_run`。后续实测及 U08 判定见文末。

| 提交 | 变化 | Qaplet 对应检查 |
| --- | --- | --- |
| 809cf73、1eb3862 | ARM64 限定 Apple 才启用 47 位装箱，NaN 快速判断 | 同一 APE slice 跨 OS，见 0001。另测 x64 浮点 NaN |
| c530305、b50e8fc、88d5d76 | Symbol 转 atom 的引用、禁止原地拼接 atom、WTF-8 文档 | 模块键、属性名、不可配对代理项和 NUL 往返 |
| e8b6919、64049e7、a6da4a3、3cd97a8、9032e44 | 16 位引用、参数创建错误、词法域上限、编译 OOM 与 SyntaxError、直接 eval 闭包上限 | 区分源码错误与资源耗尽，编译失败不污染缓存 |
| 28e801a、712e8c0、ef661c3 | Import Text、属性参与模块比较、Import Bytes、数组解构导出 | 检查宿主规范化前后身份、JSON 及失败重载，不开放新的资源路径 |
| 1d3ae04、5e741b8、dab790c | Immutable ArrayBuffer、C 查询与转换、Uint8Array 创建和复制、只读视图修复 | 检查写入、描述符、C API 和实际存储预算，保持 ABI 1 |
| 66fdddf、813636e、56d38b8、0e04abf、b5fe2d4 | maxByteLength 转换、释放回调去重、RAB 视图长度、越界 transfer 和 BigInt64Array.with 异常 | 对照 0003 的转移失败、外部存储、分离及视图失效 |
| 0943061、e36f864、b833931、3fe7cd5、4133ff4 | 定义属性、描述符、不可写 shape、冻结/封存失败清理 | 注入分配失败，检查引用回收和异常身份 |
| f68db0e、88130c0 | 反序列化空引用及模板封存 | 引擎回归，禁止据此开放外部字节码 |
| b25da59、2519774 | 扩容失败保留长度、数组分配乘法溢出检查 | 受限分配器逐点失败，验证长度、账本及销毁 |
| 1cc7446、af2e282、e25861c、a6eea6a、6d0b7e1、5e0646c、1cbb32a | sort、可扩展性、长度读取、数组拷贝方法、构造、查找快路径及只读 length 的检查顺序 | 有副作用的 getter、Proxy、空洞和只读数组 |
| 673c622、55436af | 模板/私有字段后的正则与 v 模式转义 | 解析器正反例 |
| 3134fbd、092277a、a02eef1、585a4ab | 数组迭代长度测试、消除重复解引用、重入顺序、展开 next 抛错时跳过 return | 区分 next 异常和取得值后失败的 IteratorClose |
| 3579302、2f97a49、fbc494b、96faa78、5e3c867 | for-in 异常、drop 跳过取值、Iterator.from、不可扩展接收者的 toStringTag、zip 重复释放 | 重入与异常路径在 sanitizer 下检查 |
| d28175a、557d843、1eba383 | IteratorNext、绑定函数 instanceof 栈检查和 with 可选调用深度 | 栈预算、正常异常和强终止分开测 |
| 76feca5、fa8665b | with 跳转和数组内建中断轮询 | 热路径、期限、同步入口早退，见 0006–0008 |
| dfe36a8 | allSettled/any 失败时释放元素函数 | 失败后 GC、拒绝批次和事件次序 |
| 8cf856b、c4b449c、c9d81f5、802848b、b19b2ec | 私有字段 in、数组字面量、解构语法、rest 函数长度、展开字符串 | 检查原始 FunctionBody 语法与 EOF 边界 |
| 7e59fe8、1febd3c、9984f4f | 撤销 Proxy 的函数源码、代理可扩展性不变量、计算属性报错 | 代理陷阱及 Error 栈与身份 |
| 0a0f817、4cbdf17 | sumPrecise 与禁用 Intl 时的 toLocaleString | 运行现有无 Intl 模式 |
| 8922f5a、c11aabf、c7addb3 | 连续 Map/Set 记录、索引哈希链、弱键查找、压缩时调整活跃游标 | 删除、增补、清空、重插、弱引用和 GC |
| 3cddd4c、014389e、e5ac135、3882abf | quickjs-libc 的 waitAsync 轮询、唤醒管道满、worker 测试退出、MessagePort 生命周期 | 当前调度器独立。检查 Atomics 等待者退出和取消，不继承 libc worker 的修复结论 |
| f2e4461、8120a9e、681f105、3cbe3f2、e585640 | Temporal 日期和时区，Intl 缓冲区、NumberFormat 边界、DateTimeFormat OOM 与 ListFormat | 现有构建未开启 CONFIG_TEMPORAL_INTL，保持原策略 |

## Patch Reconciliation Matrix

以 [清单](../../third_party/quickjs/patches.json) 的顺序，在独立临时检出上先 `git apply --check`，再用 `git apply --reject` 保留可应用的块供后续定位。每项检查都受前项部分应用影响。原件在 `out/m31/patch-audit.json` 和四份 `*.rej`。此树禁止参与供应。下表的 `retained` 仅表示拟原样保留且文本检查通过，`blocked` 表示需重新移植。未认定任一补丁上游等价。

| 补丁 | 原始目的 | 相关变化与决定依据 | 处理 | 行为合同 | C 验证 |
| --- | --- | --- | --- | --- | --- |
| 0001 arm64-full-pointer-values | 保留指针 bit 47 | 809cf73 仍依赖编译宏，quickjs.h 冲突 | blocked | 全部 ARM64 编译单元统一完整指针 | not_run |
| 0002 module-name-no-nul | 防止模块名 C 字符串截断 | 新导入分支也需检查 | retained | 静态、动态均拒绝，普通属性不受限 | not_run |
| 0003 array-buffer-storage-observer | 实际容量、所有权与退役 | 新 API 引起头文件冲突，813636e 改回调 | blocked | 物理释放与账本各一次 | not_run |
| 0004 module-compile-boundaries | 精确语法、暂缓注册、重试与粘性链接错误 | attributes 与 link_exception 初始化和注册顺序冲突 | blocked | 语法探测无副作用，仅消费私有 runner 拒绝 | not_run |
| 0005 node-rejection-candidates | 引擎堆内 FIFO 根 | Promise 失败释放不提供候选队列 | retained | 低配额、跨 GC、关闭无 JS | not_run |
| 0006 runtime-termination | Owner 不可逆信号 | 新轮询只触发中断 | retained | catch/finally 不续跑，Host 存活 | not_run |
| 0007 termination-poll-hot-path | 快速读取已发布原因 | 数组及分支新增轮询 | retained | 不逐字节码读时钟，保持 50 ms 合同 | not_run |
| 0008 termination-interrupt-return | 同步早退前发布原因 | 新轮询返回路径增加 | retained | 禁止终止后重入，保留普通异常 | not_run |
| 0009 module-normalize-attributes | 查缓存前验证属性 | 属性参与查找仍需宿主策略 | retained | URL、JSON、错误属性与别名一致 | not_run |
| 0010 guarded-sync-module | 同步加载前审计静态图 | 新属性和导出改变图 | retained | TLA 和祖先重入在执行前拒绝，不排空 Jobs | not_run |
| 0011 node-require-namespace | 独立 require facade | 模块字段和初始化均冲突，依赖 0004 | blocked | 共享 live binding，显式 __esModule 优先 | not_run |
| 0010 node-rejection-events | 初次和延迟处理事件 | dfe36a8 未实现 Node 事件 | retained | 原 Promise 与 reason 身份，无额外强根 | not_run |
| 0012 node-rejection-batches | 分批处理且隔离监听器异常 | 描述符及异常处理变化 | retained | 仅丢弃当前批余项 | not_run |
| 0013 node-error-stack-capture | Node 选择性捕获调用栈 | Proxy、属性错误变化 | retained | CommanderError、栈删除与帧身份 | not_run |
| 0014 module-export-atoms | CJS 导出名保留 NUL | atom 生命周期及解构导出变化 | retained | 注册和初始化同一 atom，区别于模块名 | not_run |

## 移植后的优先反证

1. ARM64 在 Linux 原生 4 KiB、实际 64 KiB 来宾及 macOS 同字节测试。比较宿主、SDK 和引擎的 sizeof、对齐、tag、48 位指针往返和跨 C 调用。未验证前保留完整指针。
2. 813636e 在 detach 调用后和转移出存储后清空 free_func/opaque。逐条追踪 observer、外部释放函数和真实容量，覆盖 resize、transfer、transferToFixedLength、transferToImmutable、detach、最后 GC 及各分配点 OOM。成功仅一方持有，失败旧值可用，废弃 view 不再指向已释放存储。分别断言物理回调次数与预算归零。普通 Node Buffer 可写，immutable 写入拒绝与属性描述符一致。
3. 对照 [模块入口](../../src/modules.c) 验证属性策略，覆盖包 URL、JSON、CJS/ESM、文本及字节、失败重试、模块名与导出名。不能由引擎命中缓存绕过宿主授权或计量。新 C API 仅作内部调查，公开 SDK 不增符号。
4. 新轮询测试同步退出、长数组、native 返回、模块执行和 Promise Jobs。对齐固定 Node 的 nextTick、unhandledRejection、rejectionHandled、uncaughtException，核对内部 Promise、用户异常、核心终止和累计预算。
5. [集合夹具](../../tests/fixtures/dependency-upgrade/collections.js) 保留 [#638](https://github.com/bellard/quickjs/issues/638) 的 100 次断言及双游标。C 另跑弱键 GC、Iterator.zip 抛错、getter 重入、OOM 和栈限。在 Ubuntu 原生 ASan/UBSan 与 APE 分开记分。
6. C 首次构建后分别记录标准模式与 Node 模式实际可见的 JS 能力和限制。当前不承诺 text/bytes 资源接入、mmap 只读、worker_threads、Intl/Temporal 或网络 TLS。

## 2026-12-15 U06 移植与 U07 本地实测

C1 `17af0a1b` 的 [15 项清单](../../third_party/quickjs/patches.json) 仍按原顺序应用。上表是 U05 原件。除以下四项外，其余 11 项按各行理由保留原始字节，含两个不同的 0010。没有用上游近似行为替代宿主合同，也没有删除补丁。

| 补丁 | C1 决定 | 行为验证范围 |
| --- | --- | --- |
| 0001 | 移植宏条件，仍排除 AArch64 的 47 位 NaN boxing | 双架构编译通过。U08 已在两台原生和 64 KiB 全系统来宾验证高位指针往返 |
| 0003 | 移植声明，切换只读时刷新已有视图，外部缓冲区复制成功后仅在有回调时释放旧存储 | 23 个 C 场景（含转移分配失败后原存储和视图可用），Node 同步及异步文件读入拒绝只读目标，允许只读来源 |
| 0004 | 保留上游 attributes 初始化和本地链接异常、推迟注册语义 | 两种模式中先导入普通模块，再用 text、bytes 或错误的 json 类型导入均拒绝，最后仍命中原身份 |
| 0011 | 适配 attributes 字段与导出名数组扩容接口，保留独立 require namespace | CJS、互操作、NUL、JSON 定向 Oracle 均通过 |

Ubuntu x64 冻结供应记录在 `out/m32/sdk-c1-r2/`。CLI SHA-256 为 `4d9b614f0ec4d4c62ddb25ef5915dc936e6954b5a2fde990bd3771eb288e59e0`。Linux Fast 241、包外 C SDK 112、Windows 本机 239 项通过。Windows 符号链接在本机受限。该平台按合同可选，U08 托管环境实测通过。固定 Node 的 10 套定向 Oracle 90 项及解析真实夹具后的强退出 16 项通过。首次直接传模板未执行用例。初次本地检查发现测试仍断言旧树，依据 Git 对象修正后 1120 项中 849 项执行通过、271 项条件跳过。以上均不计作五原生 Full。

Ubuntu GCC 对同一补丁源码按引擎的 `-fwrapv` 使用 `-O1 -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all` 和泄漏检查。分别链接 [存储](../../tests/native/engine_storage_observer.c) 与 [引擎](../../tests/native/engine_upgrade.c) 测试，在仓库根运行。未带 `-fwrapv` 的首次探测在 quickjs.c:37316 有符号左移报错，原始日志保留。直接 eval 的闭包测试需给两个调用帧留出 4 MiB 栈，之前先触发了独立栈限。修正后的 `out/m32/native-wrap-storage-r6.log`、`native-wrap-iteration-r6.log` 覆盖弱键 GC、#638 恰好 100 次、Iterator、OOM 后恢复、作用域和闭包上限、长数组中断与残留等待者销毁。新增断言发现旧 C 夹具传入单个对象参数，构造器还读取偏移和长度，导致空视图也能通过失效检查。现显式补齐两个 undefined 并检查转移前 8 字节、转移后零长度。扩容失败后原数组逐项校验并再次 push，终止时 catch、finally 和后续代码均未回调 C。Linux 和 Windows APE 另跑集合、迭代和只读文件夹具。

Linux 和 Windows（显式 stdin 管道）APE 两模式运行 [attributes.mjs](../../tests/fixtures/dependency-upgrade/attributes.mjs) 均成功。Iterator.zip、transferToImmutable 和 Atomics.waitAsync 可见，Intl、Temporal 未启用。等待值不匹配、零超时及同 Runtime notify 已核对。Qaplet 没有接入独立的 JS_AtomicsPollWaiters 定时轮询或跨线程唤醒，不承诺定时异步等待、worker_threads 或文本和字节资源加载。用户模块策略保持原边界。

Windows Node 模式初试 NUL stdin 得到 code=6 UNSUPPORTED。相同入口只改成管道即通过。另用 ordinary.mjs 在 A、B、C1 逐一对照，NUL 输入均失败、管道输入均成功，见 `out/m32/win-c1-extra/stdio-comparison.json`。这是已有输入类型限制，独立于 setsid 后显式 CONOUT$ 的写入语义。

A、B7、C1 实测在 `out/m32/abi-abc.json` 和 `abc-c1.json`。B7 CLI、库及头已与 B 正式供应复核同字节。三组头文件相同，x86_64、ARM64 各 404 个 qaplet_ 符号相同。Linux x64 八轮交错中位数如下，冷启动只控制加载器与 CLI 私有页，不控制宿主底层缓存。

| 毫秒，另注除外 | A | B | C1 |
| --- | ---: | ---: | ---: |
| 冷启动 | 9.33 | 9.25 | 9.20 |
| 热启动 | 10.75 | 11.19 | 10.99 |
| Node 工作负载 | 174.03 | 171.52 | 168.34 |
| 算术 | 24.13 | 22.21 | 23.87 |
| 10 万个对象分批分配 | 12.79 | 13.27 | 13.19 |
| 集合 | 12.63 | 12.18 | 9.17 |
| Buffer 与 TypedArray | 2.21 | 2.29 | 2.19 |
| 1,000 次 setImmediate | 5.41 | 5.64 | 5.30 |
| 12 次 1 ms 定时器 | 12.86 | 12.91 | 12.78 |
| 空闲 RSS KiB | 1976 | 2224 | 2224 |
| 空闲 CPU % | 0 | 0 | 0 |

U08 于 2026-12-15 [通过严格回读](qaplet-m32-full-validation.md)。`4ec3f1e3` 的两份独立 Ubuntu 供应与本地 C1 的 CLI、公开头和双架构静态库相同。跨提交复用以上对照仍需重新核对产品字节和适用合同。
