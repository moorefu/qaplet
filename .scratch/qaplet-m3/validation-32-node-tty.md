# M3 第 32 票终端实现与本地验证

源提交 `d8d765d55c709fc8dc5e178f384ec3aa4a09a00a` 基于已接收的
`f737f13`。Ubuntu 22.04 WSL x86_64 用 `scripts/dev.py build-sdk --source-ref`
构建，同一 CLI 和包外消费者 APE 另在真实 Windows x86_64 Console 中运行。
供应入口使用物理仓库的 `.cache/`。本票用例没有 npm 输入。

原件集中在
`C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。
供应原件为 `32-sdk-d8d765d/`，含 `workflow.json`、Git 快照读回、编译与 APE
原始日志、`sdk-build.json` 和 `artifacts/`。

| 对象 | SHA-256 |
| --- | --- |
| 供应收据 | `4a774c029abf3504b3e39fe4fae97f66d0ddc0dd6c29572e05012aa1652bce50` |
| SDK 配方 | `9f3c339a7d0a362d9eb3573fc1b4107fe6e5f8c0e184f1bd9a69e8d8a68404b6` |
| SDK 聚合 | `dfc62b30d22d5fbe419a7ac7516f32d6a68a869b90484ef52f58c06b0afdfac6` |
| SDK ZIP | `d885b625b8da6f4a464ba276f5f6657c280c81e15009ddf538ee7b860e043583` |
| CLI APE | `e343ad31cffcc3564730088e9b35201c11285bc4ec682ed62f307fa22aadb35f` |
| Host APE | `38c1df57b5efe6c3befb4e97a8436d4920321adc619384bd69af0e9fa2294714` |

## 普通终端用例

- `32-d8d765d-cli-linux/` 四项真控制 PTY 通过。标准流注册与原型关系、HWM 0 和
  通用 HWM、raw Ctrl+C、真实 `TIOCSWINSZ`、带编辑键的分块 Unicode、
  `'io'` 拒绝及关闭输入后仍能写输出，均通过公开 CLI。父进程读回完整 termios、
  共享状态 flags 和借用端点继续写入。终端从 80×24 起始，`TERM=xterm-256color`。
- 固定 Node v24.21.0 及锁定 flags 重放记录在 `32-d8d765d-oracle-linux/`。
  raw、Unicode、resize 均通过。参考用例显式关闭 raw。Windows 的独立 Win32
  控制台启动器实际接入标准句柄后，同一固定 Node 的 raw 与 Unicode 通过。
  静置 stdin 的 Windows resize 参考用例收到系统调整请求但没有发出事件，
  按 deadline 失败，原件保存在 `32-overlay-alt-release/oracle-win-resize/`。
- `32-d8d765d-consumers/node-linux.json` 记录从封装 SDK 在 Ubuntu 构建的
  包外 C 应用。Linux PTY 八条路径通过。Windows 核对同一个消费者和脚本的大小、
  SHA-256 后重放十条路径。两端读回 natural、应用异常、显式 exit、SDK stop、
  core FAILED、Runtime close、输入流 close 和限额路径。模式读回与实际借用、
  跨 Runtime 冲突、注册数超限的回滚、物理计费归零均通过。
- Windows 另通过真实 Console 的重复 VK_UP 和 UTF-16 surrogate 输入、ConPTY
  bytewise 和完整 scalar 分块、raw Ctrl+C 及 `ResizePseudoConsole`。
  屏幕记录保留 CJK、组合字符、emoji 原始 UTF-8。两种 Unicode 入口和 raw Ctrl+C
  分别执行。显示轮廓从 80×24 起始。

| 封装 SDK 消费验收 | SHA-256 |
| --- | --- |
| 包外 Node TTY APE | `82b41083eb3b27b6c3fda49cab6ae58468ddd3d1e1276770d49a9e9f4702fd00` |
| Linux Node TTY | `64a1c1f7417d2c4b7f7eaf4f2b00a03da974dba4eb8fe7423032f19f0152e8dd` |
| Windows Node TTY | `6e83d62a4053b75b098940aeb835e6aaee0c10dc4ea741342adf13814f626617` |
| Windows raw Ctrl+C | `a1157ff5e66c9c3df1d9d6993ab60d127ca11ac8b68eae3487c0c56fd74c34aa` |
| Windows ConPTY bytewise | `4b7516ec7b14a9570f817da3429d3adad8e41f32b1af7bdd30648b184fad200f` |
| Windows ConPTY scalar 分块 | `ec016e7b5e65794035ff9d0ae4aa98286af34664a60fee06d99e7086cec90974` |
| Linux M2 TTY 13/13 | `4e2b2abb7c19871e53061709fcc9f66294731e0cfb754e78cee8bc2aea2b4b1c` |
| Windows M2 TTY 20/20 | `c7500031483cc41094c5bc14a59c28121cceb67426fba5a7859b477c36da61de` |

## Windows CLI 启动器边界

由真实 Console 启动，正斜线参数在 CLI 路径准备阶段返回 code 14。使用
原生反斜线路径后，公开 CLI 三项均得到业务码 0 和预期的 Ctrl+C、Unicode 或
`100×33` resize 输出。启动器在每项结束时均读回原输入模式 503 变为 511。
同一 APE 的 `--version` 对照在未建立 Node Runtime 时已复现 503→511，
原件见 `32-d8d765d-cli-windows-v3/version-readback/`。

供应制品的锁定 Cosmopolitan `WinInit` 在 `main` 之前经 Win32 import 直接修改
Console。输入设置 `old | 0x19`，输出取 `(old & ~8) | 5`，启动还调用
输入、输出代码页设置。旧 mode 字保留在启动函数的局部栈，Qaplet SDK 的终端
租约只能捕获进入运行时后的基线。Windows CLI 的真实读写与 resize 已执行，
进程级完整模式恢复保持 partial。宿主 SDK 恢复按进入 SDK 前的实际模式验收。

## 分离的系统诊断

裸 Win32 `ReadConsoleInputW` 探针的记录位于
`32-overlay-repair/transport-native-bytes/` 和 `transport-native-scalars/`。
实际 ConPTY 把 U+0301、U+D83D 和 U+DE42 表示为带 Unicode 字符的 Alt 释放事件。
调试时曾丢失这三个字符，修复限定 Node raw 消费这类记录。其余键释放不交付。
直接输入的重复 VK_UP、Unicode surrogate pair 与分块 ConPTY 输入分别核验。
更早的方向关闭超时强杀记录在本票工作树的
`out/tty-red/stream-close.json`，读回模式和共享 flags 均未恢复。
当前相同封装 SDK 的 M2 受控恢复拒绝与 helper 线程物理退出延迟用例单独标记。
原件为 `32-d8d765d-consumers/m2-linux.json` 和 `m2-win.json`。
恢复失败时保留错误与租约计费，只有实际放行、重试、读回和退役后才判为恢复。

macOS、原生 ARM64、实际 64 KiB 和耐久门禁继续保持未运行。本地证据按产物、
宿主和运行范围使用。
