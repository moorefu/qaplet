# M3 第 37 票 · execFile 验证

产品源码固定为 `e1f954a39df8cc26df78c7a4c0d364612d217072`。SDK 和 CLI 由 Ubuntu 22.04 构建，Windows 使用同一批供应字节。以下测试子进程来自本仓库，运行夹具未加载 npm 包。

## 行为与平台范围

- `execFile` 使用托管 `ChildProcess` 入口和实例 stdio 路由。`pipe`、`inherit`、`ignore` 使用与 `spawn` 相同的映射和校验。固定 Node 的 `execFile` 始终建立三路 pipe。Qaplet 的混合路由补验单独观察实际继承的 stdout 和仍被捕获的 stderr。
- Unix 的默认终止请求使用实际 SIGTERM。Windows 默认使用实际可用的强制 SIGKILL，显式 SIGTERM 以 `ERR_QAPLET_UNSUPPORTED` 拒绝。`killSignal` 用于 timeout 和输出溢出，Abort 沿用平台默认信号。Abort 的回调可以先于子进程物理终止。
- 默认 stdout、stderr 分别按 1 MiB 计量。方法边界保留 Oracle 的二进制或 UTF-16 片段。低实例额度以 `RangeError` 和 `ERR_QAPLET_LIMIT` 拒绝超过上限的块，保留已接受的部分。`Infinity` 仍受实例捕获和 Buffer backing 额度约束。捕获的 Buffer 进入回调后继续由现有 backing 计量，释放引用后额度恢复。

## 前置验证与失败记录

- 第一个公开二进制输出夹具在固定 Node v24.21.0 通过。在已验 `ef332b1` Ubuntu CLI 上自然缺失 `execFile` 导出，返回 1。原始输出保存在根 `out/qaplet-m3/37-smoke-linux-x64-red/`。
- Ubuntu 生成的定向 overlay 在 Linux 和普通 Windows 消费上下文分别通过 12 个固定 Node 夹具。包外 C overlay 在 Linux 通过额度、真实持有和五种终止路径，在 Windows 通过额度和五种终止路径。受限 Windows 进程启动旧供应和 overlay 都可超时，普通 Windows Job 捕获复验通过。原始 overlay 数据保存在 `out/qaplet-m3/37-overlay-7/` 及 `37-smoke-{linux-x64,win-x64}-37-overlay-7/`。
- `85cf5fa` 的冻结构建在编译前拒绝能力摘要漂移。工作树的 CRLF JSON 与 Git 规范化后的 LF bytes 不同。`e1f954a` 使用固定提交的 LF bytes 重新生成摘要，并在冻结源码通过能力生成检查和 12 项能力合同测试。SDK 包外和标准 Host 验证入口也已按适用平台选择这批新用例。
- `e1f954a` 首次锁定构建在 Host 链接耗尽 D 盘空间。保留失败的 workflow、SDK 和原始链接日志。恢复现有构建目录容量后，原样重试同一提交。

## 固定供应与 CLI 验证

从现有 Ubuntu 验证工作树运行 `python3 scripts/dev.py build-sdk --source-ref e1f954a39df8cc26df78c7a4c0d364612d217072 --output-dir out/37-sdk-e1f954a-retry`，复用仓库根 `.cache/`。源码、工具链、配方和 ZIP 成员身份均通过复核。配方 SHA-256 为 `519de91ea97353c9db95340559a7843b0ddc66908277d473a8b6b99a6f06e689`，SDK 内容身份为 `30231ae83776e8c316657e2010dc22e32c7fccde32442d8644b80d56c02db751`。

- `scripts/node_child_process_acceptance.py --case execfile` 在 Linux x86_64 和 Windows x86_64 各匹配 12 条固定 Node v24.21.0 对照。实际子进程覆盖非零退出、启动错误、预先取消、运行时取消、timeout、完成先于取消、默认 1 MiB 边界、两路溢出、零边界、UTF-8 和断管。两端全部产品用例在监督器清理前的保留进程数均为零。签名 Oracle 取得原件 SHA-256 为 `35913d813f2b0edd0ac6e36140038640fa82316e751936faaae01b2f4dba5643`。
- 独立夹具使用同一供应记录原始 Abort 信号。Linux 产品与 Oracle 均为 `SIGTERM`。Windows 产品为 `SIGKILL`，Oracle 为 `SIGTERM`。报告逐侧核对信号和退出，并记录实际清理。主差分套件校验两平台已声明的结果边界。
- 两端使用同一 CLI 字节补验混合 stdio。子进程 stdout 的 `O` 实际写入继承的普通文件，回调 stdout 为空，stderr 捕获完整 `é漢🙂`。回调先于公开 `close`，监督器清理前两个用例的保留进程数均为零。
- TypeScript 6.0.3 核验了实际供应的文本和 Buffer 回调重载、别名、错误类型以及 shell 与未选信号拒绝。应用级 `skipLibCheck` 通过，完整声明检查仍报告第 31 票已记录的 `node-buffer.d.ts` TS2430。独立 Ubuntu 合同套件执行 537 项，其中 289 项通过、248 项跳过。

## 包外纯 C 验证

- Ubuntu 从封存 ZIP 提取 SDK，在源码树外仅使用供给的公开 C Header、C Host 源码和静态库编译并执行 112 条用例，全部通过。新增额度用例同时检查超额 timer 在进程提交前被拒、输出上限与 `Infinity`、回调持有 Buffer 时 backing 仍计费，以及结束后的额度恢复。
- Linux 真实子进程先安装 SIGTERM 忽略，再发出就绪字节。Abort 回调已经收到已捕获输出时，包外 Host 仍观察到该 PID 存活，唯一 child slot 的第二次提交返回 `ERR_QAPLET_LIMIT`。输入关闭后子进程自然退出，Host 确认 wait status 已收取及所有计数恢复。
- Linux 与 Windows 的五条终止路径覆盖 unref 后的自然结束、显式退出、SDK stop、FAILED 和直接 close。前四条在 Context close 之前证实物理终止，直接 close 单独验证关闭前仍存活及关闭后回收。Windows 运行同一包外 Host 和 PE child，额度及终止两条新增用例、相邻三条托管 child 用例均通过，Job 监督器介入前保留进程为零。POSIX 持有夹具在 Windows 记录为 `not_run`。

独立 Ubuntu `fault-consume` 从同一封存 SDK 重放 25 条包外受控 native 边界用例，全部通过。受控创建失败、物理执行者占用、混合终止的首因及清理验证保留单独报告。上面的 Linux 和 Windows 真实子进程结果来自普通运行用例。

## 声明补验

`d999cb5` 修正显式 `execFile<'buffer'>` 的两个重载，只有明确传入 `encoding: 'buffer'` 才承诺 Buffer。无 encoding 和显式 `undefined` 的选择仍推断为文本。该提交改变 `scripts/capabilities.py`、生成的 `types/node-child_process.d.ts` 和 `tests/fixtures/node-oracle/child-process-execfile-types.ts`。`scripts/sdk.py` 仅将该 TypeScript 夹具加入配方输入清单。原生产品源与生成能力头保持相同。

用同一个回归夹具验证 `e1f954a` 原封存声明和仅替换 `node-child_process.d.ts` 的声明 overlay。原封存声明错误接受两种缺少 encoding 的显式 Buffer 调用，也错误推断 `encoding: undefined` 的文本回调。声明 overlay 的应用类型检查通过，TS2430 仍为既有全库检查问题。原生收据对应 `e1f954a`，声明 overlay 自身提供修复的类型结果。

## 原始收据

下列路径相对于 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。报告目录保留命令、原始输出、退出信息与清理事实。

| 原件 | SHA-256 |
| --- | --- |
| `37-sdk-e1f954a-retry/workflow.json` | `aab996b30532196061e15712e3a54e43203969bd63bf42b81b38966a6cb70be0` |
| `37-sdk-e1f954a-retry/sdk-build.json` | `214684e5a3ced24ec9fc58031ba99611a790410464fceb4f746680c4aa2b7127` |
| `37-sdk-e1f954a-retry/source-snapshot.json` | `b009fff1d16f71630060e1ca4056f1d576a5aeb3f66dcb922259fd9726e5a3be` |
| `37-sdk-e1f954a-retry/artifacts/qaplet-sdk.zip` | `51f94341e28aab0c71bea4f8bf9f75b86493abd170c3f468b964d1fc324b9df3` |
| `37-sdk-e1f954a-retry/artifacts/qaplet.com` | `6b5fed1dcdd8743e1d418d1bcc5d36b02499241cd11cd0b8004c7112b0356226` |
| `37-sdk-e1f954a-retry/artifacts/qaplet-host.com` | `3a47535eb4c252a8709196de3dbc60cd9666183c423d0782d2139078d3d54bee` |
| `37-sdk-e1f954a-retry/artifacts/sdk/process-child.exe` | `790ee0a74734568c960fb52b8e50de0fa8850f9fce86173c92ae275d49ddda9d` |
| `37-oracle-e1f954a-linux-v2/report.json` | `777a7fcaa4657ae10d7c89996e183fee0b2053c6b9c6b51b38d09344a7f81403` |
| `37-oracle-e1f954a-windows/report.json` | `c63047df817719f54945c50a541064ddb1de2fe37b0f2d6f769984d8f2288bca` |
| `37-signal-e1f954a-linux/report.json` | `6939894ab469a04318f5b2f8ddb1f6b7a53d6ceb260203c1998e2570442310c5` |
| `37-signal-e1f954a-windows/report.json` | `01189114eb2545303a2ef51b530fa57870da6e4690dc93b04ffb191f8b516859` |
| `37-stdio-e1f954a-linux/report.json` | `bc8167472fb934c48bb6b8715777153c3eaef11a42b878c16f7aad325f271a76` |
| `37-stdio-e1f954a-windows/report.json` | `5c98d9b6f621255cb373d8ba26e1a219670ccabce0cd03a4feb1d83c3c3685b5` |
| `37-package-e1f954a-linux/report.json` | `faae5ba26405222207e76a141cb70bd1f811edafdaf1bcc1a6be754e01f32f75` |
| `37-package-e1f954a-linux/artifacts/qaplet-process-host.com` | `fd4d4c63348132711ba673a2cf074fef1cbf338664af87acfba014880475cf5e` |
| `37-package-e1f954a-windows/report.json` | `71a583bb57922c8104d7371f0076040e356cfff0d4a6cfde04201bf5b85bc0ce` |
| `37-fault-e1f954a-linux/report.json` | `e4e9a396a3747e7a11bae1cf32664f2f0d78d6fda24f0428723919b0f491b2b3` |

根工作区 `out/qaplet-m3/37-types-e1f954a.json` 的 SHA-256 为 `41341e9702d9c73b3c55d4bdc8506b8c606e48411a4a1969ba39569d4dbe17bc`。`out/qaplet-m3/reviews/continuation-20261129/contracts-37-e1f954a-independent-store.log` 的 SHA-256 为 `cbe5a52f64aeae4f5271f9bcd86b75e4a126d8e6601476265b4d7da4f3f9f2f2`。

声明回归原件为根工作区 `out/qaplet-m3/37-types-explicit-buffer-red-e1f954a-v2.json`（`fce83d3eee7745dd69b1adbe145efc1e41d5ab5d45564e83730e8e70c05a89ed`）和 `out/qaplet-m3/37-types-explicit-buffer-green-v2.json`（`c490bda426f8e37ad136607ec5d8a2bdf26b4b4003c5bb40b73e9ad04785b79b`）。生成声明 `types/node-child_process.d.ts` 的 SHA-256 为 `06024ac007971f837a81e2acade8a94fe21a50acbb0424e59882cc2353105a59`。

本记录保留 Linux 和 Windows x86_64 实跑范围。其余原生 Host、实际 64 KiB 页和耐久门禁由后续验收票判定。

## 独立审查修复

产品修复 `947923a` 合入接受第 34、35 票的集成提交 `e4ce878` 后冻结为 `f84e6a06382305a4bc8680b89ea69058b4ac0af3`。本轮定向制品以已封存 `2ebdb4f` SDK 为底，Ubuntu 替换本轮改动的三个实现对象并重链 CLI 与包外 C Host。Windows 使用同一组 overlay 字节和 `2ebdb4f` 供应的 PE child。本轮没有生成新封存 SDK。前述 `e1f954a` 供应、包外和受控故障成绩仍对应原始版本。

- 固定 Node 与 `2ebdb4f` 验证了前置 `close`、`error`、`data` 监听顺序及显式 `encoding: undefined` 的差异。修复使用正常 EventEmitter 顺序，按 listener 额度在 native 提交前注册，失败时撤销已注册的监听和准备资源。无编码选项使用 UTF-8，明确给出 `undefined` 使用 Buffer。调用返回的某一路 `setEncoding` 可以只改变该路的回调类型，声明记录了该变化。
- Linux 真实 SIGTERM 忽略夹具表明 timeout 或 maxBuffer 先发出终止请求时，随后 Abort 仍会到达尚未退出的 child。两个用例都只回调一次，并保留已经取得的输出。Windows 第一次 overlay 在短 stderr 溢出时重复观察到实际终止请求的 `EPERM` 覆盖 maxBuffer。保留既有捕获失败后，同场景 8 次重放全部通过。
- 最终 overlay 在 Linux x86_64 和 Windows x86_64 分别匹配 19 和 17 条 CLI 对照。回调抛出普通异常时走 `uncaughtException`，本次 `close` 派发中的后续监听不会被调用。包外 C 在 Linux 通过 6 条，在 Windows 通过 5 条，包含三个相邻第 36 票用例。公开 C 覆盖全满与部分可用的 listener 额度、真实存活的 child 和 stop／close 路径。物理资源为零在 close 与 quiesce 后检查，显式的 close 前回收观测仍单独执行。产品用例在监督器清理前均无保留进程。
- TypeScript 6.0.3 应用检查通过。无 encoding 的重载推断文本，明确的 `undefined` 推断 Buffer。显式泛型必须传入匹配的 encoding，默认关闭 `exactOptionalPropertyTypes` 的配置也拒绝将明确的 `undefined` 声明为 UTF-8。全量声明检查仍只有既有 TS2430。

| 定向 overlay 原件 | SHA-256 |
| --- | --- |
| `37-repair-red-linux-x64/report.json` | `f19b0479b538494b3d5f3bef57a9637f01c08cc193cf71ceb8220ab64f5c792f` |
| `37-repair-red-win-x64/report.json` | `3932fa7822b236dbe7c8d848de1d257e2c6c38e2e93167607d02e5046e5abfbe` |
| `37-repair-red-overflow-abort-linux-x64/report.json` | `ec4e8462f3b6f1f9f5a477e14543ea03e5cac3df9f988d2b82fb9cfb55feffe4` |
| `37-repair-37-repair-overlay-2-linux-x64/report.json` | `fd1dd4a75c5e9654f01b314a4cecf191f09dbcf1df91bd81b9878baf51fe3a83` |
| `37-repair-37-repair-overlay-2-win-x64/report.json` | `2c81118cc415140e8b34f295146a30bee73333515949e219e40232839f5e420f` |
| `37-repair-c-37-repair-overlay-2-linux/report.json` | `9d30a68dc78ba12730884c1ca00ca9a77f3b502871be761459f885c72b19c894` |
| `37-repair-c-37-repair-overlay-2-win32/report.json` | `98a7e079230a8b267719adf5cbb8dcdf8c3d7b9a74cd802a3fca25f671f8e27f` |
| `37-repair-overlay-1-stderr-race-win-x64/report.json` | `eaf785c6b337f744f8f08cba5a62e5efe2700cf92094dc2961222c5c862d7259` |
| `37-repair-overlay-2-stderr-race-win-x64/report.json` | `ed0fa0f6048f6d443ae66dce8e5cc575893617cdd62d03bcc857bd56d6e5a8ef` |

根工作区 `out/qaplet-m3/37-repair-overlay-2/` 记录编译及链接命令 `commands.json`（`361c95ae37b78b51878e0c4b1fe31eabafa4bf0a6292f3c080345c7748faba57`），CLI `qaplet.com`（`e8bcc0614c6b7efe573b42c16152c4e2db045731a2cdd69f8193b9ec0ff19334`）及 C Host `qaplet-host.com`（`86c10354d321a6d939eef6761a91d9d37973a2e9fa8a6ac52743a1be8a760872`）。类型复验 JSON 为根工作区 `out/qaplet-m3/37-types-explicit-undefined-repair-v2.json`（`face4247c6e59ea541fca6a782350fd64ae85f90173968947402edbf58a25acc`）。

## 第 37、40 票共同封存供应复验

本票最终运行证据使用 Ubuntu 冻结源码 `23fe2889f6ee42b1617dca7f9ad7b879b5c41562` 和 `out/37-40-sdk-23fe288` 的共同封存 SDK。配方身份为 `10ec3f4d395048f6d85d8489551bb5216768782a069ae9a137011a10d4030682`，SDK 内容身份为 `87dc84348848ba4139f21c7a4060622ae67cd54511ce340572f35382e0941efb`。Linux、Windows 的 CLI 及 C 重放使用各自相同的 Ubuntu 产物。本票跑出的应用夹具未加载 npm 包。

- Linux x86_64 和 Windows x86_64 分别匹配签名锁定的 Node v24.21.0 对照 19 和 17 条。使用版本目录 `.cache/node-oracle/v24.21.0` 及前述签名回执。覆盖前置监听顺序、显式未定义编码、单路编码变化、回调异常、取消后实际命令结束和两路输出边界。Linux 另外覆盖 timeout 或 maxBuffer 先请求真实 SIGTERM，随后 Abort 到达仍存活直接子进程的竞争。两端所有产品用例在监督器清理前均为零保留进程。
- TypeScript 6.0.3 使用从 ZIP 解包并核对摘要的 21 份声明，以及与供应配方逐字核对的回归夹具。应用级 `skipLibCheck` 通过。完整库检查仍报告既有 `node-buffer.d.ts` TS2430。声明 `sdk/types/node-child_process.d.ts` 的包成员摘要为 `0f8f06e1d16ae8b2ee8f70182e0a6ee08cb09c54e9632a4adb117a9cf21f483e`。
- Ubuntu 包外 `package-consume` 通过 112 项，包含 `m3-execfile-limits`、`m3-execfile-held`、`m3-execfile-retirement`。真实 Linux `m3-execfile-held` 在 Abort 回调内观测到仍存活的直接子进程、部分输出和第二次接受失败，在 Context close 前证实其 wait status 已收取。物理资源归零在 close 和 quiesce 后核对。Windows 消费同一个包外 C Host 和 PE child，额度、终止路径和三个第 36 票回归均通过，监督器清理前均无保留进程。POSIX SIGTERM 持有夹具在 Windows 保持 `not_run`。
- 独立受控用例 `--cancel-physical` 仅从同一 ZIP 提取公开 C 源、Header、两个架构静态库及 PE child，在包外重链并复核。Linux 与 Windows 通过。该夹具挂起进程 helper 的 TLS 析构，在子进程已经 reap 后观察 helper、容量和 `BUSY` 保留，放行后验证真实 join 和 quiescence。它补充上层 Node `execFile` 真实 child 存活探针，二者观测边界各自独立。受控用例的 Win32 报告使用未改动的 Ubuntu C Host 和 PE child 字节。

| 共同供应原件 | SHA-256 |
| --- | --- |
| `37-40-sdk-23fe288/workflow.json` | `f5d3872e0dc42a85d98cac811295330f655b7a9c95933bd798787f53ee12b76f` |
| `37-40-sdk-23fe288/sdk-build.json` | `f8e2ed4eb073bf97e4001d284dc468d848651cbe265c8925cd69fb9c52aab1fe` |
| `37-40-sdk-23fe288/source-snapshot.json` | `a502e851a9a026518431949269366ce4b0dad5d21e3ed15136034c0e50287d8f` |
| `37-40-sdk-23fe288/artifacts/qaplet-sdk.zip` | `5884d73176589bb0d648f3b9b724b0840f376fb9b7fb842fcfcbee2a2f9a7345` |
| `37-40-sdk-23fe288/artifacts/qaplet.com` | `222f7f0b4bd663dd49f0ad2eda3628222ee713d46fc66becacfa20b0247145f5` |
| `37-40-sdk-23fe288/artifacts/sdk/process-child.exe` | `790ee0a74734568c960fb52b8e50de0fa8850f9fce86173c92ae275d49ddda9d` |

上表沿用验证工作树的 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。下表保存在主仓库的 `out/qaplet-m3/`，执行入口为 `37-40-23fe288-replay.py`。

| 共同供应消费者原件 | SHA-256 |
| --- | --- |
| `37-40-23fe288-oracle-linux-x64/report.json` | `c4526d6b2bf03b1e78fdca88c7624d7261e6b7e9a1d5df2ff814b38e7d507cf3` |
| `37-40-23fe288-oracle-win-x64/report.json` | `32c17037b83690cc8b65ad19afc3f4b85e49691e98080d903014ca45584599cd` |
| `37-40-23fe288-types-win-x64/binding.json` | `6aec10764826dcf30349ba18e6a1fe2e9ad76d8baefee670313004c502ea8253` |
| `37-40-23fe288-types-win-x64/report.json` | `b627203eddb9c6bafd3330de404bac04c22d315ab7e050c7ef96cefc5d2394d4` |
| `37-40-23fe288-package-linux-x64/report.json` | `1e6ca5949275f1124604377f847fe84aa28671b3aa4f0b9f18443b6701379693` |
| `37-40-23fe288-package-linux-x64/artifacts/qaplet-process-host.com` | `02417a69890056e77bcea2f5640bd10fbabd816ac7fb89dd1c1034a9ed349fb2` |
| `37-40-23fe288-windows-c-win-x64/report.json` | `3553f9c1a96f39f140e235e421fe98558fba103ee80a99ef554aa9fcd7bb4424` |
| `37-40-23fe288-fault-linux-linux-x64/report.json` | `32fca0ee8e08540488c894396c2353923366c6096ac30746b13894ad1e5ccf53` |
| `37-40-23fe288-fault-windows-win-x64/report.json` | `25d00ab01373b635306c4fe55ea17396d941f623e47bfa8cc2b3a7428c9cf102` |
| `37-40-23fe288-fault-linux-linux-x64/artifacts/qaplet-process-faults.com` | `a29a61cf23e0cb20c5629af49fe1a4f198489b71e3404df24c5d179393007252` |
| `37-40-23fe288-replay.py` | `03618b6c5624f6e96d587e9d24e4785439754cbb75ce0173ce43c44c1b71f7f8` |
