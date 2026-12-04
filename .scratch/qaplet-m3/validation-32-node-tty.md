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
该制品的进程级完整模式恢复保持 partial。宿主 SDK 恢复按进入 SDK 前的实际模式验收。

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

## Windows 独立 CLI 启动恢复补验

修复提交 `4329386` 与集成文档 `7bbff4a` 合成后，从
`a703fd019b50c45c1013ef995b92a841d801a0da` 独立冻结供给。Ubuntu x86_64
执行固定输入供应，原件在同一 C 盘验证工作树的 `out/32-sdk-a703fd0/`。
供应入口记录主仓库物理 `.cache/`，固定工具链前后核验通过。

| 对象 | SHA-256 |
| --- | --- |
| 供应收据 | `4e2f7764b6d60a1eac0799b20909bad69e3b7d172900a9ef4ac075e96f853e3a` |
| SDK 构建报告 | `e87b80665589b44d5b249461e4bb1ebd013ba8525045066e20bbc9f6d7640da7` |
| SDK 配方（1140 文件） | `f42208d3fc1230c9c4c7109640eeaa16fba8a840fb350c6403bdfec8e2fef14f` |
| SDK 聚合 | `652d6a1f1d682954406bddef634c935252d455d5a53317baa2ca0fdb6b6d74ae` |
| SDK ZIP | `f47f10a3d496f40978754d6c46d601dd27750317bce47d8716caeef3e4310234` |
| CLI APE | `b9d3bf84adcd88a064f32ce610321bf150b312dd03741e7c759f4d877a9c44a9` |

固定 PE 链接入口解析到私有 `__wrap_WinMain`。入口通过 Win32 导入项读取继承的
控制台模式和两种代码页，保留 last-error 后移交原 `WinMain`。CLI 完成原有 Runtime、
标准流及输出收尾后恢复这些值并逐项读回。启动状态恢复失败会报告诊断，已有的非零
退出状态优先。两份 SDK 静态库与 `d8d765d` 供应逐字相同。

真实 Windows x86_64 ConPTY 启动器分别把 input、stdout、stderr 以实际句柄交给
子进程。父进程在启动前与退出后读回三路 mode 和两种 CP。证据在修复工作树的
`out/m3-32-bootstrap-probe/`，并保留每项原始 Console 输出。这里 stdout 和 stderr
借用同一屏幕缓冲区的不同继承句柄。

- 同一启动器对旧 APE 的 `--version` 和 Node raw 都读到模式
  `[503,15,15] → [511,7,7]`、CP `[437,1252] → [65001,65001]`，业务退出码为 0。
  原件为 `console-v3-version-red/`、`console-v3-raw-red/`。
- 封装的修复 APE 在 `--version`、raw Ctrl+C、真实 resize、Unicode 逐字节和分标量
  输入、输入方向关闭、应用异常及显式退出均读回初始模式 `[503,15,15]` 和
  CP `[437,1252]`。raw 测试由父进程独立读到活动 input mode 504 后发送
  Ctrl+C。resize 到 100×33。异常和显式退出的 CLI 原生状态分别为 1 和 17。
  记录 `sealed-*/report.json`，进程正常回收，无外部终止。
- 方向关闭第一次按连续字节匹配输出标记失败。原始屏幕记录在标记的 `t` 与
  `ty:input-closed` 之间含 ConPTY 的 OSC 标题及光标恢复序列；该次实际退出和
  Console 恢复均成功。独立重放 `sealed-stream-close-display/` 保留原始字节，
  同时按这一条确切展示序列解释标记。
- M2 Windows CLI 真实终端 fixture 删除预热基线，在 `--version` 前设置三路
  可读回模式和两种非 UTF-8 CP，旧制品触发回归，修复制品的 normal、error、
  budget、Unicode 四项通过。Unicode 在 CP 437 下取得 `A中🙂Z` 的 UTF-8 屏幕记录。
  原件为 `console-v3-m2-*/`，所用 CLI 字节与此封装完全相同。
- Ubuntu 用封装 CLI 通过真实 PTY raw、resize、Unicode、输入方向关闭，完整
  termios、借用 flags、原端点复用均读回。旧 CLI 的四项终端 fixture、
  `--version`、eval 42 及实际双通道反压合同也通过。
- Ubuntu 常规封装消费 `node-stdio-consume` 八项通过，包括受控 CLI 重链接与
  清理额度失败，用同一消费者字节在原生 Windows 重放九项通过。Windows 同步管道
  取消保持额外证据，两个宿主均核对现有清理失败状态。报告分别为 C 盘验证工作树
  `out/32-a703fd0-consumers/node-stdio-linux.json` 和修复工作树
  `out/m3-32-bootstrap-probe/sealed-sdk-stdio-win/report.json`。
- 新封装的包外 C 终端消费者在 Ubuntu 链接和运行，Linux PTY 八条路由通过。
  Windows 复用同一消费者及脚本字节，真实 Console 十条路由通过。消费者 APE
  SHA-256 为 `82b41083eb3b27b6c3fda49cab6ae58468ddd3d1e1276770d49a9e9f4702fd00`。
  原件为 C 盘验证工作树 `out/32-a703fd0-consumers/node-tty-linux.json` 和修复
  工作树 `out/m3-32-bootstrap-probe/sealed-sdk-tty-win.json`。

## 原生恢复未完成与句柄额度

审查修复提交 `831b7f5`，与已接收的第 33 票 `5da2155` 合成于
`f0f7376f8dc84feb6311e9d307e566855e43d943`。Node 输入在 raw 模式修改后记录
待恢复责任。设置失败且回滚受阻时，`isRaw` 保留公开语义，输入 `close` 仍等待
自身模式实测恢复。正常方向关闭可以保留其它标准流及其窗口尺寸观察。

- 受控 `--node-raw-rollback` 通过真实 PTY 和 Console 修改模式并造成读回不符，
  随后暂时拒绝回滚和组恢复。旧封装 `a703fd0` 的两端都在模式仍为 raw 时交付
  输入 `close`。把修复的 `io.o` 链接在同一旧归档前，两端都在恢复放行并实际
  读回后才交付该事件。关闭和 quiesce 仍报告原生清理错误，最终物理计数归零。
  独立对照原件在 C 盘验证工作树的 `out/32-raw-rollback-{red,green}-v2/` 和
  `out/32-raw-rollback-console-comparison.txt`。
- 包外 Node TTY 宿主分别以真实终端的两路附接实测用量确定句柄上限。保留
  reactor registrations 上限 16，请求第三路得到 `RESOURCE_LIMIT`、完整回滚并
  读回原状态。只增加一个句柄后，Linux 由 4 到 5，Windows 由 5 到 6，三路均
  附接成功且实际 registrations 为 4。Windows 三个模式 `[503,7,7]` 和代码页
  `[437,1252]` 在拒绝与成功清理后逐项相等。Linux 核对完整 termios 和共享 flags。
  小规模链接对照在 `out/32-handle-quota-overlay/` 和 `out/32-handle-quota-green/`。

### 冻结供应与同字节回放

`f0f7376` 的 Ubuntu 供应和输入前后核验通过。原件在 C 盘验证工作树
`out/32-sdk-f0f7376/`。合成后的 capability 生成检查和 12 项合同通过。

| 对象 | SHA-256 |
| --- | --- |
| 供应收据 | `88d8cf585323db274b6a00efd279f1a01e12cbe0c3305e76c7bf8926934a6988` |
| SDK 构建报告 | `1814764e8a002d61f54d089d8159b3b2780b72084861b20e9d0a398484cae19a` |
| SDK 配方（1157 文件） | `e16c228c41b59440212a006946d7cde2cf3d272ba7f207bad23a83c5a393dae7` |
| SDK 聚合 | `d04b7e516d3001bfc29f54a260cbafef9ec609c2c204c30faeb74c42837165c0` |
| SDK ZIP | `86af025fdf00b893c996ae29cd7d3f375c1b9f7c2f87f1298da4883975a36ff9` |
| CLI APE | `09a0f04d8a52340b0a8b8a6d4318953eae577245e253719a3f7bfa98d06b5438` |

- 供应 CLI 在 Linux 真 PTY 通过四条 Node 终端路由和已注册输出观察器的方向关闭
  补验，另通过四条旧 CLI 终端路径及双通道反压合同。Windows 真 Console 九条 CLI
  路由通过，三路 mode `[503,15,15]` 和 CP `[437,1252]` 全部恢复。输出观察器
  补验仅在输入 `close` 后才请求实际 resize，仍收到 `100×33`。该补验也通过
  `node:readline` 交付一行。原件位于 C 盘 `out/32-f0f7376-cli/` 和修复工作树
  `out/m3-32-bootstrap-probe/linux-followup-*`。
- 同一封装的包外 Node host 在 Linux 通过八条、Windows 通过十条标准路由，另有
  句柄额度拒绝／重试读回。原件为 C 盘 `out/32-f0f7376-consumers/node-tty-{linux,win}.json`。
  Linux 从该封装 ZIP 编译普通和受控 TTY fixture，Linux 14 项和 Windows 同字节
  21 项通过。原件为同目录 `tty-{linux,win}.json`，各含一项 Node raw 回滚。
- 原生 helper 退役的独立证据是 `tty-win.json` 的 `control-exit` 和 `exit-wake`
  两项。前者保留物理 helper、句柄及栈计费至实际退出／join。后者验证实际退出／join
  唤醒 owner。这两项与 Node raw 受控恢复验证分别执行和记录。

### 测试与证据门禁补修

`03612252` 和 `698e5a6` 相对 `f0f7376` 仅修改测试、证据消费工具及其配方
文件列表。产品 `src/`、ABI、能力矩阵及类型声明不变。

- Windows host 入口要求实际句柄额度 JSON。提供 Ubuntu producer 时还需它声明
  对应 sidecar。实际入口的缺失声明和缺失 sidecar 合同均拒绝。共用读取器核对
  类型、拒绝／回滚、额度关系和三个完整模式快照。四项合同通过。
- Windows quota helper 的两个设置调用及两个恢复调用分别执行。隔离 Console 上
  受控拒绝 input setter 或 output setter，另一方向实际设置后，两种模式／代码页
  都完整恢复。原件为 C 盘 `out/32-quota-cleanup-injection/`。旧 helper 的
  output setter 拒绝对照保留为失败，修复两项通过。
- 对同一 `f0f7376` SDK 归档外部链接补修 fixture，使用公开附接的
  `process.stdin` 验证 HWM 0。在两字节硬额度下依次保留 A（低于额度）、B
  （等于额度），拒绝 C 并报告 `ERR_QAPLET_LIMIT`。读出的队列是 AB，HWM
  仍为 0，终结后资源回收。受控 raw fixture 通过公开快照证明 Runtime 为 OPEN，
  在释放恢复故障后用有限 owner pump 等待 `close` 和实际模式读回，再执行
  Runtime close／quiesce。Linux、Windows 均通过。原件在 C 盘
  `out/32-profile-queue-followup-v2/` 的 `final-linux/`、
  `native-host-win.json` 和 `native-rollback-win/`。早期试验的 `read(2)`
  会提升 HWM，等待实际输入后达到监督截止，原始日志保留。正式补验用无大小的
  `read()` 消费队列。
- M2 guest 目录三项合同通过，required 目录保持 50 项。Node raw 受控模式移到
  `sdk_tty.py run --node-faults` 的显式回放范围，退出／join 等 M2 默认目录
  继续独立执行。

本地重放命令保存在修复工作树 `out/m3-32-bootstrap-probe/` 的
`consume-followup.sh`、`linux-followup.sh`、`console-followup.py`、
`profile-queue-final.sh` 和 `profile-queue-execute.sh`。Ubuntu 两个包外供应
命令分别为 `bash consume-followup.sh node-tty` 和
`bash consume-followup.sh tty`。Windows 用固定 checkout 的 `node_tty_console.py
--case host --producer ...` 及 `sdk_tty.py run --producer ... --build-report ...`
消费这些报告及同一容器字节。补修后的受控用例以同一外部链接的 `fault.com
--node-raw-rollback` 在真实 Linux PTY 和 Windows Console 重放。
