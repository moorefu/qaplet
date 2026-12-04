# M3 第 34 票终端编辑与 keypress 验证

可重放原件位于 C 盘临时验证工作树
`C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。
Linux 在 Ubuntu 22.04 x86_64 供应 APE 和 SDK。Windows x86_64 消费相同字节。
终端交互使用 80×24 起始尺寸和 `xterm-256color` 编辑轮廓。

## 行为与边界

- `createInterface` 支持 Clack 实际使用的无 output、`terminal: true`、
  `escapeCodeTimeout: 50`、`tabSize: 2` 和空 prompt。读取的第 02 票
  `@clack/core@1.5.1` 原归档 SHA-256 为
  `256c7ba43e14da5e3bc5e79870f7e95bcbd4eb7831f263fd11f5666b44d020dd`。
  本票重放公开 API。完整 npm 应用验证由第 41 票承担。
- 光标用 JavaScript 字符串索引。已验的交互轮廓覆盖方向键、Home/End、Backspace/Delete、
  行内和单词移动／删除、历史导航、回车、Tab 和 Ctrl+C。额外的两列 tab 对照读回
  `ESC[5G` 和光标索引 2。显示样式的证据限于实际终端轮廓。
- 低配置通过公开 SDK 分别限定单行、粘贴、history 项数／保留 UTF-8 字节及
  未完成 escape。直接 `write` 同步拒绝整次超限写入。流式错误走 Interface error
  或尚未结算的 Promise question。独立用例区分已完成行、普通 EOF、未完成 escape、
  未闭合粘贴、Ctrl+D 和 raw Ctrl+C。Ctrl+C 由键解码路径交付，实际 OS 信号由第 35 票验收。
- 受控输出失败保持原 `Error` 身份与 `EIO`，在 Interface close 前交付一次错误。
  输入的 data/keypress 和输出的 error/resize 监听均释放。原件位于
  `34-overlay-admission/terminal-output-error/`。
- 同一 Console 的 ConPTY 输入传输会转译 bracketed paste 帧。Windows 用实际
  `WriteConsoleInputW` 分记录验证帧及 payload，ConPTY 独立验证分块 Unicode、
  编辑后的屏幕行、Ctrl+C 与真实 resize。

## 定向失败与复核

- 第 32 票 Ubuntu seed 上的公开终端 fixture 退出 1，诊断是
  `Readline terminal mode is unsupported`。初版供应
  `34-sdk-c6e4627-v2/` 的冻结构建通过，属于修复前对照。
- 在真实 PTY 和 Console 上，Interface 打开后立即关闭曾恢复模式却无法自然结束。
  已排队的 Readable resume 回调在 pause 之后发起隐式读并重新引用 stdin。
  修复在排队的隐式读处检查 pause，保留显式读取。SDK 用相同的公开入口复核自然关闭。
- 第一个 keypress listener 只剩一个并发名额时，修复前的独立输入测试能够观察到
  被拒绝后遗留的 data listener 和流动状态。修复把附属 data listener
  纳入公开 listener 的有限 admission，开始读取延迟到公开注册提交后。
  修复后确认拒绝后保留已有监听、无 data 监听／流动改变，释放一个名额后重试成功。
  红色原件在 `34-overlay-a4dfb1c/admission-red.log`。

合并第 31/36 票归档后定向重链接 `node_events.o`、`node_readline.o` 与 `node_stream.o`。
该小型对照记录在 `34-overlay-admission/` 和 `34-overlay-admission-hosts/`。
低额度包外 C 合同通过。Linux 实际 PTY 六条路径与 Windows 实际 Console 七条路径
通过，涵盖正常、异常、显式 exit、stop、FAILED 和 Runtime close，以及 Windows
独立记录粘贴。终结模式读回发生在 native quiesce 后。固定 Node v24.21.0
差分通过五项 readline、十二项 EventEmitter 和三项 Stream composition。

| 定向对照对象 | SHA-256 |
| --- | --- |
| CLI APE | `c06ed751d012f51e92ce05d7a2e87dd79f753a46d2cd18708d9c33b10f6cb18b` |
| 包外 readline APE | `d9c4fc450b6dcbd49e21e0d7927a342bbb417b39d4605040362d617172c02283` |
| 包外终端 APE | `72b668b24a93f8b9a6de684f6bd74511625afb1a3f8f6ca19f22f72ecbb80ccf` |
| 终端 Linux 报告 | `6942169021bda96cdd081d828446f9b579b1e2b3aa58f67dfaeb13316d3ad633` |
| 终端 Windows 报告 | `217c777437bb863550260600779dab1582f814e5729253c7c3a5d365388c155d` |

## 冻结供应与同字节回放

最终产品源码为 `c154ee7618f66cc03e7bde4eac0849a04a9d084f`。从验证工作树运行
`python3 scripts/dev.py build-sdk --source-ref c154ee7618f66cc03e7bde4eac0849a04a9d084f --output-dir out/34-sdk-c154ee7`。
该次 Ubuntu 4 KiB 页供应执行了 116 条 SDK 命令，包含输入前后核验和可执行体审计。
SDK 配方记录 1190 个文件。以下路径相对于 `34-sdk-c154ee7/`。

| 对象或报告 | SHA-256 |
| --- | --- |
| `workflow.json` | `eb255529a9f27095adeb644dd9c48ac7a6baba315b4a0fcc7c6c75117822c31d` |
| `sdk-build.json` | `94f45bb06ff17d5617b4a34848ac0f3651fd846b022d5fd47b16faf2682c85d7` |
| SDK 配方 | `3d0fd4b20da175d3cadeeec59beb5b087581c6ac78322120bb33d3aac7e79acc` |
| SDK 聚合 | `0b4a65e0029d795ecb7d6b2fd505b1d8b81c17cf8b86e4bda6488d646c11a0e8` |
| `artifacts/qaplet-sdk.zip` | `3ac254f61d6f17f471301a4b4db10ab338b33a3d3e21225fd4fbde82055452a8` |
| `artifacts/qaplet.com` | `942e72868cf491aac48e468e5271594004a32220fc33dbbe572908895552d786` |
| `readline-34-validation/readline-pty-product/report.json` | `8a54503e49c07c1f1f95386b9443c728833a3d35e727be87208525596c7c740f` |
| `readline-34-validation/readline-pty-oracle/report.json` | `74741e761f290e75749345a1baa9ebdd9d0547ac39c042d939f804b4c31a88c8` |
| `readline-34-windows/console-bytes/report.json` | `65ed4495723870057094793394b923de1eda94c8f2bdfcc780c8e72cf9d675a3` |
| `readline-34-windows/console-scalars/report.json` | `83ce8b23e9bd625f0e35a04e08d5af3d587118c886782e8636067689bd46d146` |
| `readline-34-windows/console-oracle/report.json` | `8d7c97fc77ef9cdb3601a0687cea92256fcf9ebb0f6d0c5e7d9f4eb66c8d7a1e` |
| `readline-34-windows/oracle-windows.json` | `3781efb3a778e6d3ea99258cd60fe9cbb2e4837359a712041524434f5044c301` |

相同冻结 CLI 通过 Ubuntu 控制 PTY 与 Windows Console 输入传输和屏幕输出。
Windows 逐字节和按 scalar 分块均通过，实测 resize 到 100×33。
原生 launcher 读回 input/stdout/stderr 模式 `[503,15,15]`、代码页 `[437,1252]`，
活动 raw input mode 为 `504`。Ubuntu 读回完整 termios 和共享 flags，借用端点仍可写。
固定 Node v24.21.0 执行兼容部分及相同只读输入。Windows Node Oracle 的对照范围为编辑、Unicode、
raw Ctrl+C 和完整模式恢复。Linux 固定 Oracle 覆盖相同输入和实际 resize。

冻结 CLI 在两个宿主各通过五个 readline Oracle 用例，包括第 33 票相邻重定向与 question。
Ubuntu 对同一 CLI 另通过十二个 EventEmitter 和三个 Stream composition 用例。
用例、真实命令、报告和原始输出位于上述两个验证目录。
冻结源码通过 `readline-34-validation/preflight.json` 的仓库预检。
能力生成和 readline、EventEmitter、Stream 嵌入检查通过。

Ubuntu 从封装 ZIP 在源码树外编译两个 C 消费者。readline profile 通过八项，包含
低额度配置、监听事务、普通／取消／超限路径和第 33 票相邻用例。
终端 profile 通过两个用例，包含原第 32 票及第 34 票的六条真实 PTY 清理路径。
同一 C APE 和 fixture 文件在 Windows 重放，二者的摘要与 Ubuntu 供应报告一致。
Windows 通过五项 readline 用例及七条真实 Console 清理路径。原先使用匿名管道的
Windows 包外 flow 尝试在 SDK 初始化阶段被拒绝，原件为
`readline-34-windows/sdk-consumer.json`。确认第 33 票使用的普通文件输入后重放成功。

| 包外消费者对象 | SHA-256 |
| --- | --- |
| `readline-34-validation/node-readline-consume/report.json` | `30a1694a6b8d731ec7906c31e812b3b8ed5d658fd56c5955689255922c61642e` |
| 包外 readline C APE | `476449730cc7aea0894c3dfd70f35c1b54b6a32a2b27ea6a7cf1d8e66601a404` |
| `readline-34-validation/node-tty-consume/report.json` | `39d28346fa06e901dc2887600ddf4fcf3663f1dda432e55f0d44a7467230efc4` |
| 包外终端 C APE | `b62564380c4bd877816bb375c72c9b408499898a1062083f9ab18bcb6ec0555b` |
| `readline-34-windows-file-replay/sdk-consumer.json` | `bf5caf5ccfd20ab48c335233d2950a2bc44aae778ce7ceaba391cc5983c11ead` |
| `readline-34-windows-file-replay/console-sdk.json` | `cd8969be059159998b64b94c63dd1287cc053a5ff9ebddbd003a2d13ba5fe245` |

macOS、原生 ARM64、实际 64 KiB 页、耐久和组合发布证据由后续门禁汇总。
