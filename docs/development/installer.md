# Alpha.3 Installer 开发预览

在 Ubuntu 从准备好的原件缓存构建。普通应用开发者直接使用试用包里的 `qaplet.com`。默认 SDK 保持 ABI 1，不自动包含 Installer。构建原件和许可证见 [依赖说明](installer-deps.md)。

```sh
python3 -B scripts/qjb_preview.py build --installer --check-builtins -o out/installer
python3 -B scripts/installer_smoke.py out/installer/qaplet-one.com
cp out/installer/qaplet-one.com qaplet.com
chmod +x qaplet.com
./qaplet.com pack examples/onedir-bootstrap -o example.qjb
./qaplet.com verify example.qjb
./qaplet.com compile example.qjb -o example.com
```

Windows 使用同字节的 CLI，命令前缀改为 `.\qaplet.com`。Linux 需要可用的本地 IPv4 回环。WSL 启用 Windows 互操作时可用 `bash ./qaplet.com`。在新建的本地私有目录中按[应用指南](../../examples/onedir-bootstrap/README.md)选择目标平台的离线包。试用包不含 Salt。QJB 限制沿用 16 MiB，安装原件可保留在宿主文件系统或绑定为 M7 STORE 资源。

## 公开能力

以 Node 兼容模式运行 ESM。三个模块均支持具名和默认导入，只在 Installer 配置中注册。它们访问宿主文件，应用需要稳定、私有、不能被其他写入者替换的目录。不要在回调里改动暂存树。同步操作占用调用线程。

| 模块和操作 | Linux | Windows |
|---|---|---|
| `qaplet:fs` 的 `lockSync(path)` | 非阻塞排他 flock，参与者须遵守锁约定 | 独占打开，冲突返回 EBUSY |
| `replaceSync(from, to)` | 同文件系统替换普通文件 | 同卷文件替换，打开的句柄可能阻止替换 |
| `syncDirectorySync(dir)` | 目录 fsync | 明确返回 ENOTSUP |
| `symlinkSync`、`readlinkSync`、`chmodSync` | 文件链接及 POSIX 权限 | 仅文件链接，可能需要权限。权限位无法完整保留 |
| `mkdtempSync`、`copyFileSync`、`cpSync` | 分块复制 | 同样限制，复制链接可能失败 |

锁对象必须在 finally 中调用 `close()`，不要删除或替换锁文件。目录复制需 `{recursive:true}` 和新目标，拒绝目标在源内，最多 12,000 项、64 层、512 MiB 文件数据，失败时调用方负责部分输出。既有 `node:fs` 提供 fsyncSync。Installer CLI 的递归操作限额为 12,002 项，覆盖整棵暂存树和两级容器。其他配置继续使用原值。

```js
import { codecFileSync } from 'qaplet:compression';
import { inspectSync, extractSync } from 'qaplet:archive';

codecFileSync('gzip', 'input.txt', 'new.gz', {maxOutputBytes: 1048576});
console.log(inspectSync('input.zip'));
extractSync('input.zip', 'new-directory', {sha256: process.argv[2]});
```

压缩接口支持 gzip 压缩、gunzip 和 xz 解码。文件输出必须不存在。增量接口使用 `createCodec(mode, options)`，依次调用 `process(bytes, emit)` 和 `finish(emit)`，最后 `close()`。输出块最大 32 KiB。输入和输出各限 256 MiB，XZ 解码器内存上限 16 MiB。拒绝截断、拼接和尾随数据。

归档按内容选择标准 TAR、tar.gz、tar.xz 或单卷 ZIP STORE/Deflate 子集。ZIP 不支持描述符、加密、ZIP64 或归档注释。输入上限 128 MiB，解码总量 256 MiB，单文件 64 MiB。最多 12,000 个路径节点，深度 32，仅可移植 ASCII 名称。拒绝设备、硬链接和重复文件。默认采用 `policy:'portable'`，拒绝大小写冲突和符号链接。便携模式下显式 `allowSymlinks:true` 仅允许可解析的同目录单名称链接，Windows 禁止落盘链接。Linux 目录使用 0700，普通文件按是否可执行选用 0755 或 0644，并受 umask 影响。不会恢复属主、时间戳、ACL 或特殊权限。

解包要求可信来源的 SHA-256 小写十六进制值。传入摘要时，Native Reader 使用同一已打开的描述符分段预读完整原件，校验后再启动解码与条目回调。消费时再次核对摘要。预读增加一遍输入 I/O，不扩大整包内存限额。使用调用者独占的稳定输入，避免并发改写。不得将本地 inspect 结果当作来源证明。支持 `maxEntries`、`maxBytes`、`maxFileBytes` 下调限额。在实例上限内，这三项调用级配额按条目顺序检查，超限时在本条回调和写入前抛出带有 `ERR_ARCHIVE_LIMIT` 和条目名的 `RangeError`。ZIP 目录的格式和实例硬限额检查仍先于所有条目回调。以同步 `onEntry({name,type,size,target,mode})` 观察或抛错拒绝，信号在摘要预读、解码、文件数据、条目和延迟链接边界检查。`AbortError.entry` 在处理文件数据或延迟链接时报告当前条目；摘要预读阶段及条目之间为 `null`。同步调用不驱动事件循环。验证完成后才能发布。中断恢复、配置和版本切换由应用负责。串行化状态文件不能保证断电后全树持久性。

## 大归档预算与直接资源输入

构建机可选用更高的硬上限。未启用该选项时，编译产物只能收紧预算。两种构建的初始预算相同。公开 SDK、QJB v1、通用文件操作和独立的压缩接口保留原有边界。

| 参数 | 初始值及普通构建硬上限 | `--installer --large-archives` 硬上限 |
|---|---:|---:|
| `maxInputBytes` | 128 MiB | 1 GiB |
| `maxDecodedBytes` | 256 MiB | 3 GiB |
| `maxFileBytes` | 64 MiB | 640 MiB |
| `maxEntries` | 12,000 | 32,768 |
| `maxDepth` | 32 | 48 |
| `maxXzMemoryBytes` | 16 MiB | 32 MiB |

可信入口可在处理任何请求前调用一次 `configureLimits(options)`，返回冻结的实例配置。只传非负安全整数。省略字段沿用初始值。配置尝试或首次检查、解包都会封存该 Runtime 的配置，失败后也不能重配。不需要提高额度的服务可在入口调用 `configureLimits({})`，避免由下游代码决定实例预算。各调用可用相同六个参数进一步收紧预算。越界时抛出 `ERR_ARCHIVE_LIMIT`，实际内存、文件描述符及执行期限仍可能先耗尽。XZ 预算约束解码器，不能代替 Runtime 堆上限。

实例的 maxEntries 同时限制归档记录数和路径节点总数。单次 inspectSync 或 extractSync 中的 maxEntries 仅下调记录数，maxNodes 单独下调包含隐式父目录的路径节点总数，不计目标根本身。两者省略时分别取实例的 maxEntries。maxNodes 不能用于 configureLimits，传 0 会拒绝首个条目。比如 a 和 sub/f 共两条记录、三个节点，maxEntries 为 2 时仍可通过，maxNodes 为 2 时会在 sub/f 回调和写入前报 ERR_ARCHIVE_LIMIT。深度从首个路径分量计 1。即使提高归档深度，每个链接目标的分量数仍取操作深度与 32 的较小值。链接展开次数另限 32。解码预算计 TAR 头、填充和内容，ZIP 计解压后的文件内容。原 `maxBytes` 单独限制文件内容总量。输入预算计归档本身的长度，不累加摘要复读或外层容器大小。仅解包失败时，内部私有清理入口能按该次操作的节点额度删除本次新建且身份匹配的未发布目录。首次读取身份、规范化或规范路径复核失败时不授权清理。清理前再次核验目录及实际打开的原生句柄身份。目标策略检查仅尝试删除本次创建且仍为空的探测目录，不遍历其子项。清理失败保留原错误并另附 cleanupError。若回调抛出原始值或冻结对象，则用 cause 保留该值。请在独占目录中核实残留后再处理。安装程序应为每个成功解包的组件规划独立的清理方案，避免整树超出普通递归删除限额。

```js
import {configureLimits, extractSync} from 'qaplet:archive';
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';

configureLimits({maxInputBytes:192 * 1024 ** 2, maxFileBytes:160 * 1024 ** 2});
const input = await openResource(index, 'data');
try {
  extractSync(input, 'stage', {sha256:input.info.sha256, maxEntries:5000});
} finally {
  await input.close();
}
```

应用和索引必须先经独立验证。只借用当前 Runtime 打开的真实 M7 读取器，拒绝伪造、已关闭或正忙的句柄。借用期间拒绝并发读取。归档接口不关闭调用者的文件。预校验和解析均通过同一已打开的文件，按 M7 校验窗口读入，每次向解析器复制至多 32 KiB，无整包缓冲和第二份临时归档。外层 `assets.qap` 可用 ZIP64，内层 Installer 仍拒绝通用 ZIP64，包括仅有 ZIP64 扩展字段的小文件。

```sh
python3 -B scripts/qjb_preview.py build --installer --large-archives --check-builtins -o out/large
python3 -B scripts/installer_large.py out/installer/qaplet-one.com out/installer/builtin-factory.com
python3 -B scripts/installer_large.py out/large/qaplet-one.com out/large/builtin-factory.com --large
```

## 按实际目标检查和解包

在 Linux 私有目录中解包带有相对链接或仅大小写不同的路径时，显式选用 `policy:'target'`。支持的格式、路径字符、上限、权限、信号和事务要求沿用上述规则。原有 Installer 调用保持便携模式。

```js
import { inspectSync, extractSync } from 'qaplet:archive';

const file = 'payload.tar.gz', destination = 'stage/payload';
const opts = {policy:'target', allowSymlinks:true, sha256:process.argv[2]};
const plan = inspectSync(file, {...opts, destination});
const installed = extractSync(file, destination, opts);
console.log(plan.caseSensitive, installed.files, installed.links);
```

两次调用都要求可信摘要和尚不存在的目标目录，父目录须已存在且不能经由符号链接。调用者独占并保持输入和父目录稳定。检查会短暂创建目标目录，结束时删除，不写归档内容。普通便携检查无需目标。两次调用分别探测和校验，检查成功不保证之后的磁盘空间、链接权限或输入保持不变。

Linux 在新目录的打开句柄下独占创建两个仅大小写不同的探针，核对设备号和不同的 inode 后删除。只有确认可以并存时，报告才返回 `caseSensitive:true`，路径及隐式父目录才按原拼写区分。第二次独占创建报告已有同名文件时，继续拒绝大小写冲突，其他探测错误中止操作。Windows 始终保留大小写折叠检查，在目标模式下检查与解包均拒绝符号链接。

Linux 目标模式仍须另传 `allowSymlinks:true`。链接内容最长 768 字节、最多 32 个路径分量，允许相对的 `.` 和 `..`。先在完整归档目录树内逐段解析链接，再按解析后的位置处理下一个分量。每条链最多展开 32 次，最终对象须在树内且拼写精确。绝对路径、越界、悬空、循环及通过链接写入子项均拒绝。只对链接目标启用这项规则，归档条目名称仍拒绝 `.`、`..`。所有目录和文件按根句柄逐段创建，不跟随已存在的链接。校验摘要及链接图后才创建链接，成功返回前按父目录在前的顺序复核目标节点类型。

### 读取归档限额诊断

在 CLI、编译应用和嵌入同一 Installer 模块的宿主中，捕获 JavaScript 异常即可读取 `ArchiveLimitError`（见 `types/installer/qaplet-archive.d.ts`）。公开 C ABI 不变。不要解析消息字符串。应用应按来源和可用资源预先核定预算，不能根据报错自动扩大额度或重试。

```js
import {inspectSync} from 'qaplet:archive';

export function inspect(file, sha256) {
  try {
    return inspectSync(file, {sha256});
  } catch (error) {
    if (error.code === 'ERR_ARCHIVE_LIMIT') {
      const {reason, entry, entryIndex, format, limitName, limit, actual, measurement} = error;
      console.error(JSON.stringify({reason, entry, entryIndex, format, limitName, limit, actual, measurement}));
    }
    throw error;
  }
}
```

`reason` 区分原因，`limitName` 标识实际生效的限制，`limit` 为上限，`actual` 为首次触发时的测量值。未知字段为 `null`。原生整数超过 `Number.MAX_SAFE_INTEGER` 时用十进制字符串。`entryIndex` 是从 1 开始的归档条目序号，不计隐式父目录。`format` 表示检测的读取路径（`tar`、`tar.gz`、`tar.xz` 或 `zip`），超输入限额时尚未读取格式。ZIP 目录预检可先于逐项回调拒绝。一个条目超出多项限制时只报告最先触发的一项。

| `reason` | `measurement` 与含义 |
|---|---|
| `MAX_INPUT_BYTES` | `inputBytes` 为输入文件或受管资源长度 |
| `MAX_FILE_BYTES` | `declaredBytes` 为当前文件声明值 |
| `MAX_DECODED_BYTES` | `declaredTotal` 为已完成文件内容加当前声明，`decodedBytes` 为实际读取到的 TAR 字节，含头和填充。压缩流可在上限后探测一个字节 |
| `MAX_BYTES` | `declaredTotal` 为操作的文件内容累计声明值 |
| `MAX_ENTRIES`、`MAX_NODES` | `entries` 为归档记录数或 ZIP 目录声明数，`nodes` 为包含隐式目录的路径节点数 |
| `MAX_DEPTH`、`MAX_PATH_BYTES` | `depth` 为路径分量数，`pathBytes` 为条目路径字节数，固定上限 768。ZIP 目录超长名称也按该限额报告 |
| `MAX_XZ_MEMORY` | `xzMemoryBytes` 为 XZ 解码器报告的所需内存 |
| `MAX_SYMLINK_COMPONENTS`、`MAX_SYMLINK_EXPANSIONS` | `symlinkComponents` 为目标分量数，`symlinkExpansions` 为解析次数，各固定上限 32。操作深度更小时先触发 `MAX_DEPTH`，仍计 `symlinkComponents` |
| `INVALID_LIMIT` | `requestedLimit` 为请求的配置值，非安全整数记为 `null` |
| `CONFIG_SEALED`、`CONFIGURING` | 实例已封存或正在配置 |
| `DESCRIPTOR_LIMIT`、`DESTINATION_LIMIT`、`ALLOCATION_FAILED` | 分别为描述符、目标资源或归档内存分配失败，无法归因的数值记为 `null` |

`maxPathBytes`、`maxSymlinkComponents`、`maxSymlinkExpansions` 只用于诊断，不能配置。提高字节预算不会改变重复条目、路径、摘要或链接策略。即使文件内容不同，同一路径出现两次仍然拒绝。

解包策略错误在 `error.code` 提供稳定分类，`error.entry` 给出失败条目名，尚未取得名称时为 `null`。过长名称最多报告前 768 字节。回调抛出的异常和宿主文件系统错误保留自身语义。下表列出常见分类。

| 错误码 | 原因 |
|---|---|
| `ERR_ARCHIVE_CASE_CONFLICT`、`ERR_ARCHIVE_CONFLICT` | 大小写折叠冲突、重复条目或父子类型冲突 |
| `ERR_ARCHIVE_PATH`、`ERR_ARCHIVE_ENTRY` | 不安全的条目名或不支持的类型 |
| `ERR_ARCHIVE_LINK_POLICY`、`ERR_ARCHIVE_LINK_TARGET` | 策略禁用链接或目标格式不安全 |
| `ERR_ARCHIVE_LINK_ESCAPE`、`ERR_ARCHIVE_LINK_MISSING`、`ERR_ARCHIVE_LINK_CYCLE` | 链接越界、目标缺失或拼写不符、循环 |
| `ERR_ARCHIVE_DIGEST`、`ERR_ARCHIVE_LIMIT`、`ABORT_ERR` | 摘要错误、超限、取消 |
| `ERR_ARCHIVE_DESTINATION`、`ERR_ARCHIVE_PROBE`、`ERR_ARCHIVE_OUTPUT` | 目标目录异常、探测失败、创建或复核输出失败 |

内嵌 JS 负责路径树和链接解析。私有 `walk` 在原有读取器中复用临时文件句柄计量和清理，直接在实际输出句柄上做探测。每次只占用一个额外描述符，先关闭再删除探针。没有新增公开原生接口、SDK ABI 或外部解包工具。回滚实现时同步还原读取器、工厂 JS、生成器与生成头文件。
