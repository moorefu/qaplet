# 安装器可选静态库

仅供显式选择安装器的 Ubuntu 构建使用。入口为 [installer_deps.py](../../scripts/installer_deps.py)，独立的[依赖锁](../../toolchains/installer-deps.lock.json)固定两个原件、Cosmocc 清单和四个输出库。默认输入锁、宿主和 SDK 构建入口不变。

## 离线准备

Ubuntu x86_64 使用 Python 3.10 和仓库已验证的 Cosmocc 5.1.0。主仓库缓存须预先具备下列内容，脚本不下载、不依赖旧实验目录、CMake、Ninja 或系统压缩库。

- `sources/libarchive-3.8.11/libarchive-3.8.11.tar.gz`
- `sources/xz-5.8.5/xz-5.8.5.tar.gz`
- `toolchains/cosmocc` 下的锁定原件、解包树和可验证的原生工具视图，沿用 [现有验证与派生](../../scripts/build_ape.py)。快照可把 `sources` 和 `toolchains/cosmocc` 分别链接到主缓存。

在仓库根目录执行。下例用独立网络命名空间验证断网构建，要求 Ubuntu 允许非特权用户命名空间。每次使用新输出路径。

```sh
set -eu
cache="$(git rev-parse --path-format=absolute --git-common-dir)/../.cache"
p="$PWD/out/installer-first"
q="$PWD/out/installer-second"
unshare -Urn python3 -B scripts/installer_deps.py --cache "$cache" --output "$p" --jobs 8
unshare -Urn python3 -B scripts/installer_deps.py --cache "$cache" --output "$q" --jobs 3
cmp "$p/manifest.json" "$q/manifest.json"
diff -r "$p/include" "$q/include"
diff -r "$p/lib" "$q/lib"
```

在 `scripts/` 下的 Python 构建入口可显式调用 `installer_deps.prepare(cache, output)`，两个参数为 `pathlib.Path`，返回清单字典。仅在成功返回后消费。失败保留日志，不能将残留目录当作命中。调试时可复用完整前缀，先对照锁和清单校验库与头文件。正式构建从锁定输入重建。

当前 libarchive 是安装器私有库。按 [qjb_preview.py](../../scripts/qjb_preview.py) 的安装器配方链接包含 `install_archive.c` 的运行库和这两个静态库。独立消费者只链接两个库会缺少 `qaplet_archive_*` 符号。更换配方时一并更新运行库和静态库，勿复用旧前缀。

保留同级的 `lib/.aarch64/libarchive.a` 和 `lib/.aarch64/liblzma.a`，Cosmocc 自动选择对应架构。无需另加 `-lz`。中间源码和对象只在一次性目录中生成。按固定顺序把相对路径编译的对象交给 `cosmoar rcsD`。日志包含环境与绝对路径，不计入可复现清单。

2026-12-18 在 WSL Ubuntu-22.04 x86_64、4 KiB 页上，按上述命令以 8 和 3 个并发任务分别断网构建，清单、17 个头文件和 4 个库逐字节相同。仅两份 libarchive 的锁定输出摘要改变。原件、工具链和两份 liblzma 的摘要不变。

- 配方 SHA-256 为 `7d86f3c3a425a196d58d7519f764ca0de71a8d06f870cbbc582477d0f282f226`。将脚本和可选锁各自的十六进制 SHA-256 按 `script`、`lock` 两个键放入字典，以 Python `json.dumps(inputs, sort_keys=True).encode()` 计算 SHA-256。可选锁间接绑定 Cosmocc 清单。
- `manifest.json` SHA-256 为 `fbd27cb3807c61cb3cab89a14f3b599b370f170d307b7b011d76645bb4fc95c1`。改版本、源文件、宏、工具链或编译选项时重新验证两次独立输出，并审查锁的变更。

| 当前配方 | x86_64 库字节 | AArch64 库字节 |
| --- | ---: | ---: |
| libarchive.a | 550886 | 599806 |
| liblzma.a | 285482 | 303442 |

## 归档遍历的内存边界

仅在编译 libarchive 子集时映射 `malloc`、`calloc`、`realloc`、`free`、`strdup`。私有 `zlib.h` 还映射 `inflateInit2` 和 `deflateInit2`，在初始化前设置流的 `zalloc` 和 `zfree`。构建脚本对两个架构分别执行 `nm -u`，要求七个私有符号齐全，并拒绝已知的直接分配和 zlib 初始化引用。映射不影响 liblzma、QuickJS、进程内其他代码或系统分配器。

[install_memory.inc](../../src/install_memory.inc) 在同步遍历所在的线程绑定 QuickJS 引擎。`install_memory_enter(r)` 返回 0 后才可创建 reader。同线程即使换 Runtime 也拒绝嵌套进入。成功进入后，在 `archive_read_free` 后调用一次 `install_memory_leave()`，创建失败时也须调用。返回非零时整次遍历失败。

每次遍历最多保留 **16 MiB** 的 libarchive 分配，含元数据、ZIP Deflate 的 zlib 状态与窗口、跟踪头和对齐余量。缩小请求保留原容量和计费。分配经 `js_malloc_rt`、`js_realloc_rt` 和 `js_free_rt` 进入所属引擎的堆账本，仍受 Runtime 堆上限约束。引擎分配器本身的开销、外层 gzip/XZ 解码器、进程 RSS 和输出总量另计。

上游部分字符串函数在内存不足时会调用 `__archive_errx` 退出进程。读取包装函数在单次库调用内捕获分配失败，停止访问不完整的解析器，离开时按独立链表释放残留块。文件、解码器和 JS 访问回调由外层遍历管理。若增加可能分配的入口，须同样保护该调用。该回收方式依赖当前只用回调供给数据、库内不持有外部句柄的约束。

Ubuntu x86_64 的 QuickJS 探针通过了同线程重入拒绝、双线程隔离、对齐与扩容、乘法溢出、满额拒绝、ZIP 读取中途分配失败后的清理和再次读取。独立检查原始 Deflate 流初始化使账本增加 9127 字节，结束后归零。ZIP、TAR、gzip 和 XZ 小样本读写通过。两个架构均检查了未定义符号，未在 ARM64 主机执行。

## 支持范围

- libarchive 3.8.11 显式注册 ZIP、TAR 和 gzip，支持内存写 ZIP、PAX 和 USTAR。编译时的私有 `zlib.h` 转引 Cosmopolitan 的 `third_party/zlib/zlib.h`。写格式注册表只保留所选格式和公共报错函数。没有磁盘解包器、外部程序过滤器、全格式注册或内置 XZ 过滤器。
- XZ Utils 5.8.5 仅编译单线程 liblzma，含 LZMA1、LZMA2 编解码及 CRC32、CRC64、SHA-256 校验。无 BCJ、Delta、多线程、lzip 或 MicroLZMA。公开头文件来自上游，所声明的完整上游功能不一定链接可用。
- TAR.XZ 由调用方以显式上限创建 `lzma_stream_decoder`，把解码后的 TAR 字节提供给 libarchive。需核实 XZ 到达 `LZMA_STREAM_END` 和输入尾部，即使 TAR 已先结束。解码器上限不覆盖归档元数据、ZIP 内部编解码器、进程 RSS 或输出总量。ZIP 解码对象中还有 PPMd，注册 ZIP 并不会自动限制为 STORE 和 Deflate。调用方另行控制方法、资源、路径和写入权限。

## 历史小样本实测（引入分配钩子前）

同一份 `-Os` Fat APE 在 Ubuntu 和 Windows x64 上运行。样本为一个 `a.txt`，内容为三个字节 `abc`。读探针用 `archive_read_open_memory` 核对 Deflate ZIP、TAR 和 gzip TAR 的格式、路径、长度、内容和 EOF，另以 liblzma 解码 XZ 再读 TAR。读写探针增加内存 ZIP、gzip TAR 和 PAX 经 XZ preset 0 编码的往返。两平台均通过。ELF 伴随文件确认 x86_64 和 AArch64 两种机器类型，未在 ARM64 主机执行。没有运行安装事务、产品或 SDK 验收。

| 程序 | APE 字节 | 相对空程序 | gzip -n -9 字节 | 每架构选入 libarchive / liblzma 对象数 |
| --- | ---: | ---: | ---: | ---: |
| 空程序 | 466459 | 0 | 206563 | 0 / 0 |
| 读 | 1227852 | 761393 | 619456 | 22 / 20 |
| 读写 | 1477742 | 1011283 | 741003 | 31 / 41 |

差值包含探针代码和随之链接的运行库，不能直接推算产品增量。Ubuntu `/usr/bin/time -f %M` 经 Bash 启动三者均记录 3072 KiB，样本过小，不能据此推断峰值预算。两平台对 1 MiB 字典报告 `lzma_memusage` 为 1114744 字节。16 MiB 限额拒绝 32 MiB 字典，返回 `LZMA_MEMLIMIT_ERROR`，需求为 33620600 字节，输出 0 字节。preset 0 的 `lzma_easy_encoder_memusage` 估算为 2855431 字节。

## 当前集成构建

[Installer 许可补充材料与 CycloneDX 清单](../third-party/installer/README.md) 记录单独构建的宿主和 CLI 在两个架构上选中的静态库成员。随包保留基线声明和这份补充材料。Cosmopolitan 预编译 zlib 的头文件和内嵌署名并不一致，来源按锁定资产和哈希标识。

影响 Installer 的 PR 在现有 Ubuntu 供件作业显式获取两份固定原件，随后离线构建启用 Installer 的工具。Linux 与 Windows x64 从同一供件校验摘要并执行 FS、压缩、归档、资源同步和 Bootstrap 入口测试。开发者本地构建仍需先准备缓存。Salt 原件与安装事务仅在独立环境验收。

## 历史探针的链接对象与许可

使用 `-Wl,-t,-t` 记录静态库选入成员，分别核对两个架构，并用 `nm` 查看两个 ELF 的保留符号。选入成员内部仍可被链接器按节裁剪。交付前需按最终程序重新核对对象、头文件和逐文件声明。

- 读路径选入 ZIP、TAR、gzip、entry、ACL、字符串、红黑树、PPMd8、cryptor 和 HMAC 等对象。读写增加 ZIP/PAX/USTAR、gzip 写入、随机数等。libarchive 原件的 `COPYING` 以 BSD 双条款为主，二进制分发材料应保留各文件版权、条款与免责声明，包括 `archive_rb.c` 和头文件的 NetBSD 声明。PPMd8 文件标注公共领域。未选入 compress 过滤器、BLAKE2 或构建工具。选入 cryptor/HMAC 对象不代表支持加密归档。
- liblzma 读路径含 stream、block、index hash、LZ、LZMA、LZMA2 及三种校验对象。写路径增加匹配器、编码器和价格表等。所选 C 文件均标有 0BSD，见 XZ 原件 `COPYING` 与 `COPYING.0BSD`。没有引入 XZ 命令、GNU getopt 或辅助脚本。
- 两架构均确认来自 Cosmopolitan 的 `_Cz_inflate`、`_Cz_crc32`、`_Cz_zlibVersion`，读写探针还保留 `_Cz_deflate`。运行时报告 zlib 1.2.11，沿用工具链及其第三方许可材料。以上只覆盖依赖实验，分发前仍须整理实际制品的声明。
