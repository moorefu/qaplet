# M3 第 41 票真实 Clack 向导验证

2026-11-29 在 Ubuntu 22.04 WSL x86_64 和原生 Windows x64 实跑，两端实际页大小为 4096。
应用、终端驱动及 C 消费者源固定为 `64b67c502bd57f2c5ba950caa8d06bb99502bcd9`，领取基线为
`7b2de11522144bb45361059343adef4c98419457`。产品使用 Ubuntu 已冻结供应
`23fe2889f6ee42b1617dca7f9ad7b879b5c41562`。第 37 票接收头 `ae441b21b67c6c065fff78174a212f88a1a9dff0`
与本次冻结源码之间的差异限于 M3 跟踪和验收文档。

## 实际供应与输入

供应原件根为 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。
`37-40-sdk-23fe288/` 内的 `workflow.json` 和 `sdk-build.json` 保存冻结构建、116 条命令及输入复验。
`41-sdk-consumer-23fe288/consumer.json` 保存包外消费者的编译、链接、重打包和 PE 校验命令。
消费者仅从同一 ZIP 取公开头和两份静态库，在 Ubuntu 构建一次。两端核验并使用同一份 CLI 与消费者 APE。

| 对象 | SHA-256 |
| --- | --- |
| 冻结 `workflow.json` | `f5d3872e0dc42a85d98cac811295330f655b7a9c95933bd798787f53ee12b76f` |
| 冻结 `sdk-build.json` | `f8e2ed4eb073bf97e4001d284dc468d848651cbe265c8925cd69fb9c52aab1fe` |
| SDK 配方 | `10ec3f4d395048f6d85d8489551bb5216768782a069ae9a137011a10d4030682` |
| SDK 聚合 | `87dc84348848ba4139f21c7a4060622ae67cd54511ce340572f35382e0941efb` |
| `artifacts/qaplet-sdk.zip` | `5884d73176589bb0d648f3b9b724b0840f376fb9b7fb842fcfcbee2a2f9a7345` |
| `artifacts/qaplet.com` | `222f7f0b4bd663dd49f0ad2eda3628222ee713d46fc66becacfa20b0247145f5` |
| Linux `ape-x86_64.elf` | `bf65f331e87544761b8ed3a2c03a61c1b61072c8776b689a67b06f50eefd546f` |
| `41-sdk-consumer-23fe288/consumer.json` | `51a71c8d501de44fe211a4c40f73da6e899f886c056300cdcfc3954188c555d3` |
| 包外 `qaplet-clack.com` | `1b4321711f1921e9caefa0aad57ab87c932ff163ab8bf77fdbd47cbc11ce1acb` |
| `tests/native/sdk_node_clack.c` | `25e7b33367b1971d1a23d0e01e4248b636901bd3dec322b2e02323fe17f97642` |
| `tests/fixtures/node-clack/cli.mjs` | `a1ec617a02bef7c24a83a514983530c5c4425cf595fae423b2e8d4b8c2cfdf33` |
| `tests/fixtures/node-clack/entry.mjs` | `88f3362254831c422377838314939724281af7971ea598b6d8d60f925a7f1ed0` |
| `tests/fixtures/node-clack/sdk.mjs` | `b7e481be12d1b3ce2e290cf08605d62bea51a7f542bd6479fbe2e4a19cc83adb` |
| `tests/fixtures/node-clack/wizard.mjs` | `e86a3060cef491466178c4b98f12a8f09e95e6b2f5303c6bdef0950323448103` |

两个目标从主工作区 `.cache/npm-m3-02-reacquired` 离线核验和物化，完整 Clack 六节点保持原发布字节。
`npm-inputs.json` 和 `npm-inputs-replayed.json` 保留锁、registry metadata、SRI、归档、许可证和依赖闭包。
`clack.json` 保存应用和驱动哈希及原始 `node_modules` 前后相等的清单。CLI 通过公开
`run --compat=node` 加载同一个文件 fixture；固定 Oracle 为原版 Node `v24.21.0`，flags 为
`--require-module --no-addons --unhandled-rejections=throw`。两端实际探测均选中 `module-sync`。
验签回执为主工作区 `out/qaplet-m3/01-node-oracle-retained/acquire-pinned-signature.json`，SHA-256 为
`35913d813f2b0edd0ac6e36140038640fa82316e751936faaae01b2f4dba5643`。两端的 `oracle-profile/`、
`oracle-profile-capture/` 和 `clack.json` 保存各自的 archive、executable、profile 命令和原始输出。

## 公开差分与包外 SDK

以下报告以 `D:/Workspace/dairn/qaplet/.cache/worktrees/qaplet-m3-41/out/` 为基目录。

| 报告 | SHA-256 | 实际范围 |
| --- | --- | --- |
| `clack-verified-linux/clack.json` | `43c673013ff96c63c2d4d2c181790ba79b39b353623c6278b66686871141a244` | 8 个真 PTY 差分，9 个包外 SDK |
| `clack-verified-windows/clack.json` | `cc9d9cd4369b6f6725a84233e9145bb591a96f6722914ad958cbd3caa8bb0ca8` | 7 个真私有 Console 差分，9 个包外 SDK |

每个差分保留 `<case>/{oracle,cli}/report.json`、`terminal.log` 和驱动标准流，Windows 另保留
`console-frames.json`。包外路由在 `sdk/<case>/`。比较字段为原生退出值、逐项公开断言及配置摘要。
两端的应用静态检查覆盖 FS、path、util、process、readline、Stream/TTY 和 Clack 导出身份；实际
调用覆盖无 output 的 Interface、50 ms escape timeout、tabSize 2、校验重试、confirm/select、
spinner、暂存写入和最终 rename。成功配置 SHA-256 为
`da24a43e629c334f3e99a40dafbd67db59992f3cd86ce85cd4049358c8df2aa1`。分块中文、组合字符、emoji 与
bracketed paste 在真实终端进入同一路应用。终端检查显示组合后的 `中é🙂` 并另核验配置保留输入码点。

- `long-wait/` 的等待按 Oracle／CLI 顺序为 Linux `31.019508881`／`31.018399347` 秒和 Windows
  `31.0`／`31.0` 秒。Linux 以 `TIOCSWINSZ` 改变尺寸。Windows 改变实际 Console buffer 和 viewport
  并读回 100×33，再经 `WriteConsoleInputW` 向真正的 Console 队列交付 `WINDOW_BUFFER_SIZE_EVENT`。
  四条路由均观察应用 resize 回调及随后成功写入。
- `decline/`、`raw-ctrl-c/`、`sigint/`、`sigterm/`、`eof/` 及 `save-error/` 检查独立结果和最终配置缺失。
  Linux 实投 SIGINT/SIGTERM，Windows 私有 Console 用 `GenerateConsoleCtrlEvent(CTRL_C_EVENT)`
  实投 SIGINT。Windows OS SIGTERM 为 `not_run`；`sdk/host-signal/` 在两端用公开 `qaplet_post_signal`
  路由 SIGTERM。raw Ctrl+C 在 Linux 写入 PTY 字节，在 Windows 写入实际 Console 键记录。
- `eof/` 保留零字节普通 stdin 文件和真实终端 stdout/stderr。Clack 应用把输入 `end` 转成公开
  `AbortSignal`，两端均得到 `CLACK-CANCEL EOF`、无配置和正常回收。Windows CLI 读回三路 Console mode
  和两个代码页与进入前一致。Windows 包外 C 路由使用 APE 的 UTF-8／window-input 启动配置，并将相对配置
  参数交给应用 cwd 解析。该路由也核对模式、代码页和拥有的原生进程集合恢复。
- `sdk/{success,decline,raw-ctrl-c,eof,save-error,host-stop,host-close,host-signal,timer-limit}/` 均通过。
  C 验证公开应用终态、预期退出值、stop 首因、重复 close 和真正 quiesce 后的零资源；宿主 stop/close
  前核对输入实际处于 raw。`timer-limit` 用一个 timer 容量复现 `RangeError`／`ERR_QAPLET_LIMIT`，
  退出值为 1，最终文件缺失并且 spinner 的 timer 已回到基线。文件打开错误保留 `ENOENT`／`open`。

`sdk/success/terminal.log` 和 `sdk/host-signal/terminal.log` 中的开放实例基线为 listener `1/7`、
timer `0/0`，`sdk/eof/terminal.log` 为 listener `1/1`、timer `0/0`。应用返回即核对活跃 keypress、resize
和进程监听恢复。Clack spinner 的原始 `block` 调用 `emitKeypressEvents`，继承第 34 票的持久注册责任，
因此使用过 spinner 的开放实例可以保留借用输入的 `end` 观察。流关闭及引擎退役后，包外宿主核验聚合 listener、
timer、stream、native handle、I/O 与 helper thread 全部归零，证据尾部为 `CLACK-SDK-RETIRED`。

## 探索证据与覆盖范围

`41-clack-prefix/posix-pty-prefix.json` 保留 `c154ee7618f66cc03e7bde4eac0849a04a9d084f` 的早期真实
PTY 验证，同目录分别保存 Linux 与 Windows 原包静态导入探针。工作树 `out/clack-first/linux3-*` 及
`windows2-*`、`windows3-*` 是旧冻结 `2ebdb4f7425dd03e45048b5ad9970a622a2a0e4c` 的定向对照，包含
首次 Windows resize 缺少通知及随后实际 Console 复验。`out/clack-first/red-oracle-eof/` 保存原始
未接应用 EOF 处理器时固定 Node 的退出值 13 与 unsettled top-level await。最终覆盖以 `clack-verified-*`
为准。macOS、原生 ARM64、实际 64 KiB 与长期耐久保持 `not_run`。

## 独立续审后的同供应复验

续审修复的应用、驱动和包外 C 源固定为 `01a24ca270905a09f01b6c4999b0be72be892b1f`。
同一 `23fe288` SDK ZIP 和 CLI 字节供 Linux 和 Windows 使用。包外构建独立从活动锁选择的
`.cache/toolchains/cosmocc/` 核验归档、完整原树和派生视图，然后从原 ZIP 提取公开头和静态库。
消费时按 ZIP、产品提交、当前 C 源、消费者 APE 验证绑定。Linux 执行前另按活动锁验证实际 loader 字节。
供应根下的新消费者目录为 `41-review-final-consumer-23fe288/`；原始供应及上一版消费者报告仍可重放。

| 对象 | SHA-256 |
| --- | --- |
| 新 `consumer.json` | `76fc9134524e7976279c91d288687b78255a7d18f07e3d2c6f43e57838922a30` |
| 新包外 `qaplet-clack.com` | `e8ea5ea998543776884dc5331673862d4cb9a66d5ecf50664fd16e16be910f6f` |
| 新 `tests/native/sdk_node_clack.c` | `2bfa5bba10e3a4dc1b4b2bdc2c6134632c065b9ba739185448776685d5802a00` |
| 实际 `cosmocc` | `e6176e65392c4fcfa0467f09d7f1d8c94dd20d0291641ff70af174951c46b565` |
| 实际 Linux loader | `bf65f331e87544761b8ed3a2c03a61c1b61072c8776b689a67b06f50eefd546f` |
| 新 `entry.mjs` | `0c44a09f27d0af55e1d5ef186b9a3a085bb647024f0f07b54a2fb3939be8f72b` |
| 新 `sdk.mjs` | `0b83d6d84a096933a0fca732f504dbfe738f1851c50eec96fc326ef0e4b9e1a6` |
| 新 `wizard.mjs` | `5e21807030c7c286d99c85e8e42a8c9df8c08e1719cd05cb4b02ad3db37208c5` |
| `clack-review-final-linux/clack.json` | `0aedac2f2494c05e201dfc17d8fa3e8c24c3542b5baf2d1971a477448d3983c9` |
| `clack-review-final-windows/clack.json` | `9f2115064b2c14d23f2ee750d17227271ce944bc3c4ab2f5e4df2ab46e21c428` |

- Linux 9 个真实 PTY 差分及 12 个 C 路由通过；Windows 8 个适用的真实私有 Console 差分及 12 个 C 路由通过。
  两端各自的 `long-wait/` 保留实际等待，Oracle／CLI 分别为 Linux `31.000095133`／`31.002497900` 秒，
  Windows `31.015999999`／`31.015999999` 秒。Windows 的 OS SIGTERM 仍为 `not_run`。
- `escape/` 在两端实际输入独立 Escape。应用同时核对提示返回值的 `isCancel` 和与原包 `CANCEL_SYMBOL`
  的严格相等，确认没有最终配置。`decline/` 与 `raw-ctrl-c/` 各保留独立输入与结果。
- `save-error/{oracle,cli}/clack-error.json` 和 `sdk/save-error/clack-error.json` 保留原始类、字段存在性及值。
  两边均为 `Error`、`ENOENT`、`open` 和 `dest` 缺失。Linux 的 `errno` 为 `-2`，Windows 为 `-4058`。
  Windows 两个 CLI 路径各含实测 `D:` 绝对 case root（`oracle` 或 `cli`）和应用 PID。Windows C 的相对
  应用参数在实际 case cwd 下转换为绝对错误路径。原始 OS 子进程 PID 与应用 PID 分别保存；路径比较只
  规范化这两个已核对的 case root 和应用 PID 后缀，原始字段在报告中保留。
- `sdk/{host-exit,host-failed}/clack-sdk-raw.json` 记录 native raw mask 和在途 I/O。强退出在 Linux／Windows
  分别见 mask `2608`／`504`、在途 `1`／`1`，应用结果为强退出 `17`。若退出后执行纯 JS `finally` 的循环，
  该实例的总期限会触发失败。core FAILED 样例在 Linux／Windows 实测同样 raw mask、在途 `2`／`3`，
  真实总期限触发 `DEADLINE_EXCEEDED`。两条路由检查首因、close/quiesce、mode 恢复和资源归零。
- 终端脚本以同一 45 秒内层期限约束各阶段，给外层 Windows owned Job 保留清理时间。
  `clack-repair-held-windows/{held-ready,report.job}.json` 保存真实 raw Console 测试。5 秒监督期限届满时
  Job 已包含目标 `qaplet.com` 和另外三个活跃子进程；记录 `TerminateJobObject` 成功、最终活跃 `0`，
  结果仍为超时失败。`clack-repair-held-linux/report.json` 保存真实 PTY raw 后的超时和所属进程组回收，
  强杀路由保留未恢复的终端状态。普通 Windows 用例另有逐条 `report.job.json`。
- `clack-repair-empty-windows/clack.json` 中仅选不适用 SIGTERM 的回放为 `not_run`；成功子集在
  `clack-repair-probe-windows/clack.json` 中为 `partial`。`clack-repair-stale-windows/clack.json` 拒绝同 ZIP
  的旧 C 源，`clack-repair-missing-loader/clack.json` 拒绝所选缓存缺少 loader。各对照命令均返回非零。
