# Windows relay 保留后的管道输出

## 交付和退役预算

前置 CLI 命令在 Windows 上确认 relay 未能退役后，可通过已有的 owned writer 向继承的同步管道尝试交付帮助文本和诊断。每次逻辑输出使用单调时钟计量的 250 毫秒交付窗口，ready 和写完成共用该窗口。等待独立的手动复位中断事件。同步模式查询在同一个 writer 上执行，避免 owner 在共享文件对象上等待 I/O。I/O 完成情况未知时保留记录并停止后续标准流查询，覆盖 stdout 和 stderr 为不同句柄而指向同一同步文件对象的情形。

原有累计五秒主动原生等待预算继续覆盖 SDK quiesce、relay 和中断后 Host 输出的物理退役。先使用原有预算等 relay，确认保留后才开始有限的普通字节交付。取消后的完成确认、原生线程退出和 join 继续使用剩余额度，耗尽时只查询当前状态。写完成事件只确认 I/O 已返回，原生线程仍未退出时保留线程、事件和数据。退出状态和诊断继续反映 native cleanup incomplete。

## 固定输入和结果

在 Ubuntu 22.04.5 x86_64 使用锁定的 cosmocc 和 APE helper 重新链接产品 `src/cli.c`、字节相同的原 `tests/native/sdk_cli_relay_retirement.c` 及第五轮 `de4170b` SDK 静态库。复核了实测 CLI 源码与提交 `12eeeae43377b8fd7e7426f025240d8a22efc4ca` 的字节身份。保留原有五个链接 wrap 和 PE 检查。Windows x86_64 build 22000 消费这些字节。该制品是当前 CLI 源码的受控 relay 测试链接，验证范围为该边界的公开 CLI 输出、退出状态及原生持有对照。完整 SDK／产品矩阵仍按相应供件身份验收。

| 输入或制品 | SHA-256 |
| --- | --- |
| `src/cli.c` | `64b37c5e1c6624509713351a1b809b37aae7063592e8b1b8270131951191b9d4` |
| 原 relay fixture | `3857f75bcdd0297570b7af7226bcef83983f581a833fa910c2ad9c0631cac24e` |
| `de4170b` SDK build ZIP | `52e3ef329d948e26e29fc27dbbec32eac21e4e91c186c4bb6e5c6630446b6868` |
| `de4170b` Windows CLI 验收 ZIP | `7ba69c2715128bf97c961d6af6e6edd2472a15f013a1f498b81d98a61186fee0` |
| 原 Windows relay fixture APE | `86dd75085ddb8f0eb9d75c0e2caf0167f66bd7cf91813d310145ce8ac7ce8916` |
| 重新链接的 relay fixture APE | `ccdddf6d89d0f962fe91d640a951e0cff85396dedb5535db9dc21ce80fb2951a` |

| Windows 对照 | 结果 |
| --- | --- |
| 第五轮原制品和未修改的 `m2_cli_relay.append_cases` | released 通过，held 退出 1 且两路为空，复现原失败 |
| 修复制品，普通同步 `subprocess.PIPE` | released 和 held 各五轮全部通过。两者 stdout 均为原 467 字节帮助文本。released 退出 0、stderr 为空，并确认 relay 物理退出、join 和句柄关闭。held 约 5.010 秒退出 1，stderr 含 `interrupt relay retained`，relay 等待 trace 为 4,999 毫秒，无 release、join 或句柄关闭 |
| 预填满 4,096 字节的真实 stdout 管道，退出后才读取 | 5.259 秒退出 1，stdout 只有预填内容，stderr 保留诊断，relay 保留证据成立 |
| 预填满 4,096 字节的真实管道，stdout/stderr 由两个指向同一文件对象的句柄继承 | 5.758 秒退出 1，管道只有预填内容，relay 保留证据成立 |

两项满管道控制均在八秒外层监控内自然退出。逐轮 stdout、stderr、原生 trace、脚本、工具链派生身份和命令保存在[Windows 报告](E:/qaplet-m3-build-work-20261129/m3-44-windows-relay-egress-20261130/windows.json)及[Ubuntu 链接报告](E:/qaplet-m3-build-work-20261129/m3-44-windows-relay-egress-20261130/ubuntu/relink.json)。
