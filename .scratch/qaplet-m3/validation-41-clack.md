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
