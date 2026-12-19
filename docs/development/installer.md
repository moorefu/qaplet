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

Windows 使用同字节的 CLI，命令前缀改为 `.\qaplet.com`。Linux 需要可用的本地 IPv4 回环。WSL 启用 Windows 互操作时可用 `bash ./qaplet.com`。在新建的本地私有目录中按[应用指南](../../examples/onedir-bootstrap/README.md)选择目标平台的离线包。试用包不含 Salt。QJB 限制沿用 16 MiB，安装原件始终放在应用外。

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

归档按内容选择标准 TAR、tar.gz、tar.xz 或单卷 ZIP STORE/Deflate 子集。ZIP 不支持描述符、加密、ZIP64 或归档注释。输入上限 128 MiB，解码总量 256 MiB，单文件 64 MiB。最多 12,000 个路径节点，深度 32，仅可移植 ASCII 名称。拒绝设备、硬链接、大小写冲突和重复文件。默认拒绝符号链接。显式 `allowSymlinks:true` 仅允许可解析的同目录单名称链接，Windows 禁止落盘链接。Linux 目录使用 0700，普通文件按是否可执行选用 0755 或 0644，并受 umask 影响。不会恢复属主、时间戳、ACL 或特殊权限。

解包要求可信来源的 SHA-256 小写十六进制值。传入摘要时，Native Reader 使用同一已打开的描述符分段预读完整原件，校验后再启动解码与条目回调。消费时再次核对摘要。预读增加一遍输入 I/O，不扩大整包内存限额。使用调用者独占的稳定输入，避免并发改写。不得将本地 inspect 结果当作来源证明。支持 `maxEntries`、`maxBytes`、`maxFileBytes` 下调限额。以同步 `onEntry({name,type,size,target,mode})` 观察或抛错拒绝，信号在条目边界检查。验证完成后才能发布。中断恢复、配置和版本切换由应用负责。串行化状态文件不能保证断电后全树持久性。
