# 第 43 票 Path/URL 堆预算和受控 GC 本地证据

Ubuntu WSL2 x64 和 Windows x64 使用同一对 Ubuntu 构建并审计的包外 C 镜像，各通过 `08-c-precheck-heap`、`08-c-heap` 和 `08-c-gc`。Linux 内核为 `6.6.87.2-microsoft-standard-WSL2`，通过锁定的 x64 ELF 加载器执行。Windows 内核为 `10.0.22000`，直接执行 PE。两端进程均为原生 x64，实测页大小为 4096 字节。读取器实现提交为 `4f9d7b8bb39f2bc5da4c849eaa8668f03b9f5af3`，树为 `c8168c48288cffab6de74607cb72c0e2bd276eb4`，基于 `fd4f4b18bb3ab88dd12a9b03b4fa1ccb290e6f69`。

SDK 来自之前固定的 Ubuntu 源码 `93dc8bf145eae88d0050cd2349c64a35b6b2777d`，树为 `a8dff433b68fbe4ab72a96a4ae7792d198f3f5a4`。本次复制并核对原供应，两个消费者在 `/tmp` 的独立目录编译、链接和审计，之后清理编译目录。原配方的 1,230 项输入与读取器检出相比，差异为 `scripts/sdk_guest.py` 和 `scripts/node_tty_pty.py`。源码、密封 ZIP、编译实际输入和保留副本逐字核对了公开头、两种架构的静态库、两个 C 编译单元与三个 JS 夹具。编译输入保留原供应身份，本次读取器提交没有另建 SDK。

| 固定输入或产物 | SHA-256 |
| --- | --- |
| Ubuntu SDK 配方 | `ad7a688f564edf2b1317067bf0abc2adef94dfe405e24b8ade52cbd09f803b5a` |
| SDK 成员集合 | `7cadd74b8db383a642de8de5d755e9208debd3d4ff9f635fdebcde26c768a4d5` |
| SDK ZIP | `d279dd0001957bf9125a9146ab39c47d4088c88fd8828de0921c1b1c331e0910` |
| 堆压力 APE，5,843,360 字节 | `4114857ef5ca097307875d20319a356de8364d93dbdf6aa3a2402f03f6b0f344` |
| GC APE，5,843,516 字节 | `c298261d847344c0cfdf84d4ab5da83adcf5e0eb32193c23ed7274dcdf90eaa5` |
| 两端原件 ZIP，92,410,767 字节 | `411173f19707698f27d689a8710ae989714d030d30249c6c1c792230dc0a8468` |

| 用例 | 实跑边界 | Ubuntu 引擎峰值（字节） | Windows 引擎峰值（字节） |
| --- | --- | ---: | ---: |
| `08-c-precheck-heap` | 在 12,582,912 字节引擎预算内，4,194,304 个 `é` 的路径预检可恢复，`RangeError.code` 为 `ERR_QAPLET_LIMIT`，短路径后续可用 | 12,007,322 | 12,015,338 |
| `08-c-heap` | 同一无包装镜像及预算，1,048,576 字符的 URL 查询触发实际引擎分配拒绝，公开状态为 `FAILED`，后续 stop 保留 `QAPLET_MEMORY_LIMIT` 首因，`unsafe` 回调未执行 | 12,460,561 | 12,460,545 |
| `08-c-gc` | `JS_NewRuntime2`／`JS_FreeRuntime` 只在 GC 镜像包装。在 67,108,864 字节预算内，受控回调在 warmup 及四轮持有与释放检查中强制 GC。URL、params 和 iterator 各自持有时，公开引擎计数超出 warmup 基线 65,536 字节，释放后回到该界限内 | 9,774,573 | 9,774,573 |

六项实跑均保留普通文件标准流。C 宿主在公开快照后核对重复 close、CLOSED 的引擎和模块退役、quiesce 后无操作或辅助线程，随后成功销毁。受控 GC 改用无包装镜像时，两端均得到公开 Host 错误 `code=7` 和 `gc=0`，标准输出为空。Ubuntu 原始进程退出码为 1，Windows 为 256。

从同一 ZIP 独立解包并严格回读，每次复核两端各三项。替换堆预算、把压力用例标为普通、把 GC 镜像换为无包装镜像，以及改写 GC 包装单元编译参数的归档副本均被拒绝。恢复副本后再次通过。旧 `path-url-c` 的五个普通用例仍以原 `25f5b28` 供件在两端各回读五项。两个 macOS 目标和 Linux ARM64 的新用例待实跑，真实 Windows 盘符／UNC 继续单独验收。第 43 票保持 `in_progress`，严格原生矩阵为 `incomplete`。

定向归档契约先在基线重现 3 项缺失，新增路线后 5 项 Path/URL Python 契约全部通过。Ubuntu 上的 212 项 M3 Python 契约全部通过。

[原件目录](F:/qaplet-m3-build-work-20261201/m3-path-url-heap-retirement-proof/) · [封存 ZIP](F:/qaplet-m3-build-work-20261201/m3-path-url-heap-retirement-proof/originals.zip) · [实际输入身份](F:/qaplet-m3-build-work-20261201/m3-path-url-heap-retirement-proof/source-and-payload-identity.json)
