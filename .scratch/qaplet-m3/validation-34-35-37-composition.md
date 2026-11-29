# M3 第 34 票续审修复及第 34、35、37 票冻结合成

第 34 票独立修复为 `11a6604051a3af6ad4996e7b94a97869daca8415`。合成源码
`2ebdb4f7425dd03e45048b5ad9970a622a2a0e4c` 包含集成头 `2cf71a1`、第 35 票交接
`6daee2b` 与第 37 票交接 `19a5bcb`。共享 Linux PTY 入口保留独立的 readline
和实际信号观察。EventEmitter 的 listener admission 与 owner 信号监听查询都保留。
能力和嵌入的源文件按 LF 生成，实际冻结快照通过仓库预检。

原件基目录为 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。
[第 34 票初次固定供应](validation-34-readline.md)、
[第 35 票固定供应](validation-35-review-repair.md)及
[第 37 票运行时与声明原件](validation-37-execfile.md)各保留自己的源码和证据范围。

## 第 34 票独立复现及修复

续审公开复现脚本和旧输出位于主工作区 `out/qaplet-m3/frontier-next-tracers/34-*`。
使用前一份冻结 `c154ee7` 归档定向重链接的证据位于 `34-overlay-review/` 和
`34-overlay-review-hosts/`。该重链接与下文的冻结合成属于不同制品。

- 独立 `emitKeypressEvents` 注册在实际 end 或 close 前可重新启用。无 keypress
  消费者时释放 data 监听、解码内容、escape timer 和本次启动的输入流动责任。
  `newListener(data)` 内的重入注册若成功，其 data 监听随之保留，即使外层注册被拒。
- Writable 输出队列达到硬限时，单行和批量写入都保留原草稿、光标及暂停状态。
  终端整批重绘先作为一次写入接受，再提交草稿及历史并按序交付已经接受的事件。
  重入代码编辑已提交的尾行，原批次不会用重入后的草稿重新执行额度校验。
- 公开 `line` 写入与编辑共享 UTF-8 单行额度。合法赋值仍可提交，超过额度的值
  在赋值处拒绝，history 关闭也不能绕过。
- 失败的 Interface 构造保留借用 stdin 已有 raw 状态。真实 Linux PTY 和 Windows
  Console 在包外宿主中验证原状态、拒绝时 raw 保留和最终完整恢复。
- 原版固定 Node 和旧 Qaplet 对夹在未完成 CSI 中的 Ctrl+C 返回相同未知键。
  保留此行为。普通 raw Ctrl+C 和实际 OS 信号各有独立验收。

定向对照的 CLI APE 为
`ea2c64539cb9df2a9b6345d8b7666fc21236402a0f572da87558b22996472783`。
包外宿主在真 PTY 验证七条路由，在 Windows Console 验证八条路由，
包括失败构造回滚及 Console 分记录 bracketed paste。
低额度 readline、固定 Node readline 五项、EventEmitter 十二项和 Stream
composition 三项通过。受控 native helper 等待、恢复失败及物理退役保留
[第 32 票独立证据](validation-32-node-tty.md)，与普通交互复验分别使用。

## 冻结合成供应与 CLI 同字节回放

Ubuntu 22.04 x86_64、实际 4 KiB 页，在已建立的验证工作树运行
`python3 scripts/dev.py build-sdk --source-ref 2ebdb4f7425dd03e45048b5ad9970a622a2a0e4c --output-dir out/34-35-37-sdk-2ebdb4f`。
116 条 SDK 命令及主工作区物理 `.cache/` 输入的前后核验通过。
本次配方包含 1197 个文件。以下路径相对于 `34-35-37-sdk-2ebdb4f/`。

| 对象或报告 | SHA-256 |
| --- | --- |
| `workflow.json` | `217eb543e2420bbab1c2ad7a5cb694ae50e8b2a23e23b33739aafa32f2de749d` |
| `sdk-build.json` | `a9b489a10ea6f36de4c5b4b1814b2ca32f8f56a263797916c2eb8b2d5a30fc0c` |
| SDK 配方 | `101332718e16cfd0209163ca76f925bd79ff7ebe616a53a9e1aff1b6f80a4b93` |
| SDK 聚合 | `93e337f2e7171438d68facf802b7072c4136991dd3d75d6d3f45e04a908e69b8` |
| `artifacts/qaplet-sdk.zip` | `7079fddc70b0405626520f40453193e846644a23964f396ac96a004bfd8aebf2` |
| `artifacts/qaplet.com` | `81ece87c8b533228a9511fde128974e43639fb9fd735dccc4caea685105ba417` |
| `composition-preflight.json` | `9e3e6456dee281a6cf15e88fd4b06c4b841ce7473ca2feb21b74c69c1a322467` |
| `signals-35-composed-linux/report.json` | `0b0735fe79a9b4dcecc078035abd158b71b5373ca6e66619b1b967258f293692` |
| `readline-34-validation/readline-pty-product/report.json` | `e19419c6cb521207f438973507a6793e01fd8d45256e0c996504ddbdaf1ee86e` |
| `readline-34-validation/readline-pty-oracle/report.json` | `ac2321e05eee6c2f26a827bf1631ce2df3526051331d4eb6a480c18b79f903be` |
| `readline-34-windows/console-bytes/report.json` | `aca2ba896081408dcca1e5ef3af756eac055ae1625cb3731b49bcb5a1696bbaf` |
| `readline-34-windows/console-scalars/report.json` | `91bae2b93b8ae81f153ec97e2ba25f2c4c431b1c145c840df4c1681187fd472e` |
| `readline-34-windows/oracle-windows.json` | `025e247e8aed103a181b83400b66284f2bde25e1a99d7b83735759aa03ca6027` |

同字节 CLI 通过 Linux 控制 PTY 和实际 Windows Console 的 readline 编辑，
其中 Windows 分别按字节和按 scalar 传输。两端从 80×24 调到 100×33，
读回完整模式、借用状态和正常进程退出。Windows 另核对三路 mode 和两种代码页。
固定 Node v24.21.0 的终端兼容子集和 Windows 五项公开 readline 差分通过，
其中明确包括独立 keypress 重新启用。ConPTY 传输作用与分记录 paste 保持区别。
Ubuntu 的固定 Oracle 对同一 CLI 通过五项 readline、十二项 EventEmitter
和三项 Stream composition。每个差分保存固定版本、flags、输入和原始结果。

第 35 票九条 Linux 真 PTY 路由也在这份相同 CLI 上通过，包含纯 raw 字节，
真实 SIGINT/SIGTERM，忙时默认结束与监听交付，默认／once 终结和完整恢复。
汇总下的每条记录保留各自的实际进程投递、模式和日志。

## 第 34 票包外同字节重放

Ubuntu 从本次 ZIP 提取公开头、C 源码和静态库，在源码树外构建两个消费者。
readline profile 八项通过，含本次低额度、重入和重绘拒绝回归。
TTY profile 通过第 32 票八条旧 PTY 路由及第 34 票七条新 PTY 路由。
Windows 校对同一 Ubuntu APE 和 fixture 字节后通过五项 readline 验证及八条真实
Console 路由。Windows 的 flow 路径使用已验普通文件输入。真实 Console 分记录
paste 和借用 raw 构造失败回滚均重新执行，完整模式及代码页在物理清理后恢复。

| 包外消费者对象 | SHA-256 |
| --- | --- |
| `readline-34-validation/node-readline-consume/report.json` | `3c144fd0d0ff73a9c30180002c7afc96ac136c02b2405d173753f46c4f287c7b` |
| 包外 readline APE | `9be5f3b3a8dcead71806a920468ac1b60ce51f8c7a8cee0db7a376bb96a49876` |
| `readline-34-validation/node-tty-consume/report.json` | `15ff69bf9364b025723495e4915b8e6384444c5e9712bcb6605727e335c68bbf` |
| 包外终端 APE | `b97cbda27975e6ae7b37ba16a4f7acc5ea83d84067514a35f89548d108f49e49` |
| `readline-34-windows-file-replay/sdk-consumer.json` | `1adc7456a8ffdf27a8061522cbabdfdbaf1ad5df84f47cabfd74b5a81463949a` |
| `readline-34-windows-file-replay/console-sdk.json` | `46a1c3a47bb7708319c6afd4329309124397ea3823d32239871cdaefd6881153` |

macOS、原生 ARM64、实际 64 KiB 页及耐久门禁仍在后续范围。
