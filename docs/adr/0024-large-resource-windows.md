# 0024 有界访问大资源，保持 QJB v1 不变

2026-12-27，M7 Runtime 候选。仅针对 Installer 构建的 Node 模式。平台扩展及稳定格式待评审。

## 现有能力与决策

- QJB v1 的 [Reader](../../src/qjb_index.c) 和 [挂载](../../src/qjb_mount.h) 已支持成员内区间读取，接入 [模块提供者](../../src/qjb_app.c) 与 node:fs。启动验证仍检查整个包，偏移和大小按 ZIP32 表示，应用上限 16 MiB。扩大这个上限会改变既有内存及启动合同。保留 QJB、VFS、旧应用及 Embed SDK ABI 1 原样。
- 默认交付一个 APE。保留现有 App Host、原 QJB 字节和 ZipOS 目录项，在外层 ZIP 增加 64 KiB 对齐的 STORE 成员。离线构建端记录真实物理位置。通过 process.execPath 打开宿主文件，避开 /zip 虚拟路径。独立更新及超大数据可以另选同一应用与 assets.qap，使用 ZIP64。新数据需要新的可信索引。两种模式互不回退。
- 沿用已有内置模块、Buffer 类型和 CLI 命令。扩展现有 [qaplet:fs](../../src/install_fs.js)，由 JS Builtin 根据 QJB 内可信索引选择资源，组合元数据、定址读取、流式消费和显式关闭。索引仅从受信打包输入生成，不执行任意外包中的代码，不依赖 ZIP 目录提供目标路径。信任根是调用方验证过的完整应用。更新索引时重新打包。QJB CRC 和 ZIP CRC 都不提供发布者认证。
- [node:fs](../../src/node_files.js) 的 FileHandle 已支持对同一打开句柄执行 stat、带 BigInt 位置的 read 和幂等 close。偏移为有符号 64 位，统计大小超出 JS 安全整数即拒绝。逻辑 fd、短读、已提交工作、关闭和 Runtime 清理沿用 [原生文件所有者](../../src/node_files.c) 的限制。Windows 使用已有 [映射视图](../../src/node_files_windows.inc) 的只读 FILEMAP 标志。64 KiB 向下对齐，按页计费，复制后撤映，关闭文件时关闭 section。POSIX 直接采用 pread。之前原型的 mmap 要求输入不可截断，未取得跨平台证明前不引入暴露 SIGBUS 风险的通用原语。
- 按窗口验证 SHA-256 后才能交付独立的 Buffer。单次小区间只验证涉及的窗口，完整验收必须顺序核验全部窗口。流按消费者速度读取，取消、异常和提前结束都不保留未完成的映射借用。每个读取器限制单次结果、并发请求和缓存数量，Buffer 或调用方保留的结果仍受 Runtime 原有内存限制。没有裸指针、可变的共享缓存或 JS 零拷贝保证。关闭先拒绝新工作，再等待在途文件操作。不能把进程映射地址空间等同于常驻内存。
- [Installer](../../src/install_fs.js) 的普通文件复制有独立上限。[Onedir](../../examples/onedir-bootstrap/transaction.mjs) 保留受约束解包、平台摘要白名单、健康检查和事务发布。安装示例将目标平台的资源句柄直接借给归档读取器。只有同一 Runtime 的两个预加载工厂持有注册表。原生解析器通过私有同步回调按需取块，策略和缓存仍在 JS 层。清理只针对已核对的新目录，预算与撤销边界见[Installer 说明](../development/installer.md)。解包、任意主机文件访问和大资源读取不合并为一个新特权接口。

## 接口与身份

- `await openResource(index, name, {positional?: boolean})` 只接受随应用绑定的版本 1 索引和成员名，调用方负责先核实完整应用来源。构建器约束输入合计 8 GiB，内嵌布局严格小于 2 GiB。索引快照与固定本地头、尾部摘要在首次读前核对。STORE 可直接定位。DEFLATE 的压缩流位置与解压偏移不同，拒绝把它当作可寻址窗口。任意不受信 ZIP 继续走归档检查。
- 元数据 `info.offset` 是物理位置 BigInt。`size` 和 `fileSize` 为经过安全整数门禁的字节数。`read(start, length)` 从资源相对位置读最多 256 KiB。`stream(start?, length?)` 是支持提前退出的异步迭代器，每段至多 1 MiB。参数只接受安全整数或范围内 BigInt。调用者须在 finally 中 `await close()`。每读取器最多 2 个在途读和 2 个 256 KiB 缓存窗口，另计返回副本及原生 I/O 开销，统计由 `stats()` 返回。默认 SDK 不加载索引或预留窗口。
- Windows 默认 FILEMAP，需按位置读取时显式传入 positional。映射失败和配额错误直接传播。每次通过同一已打开文件句柄执行读，不跟随同名新文件。并发替换不保证跨系统成功，旧缓存是已验证副本，文件被截断后读到短 EOF 或不匹配内容立即失败。文件系统级并发原地修改不在支持范围。发布新数据时先关闭服务，更新已检验的应用和资源对，再重新打开。同一用户名下的目录及索引必须可信。

## 兼容与回退

只支持私有、稳定、本地普通文件及构建器产生的布局。不接受任意 ZIP、压缩成员直接定位、并发原地修改或未知格式。大型 Windows 可执行文件、ARM64 64 KiB 真机、完整 M5 索引和 M7 门禁仍需独立证据。先撤回示例与配对数据，再撤回 Installer 导出、生成物及类型即可回退，旧版 qaplet pack、compile、verify 和 SDK 兼容性不依赖示例。

## 读取器接口补充

沿用 `qaplet:fs.openResource(index, name, {positional?, signal?})`，由每位调用方拥有独立文件、两个在途名额和两个缓存窗口。资源限制 8 GiB，物理位置保持有符号 64 位可表达的非负 BigInt，当前外层文件长度同时要求可被安全整数精确表达。所有逻辑参数接受非负安全整数或范围内 BigInt，拒绝小数和不精确的 Number。接口不改变 SDK ABI 1。

- `stat()` 返回打开时冻结的元数据，`size` 是资源逻辑字节数。STORE 偏移为物理文件内绝对地址。所有读取的起点为资源相对位置，互不改变游标。
- `read(start, length, {signal?})` 保持严格范围。`readAt` 签名相同，允许在末尾截短，起点等于 EOF 时返回空 Buffer。起点过界或请求超过 256 KiB 始终拒绝。物理短读不会被当成正常 EOF。只交付完成校验的副本。
- `stream(start?, length?, {signal?})` 仍要求范围完全合法。中止信号对单次操作生效，按打开阶段、读取与交付边界检查。已提交的 I/O 会先完成，取消不交付其结果。中止产生 AbortError 和 ABORT_ERR，原因为 cause。打开期间中止时若关闭同时失败，cleanupError 单独保留关闭异常。关闭立即拒绝新工作，等待已接受的工作，首次结果和 Promise 保留。调用者在 finally 中关闭；异常销毁由 Runtime 文件所有者回收。
- `resourceUsage()` 返回每个读取器的冻结快照。cachedBytes 统计当前持有的缓存副本，cacheBudget 为 512 KiB，inFlightBytes 和 peakInFlightBytes 统计请求的输出空间，returnedBytes 统计累计交付量，流仅在通过最后一次中止检查并交付块时计入。closing 从开始关闭起保持为真。计数不含原生开销、映射、JS 引擎和调用方保留的结果，不代表进程 RSS。之前的 stats() 保持可用。

## 可移植 CLI

Installer 构建工具在独立的 tools/resource-cli.qjb 中携带受信脚本。显式 --store 或 --assets 才进入该工具。脚本只以固定参数调用同一 CLI 的普通打包、编译、检查和验证入口。旧 QJB 仍为 v1、16 MiB 上限，新增的 asset-index.mjs 是普通应用模块，外层 APE 使用 STORE，独立 assets.qap 使用 ZIP64。没有新增可执行字节码格式。旧版无 --store 的应用和工具仍走原入口。旧版 Runtime 不提供 openResource，依赖它的新应用必须使用相应的 Installer 版本。撤销工具只需移除私有入口与打包步骤。

1. `qaplet compile app --store input.csv -o demo.com` 默认将一个名为 data 的 STORE 成员编入 APE。两轮固定字段宽度的 QJB 布局必须稳定。单文件大小必须小于 2 GiB，Windows 超大 APE 未准入。
2. `qaplet pack app --store input.csv -o demo.qjb` 产出普通 demo.qjb 与同目录的 assets.qap。普通 `qaplet compile demo.qjb -o external.com` 也可保留外包。运行时从当前工作目录定位外包，分发时把外包与同一应用配对。独立重建可执行 `qaplet pack input.csv --assets -o assets.qap`。
3. `qaplet inspect demo.qjb --assets` 校验 QJB 并检查 STORE 和 ZIP64 的规范布局、摘要格式与窗口数量，报告大小、偏移和可读能力，不执行应用代码。`qaplet verify demo.qjb --assets` 还逐块检查数据摘要并比对受信索引。直接检查 assets.qap 不提供来源认证，verify 单独只验证布局和 CRC，输出实测 SHA-256。外包必需且固定名，缺失、截断或错配时不能静默回退。

每个容器只容纳一个外层资源，普通 app 目录内的小资源保持原机制。asset-index.mjs 必须预留，数据源放在 app 目录外。构建必须使用私有、静态、本地、可信的输入和独立输出目录，不覆盖同名目标。写入异常尽力清理本次创建的输出。两个外包文件不构成原子发布单元，收到中断后应清点输出并重新核验。应用与外包应共同冻结、更新或回退。脚本限制按块读取与复制字节，生成时不把完整资源交给 JS。

## 混合布局与受验生命周期

`qaplet compile app --store legend.csv --external readings.csv -o mixed.com` 同时产生 Embedded 的图例和 External 的 ZIP64 数据。两者合计至多 8 GiB，单文件仍严格小于 2 GiB。复用 QJB v1 中的普通模块，默认导出是内嵌资源索引，附属的 `sidecar` 是独立外包索引。调用方分别调用 `openResource(index, 'data')` 与 `openResource(index.sidecar, 'data')`。CLI 对两份布局一起 inspect 或 verify。缺失、错配和篡改不会切换容器。应用按需打开时，只检查当前打开的资源和实际访问的窗口。需要完整验收时先执行配对 verify。

每次创建资源读取器取得独立文件所有权。任意一端打开失败，应用都负责在 finally 中关闭先前取得的读取器。测试通过 Embed Host 事件分别驱动两个 Runtime，保持另一个读取器活动，验证取消、异常和引擎内存耗尽后的跨实例隔离。仅测试构建使用 QuickJS 强制 GC。资源读取沿用现有私有工厂。Installer 归档工厂扩展私有原生 walk 以直接读取资源，新增 budget 和 cleanup 操作以约束额度、绑定并复核暂存目录身份。没有新增公开原生接口或 SDK ABI。回退时将混合程序和 assets.qap 一起撤回，原有单一布局不依赖 sidecar 属性。
