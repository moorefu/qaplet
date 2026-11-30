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

## 审查修复与正反对照

代码提交 `9400f3e2ba99f8a71fb4eed7e4c02b4c4f14923b` 在查询 stdin 以外的标准输出句柄模式前，逐条检查 I/O 尚未确认的保留记录。Windows 确认对象不同的继承句柄可以继续交付诊断。已确认 I/O 返回但原生线程仍运行时，继续保留线程、事件和数据，允许同一文件对象的后续输出。首次确认 relay 保留后，后续管道输出一直使用单次逻辑输出的 250 毫秒窗口。relay 在最终回收重试中退出时，诊断单独反映该事实。实例创建开始前建立 Runtime 所有权边界，防止未发布给 relay 的 Runtime 所属 stdio 进入前置 CLI 输出路径。

在同一 Ubuntu 工具链和第五轮冻结 SDK 静态库上，将修复前后 CLI 分别与同一新 fixture 链接，然后在 Windows x86_64 build 22000 执行。冻结能力数据为 409421 字节，验证越过多个 65536 字节写块。该证据限定于当前 CLI 源码和冻结 SDK 的受控链接，不签发完整 SDK 或后续能力数据。

| 受控用例 | 修复前 | 修复后 |
| --- | --- | --- |
| 原 released / held | 两项通过 | 两项通过，0.113 秒和 5.011 秒 |
| 首 writer ready 保持不可用，stderr 使用独立管道 | 5.264 秒退出，stderr 为空 | 5.269 秒退出，保留 relay 和 Host writer 的两条诊断均交付 |
| 首 writer ready 保持不可用，两个标准流使用同一满管道的复制句柄 | 5.260 秒退出，管道只含预填数据 | 5.258 秒退出，管道只含预填数据，无后续 writer |
| 首 stdout 到期后释放 relay，诊断再次尝试同一满管道 | relay 确认 join 后请求无限等待，八秒外层监控终止 | 5.527 秒退出，确认首 writer 及 relay 的 join 和句柄回收。后续诊断等待仍限于 250 毫秒 |
| 多块能力输出，依次延迟 writer 入场 | 两块交付，首个到期后 stderr 为空 | 5.386 秒退出，已过期的延迟 writer 完成但未调用 WriteFile，独立 stderr 收到 relay 诊断 |
| 首 writer 发出完成事件后阻塞原生退出 | 5.011 秒退出，复制句柄上的诊断交付 | 5.009 秒退出，复制句柄上的诊断交付，无首 writer join、事件或线程句柄关闭、记录释放 |

迟退对照的 fixture 在首 writer 超时后提供有限的原生回收同步点，trace 保留产品实际请求的零等待额度。原始输出、回收事件顺序和制品摘要见[修复前 Windows 报告](E:/qaplet-m3-build-work-20261129/m3-44-windows-relay-egress-20261130/review-repairs-red-final/windows.json)及[修复后 Windows 报告](E:/qaplet-m3-build-work-20261129/m3-44-windows-relay-egress-20261130/review-repairs-green-final/windows.json)。编译与 PE 检查见[修复前链接报告](E:/qaplet-m3-build-work-20261129/m3-44-windows-relay-egress-20261130/review-repairs-red-final/ubuntu/relink.json)及[修复后链接报告](E:/qaplet-m3-build-work-20261129/m3-44-windows-relay-egress-20261130/review-repairs-green-final/ubuntu/relink.json)。
