# M3 第 35 票信号路由验证

Ubuntu 22.04 WSL x86_64 从固定提交 `e663edcdbebfbb4c67247aed414380915950b6e3`
供应，合成了第 31、32、33、36 票。随后并入已接收的集成头 `f2443af`，得到
`152b3e56c38759680888de2d69d40ebdf08bcc81`，两者源码树均为
`74d0a0837a5a756537a0f0ba9f0a4b1f08eb4e15`。Node 入口保留第 36 票的临时 stdio
flags 掩码。其后合入仅含跟踪文档的集成头 `5d3944a`，产品、SDK 配方与验证入口字节相同。
WSL 使用已建立的 Ubuntu Git 验证工作树，主仓库物理 `.cache/`
提供编译输入。`scripts/dev.py build-sdk --source-ref` 工作流及 116 条 SDK 命令通过。
此供应和信号消费者无需 npm 输入。

原件基目录为 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。
固定供应位于 `35-sdk-e663edc/`，消费原件位于 `35-signal-acceptance-e663edc/`。
`35-targeted-signal-comparison/` 保留红测、预检、命令脚本、旧 CLI Console 启动器及
独立受控对照。方向性补验覆盖 Linux 和原生 Windows x86_64，其他原生宿主、实际
64 KiB 和耐久门禁仍为未运行。

| 供应对象 | SHA-256 |
| --- | --- |
| `workflow.json` | `025169b5476a56dbaeef053d6b43be7f289fbcba4f127fca7a6416358e549994` |
| `sdk-build.json` | `b360de65a191c420bf2e3f73093b6df3b6f354793b04d501313bacae830015c9` |
| SDK 配方，1191 个文件 | `7f2ece79729b8756151417fde519f9cdbdd750179606f0c6f1d7427803f1ed06` |
| SDK 聚合 | `cab65802a2f3fac4990c07896a12ea5f5e0a8afa7baeefb46fa3f74b6343afdd` |
| `artifacts/qaplet.com` | `458141f967c1b6909ece2e4587f4e64abc18377169445e0917b7a883303e49ee` |
| `artifacts/qaplet-sdk.zip` | `f36fb866bf10d1e49860a89d3cc6e20ea12673a539b32cd13ff639a294fba100` |
| `artifacts/sdk/lib/libqaplet.a` | `1eff0495e488cbbf163abc268676606d089a4c0355f79b21dd87b9031020b419` |

## CLI 和固定 Oracle

红测使用已接收的 `f0f7376` 制品，实际 `SIGINT` 在 READY 后送给受控 PTY 子进程，
终端完整恢复，进程返回 1 和 `EXECUTION_STOPPED`，信号监听未执行。
原件为 `35-targeted-signal-comparison/signal-red/listen.json` 及对应终端记录。

固定 Node v24.21.0 与 Qaplet 使用同一原始 `process-signals.mjs` 字节
`bd3a0eff5304167faec54957278bab1c4c68edd8fac031c31a5d47f88acec697`。
Node flags 为 `--require-module --no-addons --unhandled-rejections=throw`。
Linux Node SHA-256 为 `7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c`，
Windows 为 `ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32`。

- Linux 两端各通过七项。向独立控制 PTY 内的实际产品 PID 投递两种信号。处理器收到
  名称和信号数，监听无需保活。`once` 移除后，下次 SIGINT 取得默认信号退出 `-2`。
  默认 SIGTERM 为 `-15`。两条默认路由及 `once` 结尾核对退出钩子副作用缺失。
  raw `0x03` 从 PTY master 写入，在实际信号回调前作为字节交付。Qaplet 默认 raw
  终止后读回完整 termios 和共享 flags，借用端点仍可使用。原件为
  `linux-signal-*.json`、`oracle-linux-signal-*.json` 及对应 `.terminal.log`。
- Windows 同一 Qaplet APE 通过六项。其中实际 `GenerateConsoleCtrlEvent(CTRL_C_EVENT, 0)`
  每次都核对私有 Console 仅有启动器和目标进程。raw 用 `WriteConsoleInputW` 先送入
  一个 `0x03` 键盘记录，再发送真实 OS Ctrl+C。正常信号派发及无保活应用退出为 0。
  默认与 `once` 后的 OS 状态为 `0xC000013A`，未执行 `beforeExit`、`exit`。
  stdin 为实际 Console，stdout 和 stderr 分别重定向到文件。默认 raw 终结从
  `[504,65001,65001]` 恢复到进入进程前的 `[503,936,936]`，记录输入模式与两种代码页。
  原件为 `windows-*/report.json` 和目录中的 stdout、stderr、退出钩子原件。
- Windows 固定 Node 在相同六项中均得到预期信号身份、顺序、进程状态和钩子结果。
  默认 raw 的终端读回保持在 `[520,936,936]`，相同的恢复检查保留为 fail。
  对照原件为 `oracle-windows-default-raw/report.json`。Windows SIGTERM 由 SDK 显式
  注入测试验证，Windows Console 的实际 OS 投递范围为 SIGINT。
- 固定 PE 的 `windows_interrupt` 反汇编通过 MS ABI 入口检查，原件
  `windows-handler.disasm`，SHA-256 `0e33c0a0a6051960df9b45ef100f04951a5f2427f9af53f3309daadf79556443`。
- 旧 CLI 模式以同一封装产品另走协作 stop。Linux 八项、Windows 四项通过，覆盖等待、
  执行及实际输出压力。`legacy-linux.json` 为
  `670c92512240f97870f5d7f23c130ac84466598f99cfda4f18c7d23e9f823244`，
  `legacy-windows.json` 为 `001d8d7ccef2ef549974ad4ec8973d2477b0cca80511d5079bfe4430dcea5bca`。

## 包外 C 宿主

`scripts/sdk.py node-signals-consume` 在 Ubuntu 将密封 ZIP 解到仓库外，仅使用公开头、静态
归档及包内用例，构建普通、受控 `send` 故障两份独立 APE。原生 Windows 通过
`scripts/sdk_node_signals.py --build-report` 核对两份制品及 JS fixture 的大小和摘要后复跑。
Linux 和 Windows 的两项报告均通过。

- 普通用例让两槽业务队列达到 `QUEUE_FULL`，向第一个 Runtime 显式发布 SIGINT 和普通
  工作线程的 SIGTERM。相同待派发 SIGINT 合并，两个身份都由 owner 交付，业务 FIFO 与
  第二个 Runtime 的独立性得到验证。未知信号和旧 Runtime 返回 `UNSUPPORTED`。
  宿主自己登记的 SIGINT/SIGTERM 处理器仍接收同进程自投。
- 第二个 Runtime 在满队列下接受无监听的 SIGTERM，应用码 143，应用原因 SIGTERM，
  核心首因与清理错误均为 0，未调用退出钩子。另一条路径在 owner 领取前接受 stop，
  核心首因保持 `EXECUTION_STOPPED`，无周边业务或信号回调。
- HostNotify 重入返回 `BUSY`。已接受的工作线程通知挂起时，owner close 成功，destroy
  返回 `BUSY`。释放通知并 join 后，可证明 quiesce、原生句柄归零和 destroy。动态能力
  查询覆盖 Node 开放、已关闭以及旧 Runtime 的显式注入能力。
- 受控 `send` 拒绝单独执行并标注。信号发布仍返回 OK，后续 stop 保留第一核心原因
  `CONTROL_FAILURE`、错误域 `ERRNO` 和 `EIO`。没有迟到回调，最终原生清理完成。

| 消费对象 | SHA-256 |
| --- | --- |
| `sdk-linux.json` | `ee42f7d20eb7d2e6af0f5b92d9951e775af86d63f0729b52b38c1400cc45778f` |
| `sdk-windows.json` | `7bc38257a762f76e90b177ce9f69621c8daf5ec54bd07edb7299a343ca23d480` |
| `sdk-host/qaplet-node-signals.com` | `1b8e9ded57c9602443c6a1937d2086a65454272d4872c068c88d1c0a3316b1b7` |
| `sdk-host/qaplet-node-signals-wake-fault.com` | `eeb677d8518d375803eadd7f801bdd10098c12512c7e30c41070cd3c9efc3772` |
| `sdk-host/node-signals-sdk.mjs` | `01a3aac301edb9d8e430c7c2c052d2d8c69bcfb9e6fa96e2518d904d9a684184` |

能力生成、嵌入的 process 源检查、仓库预检与 12 项能力合同均通过。
