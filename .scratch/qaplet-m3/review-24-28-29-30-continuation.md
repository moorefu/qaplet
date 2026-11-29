# M3 第 24、28、29、30 票续审

2026-11-29，独立审查以 `6f11b5b` 为基线。两轴材料分别生成和验证，位于 `out/qaplet-m3/reviews/continuation-20261129/`。原件复核检查第 24 票 20 个、第 28 票 291 个、第 29 票 50 个和第 30 票 16 个具名对象的摘要与大小。复核结果保存在同目录的 `evidence-audit.json`。

| 票 | 固定审查头 | 审查跟进 |
| --- | --- | --- |
| 24 | `577bac5` | 两轴均未发现阻塞。以 `f1f1186` 合入，`71b1da4` 记录本地接收。 |
| 28 | `f153cd8` | 固定 Node 对照核实编码错误通道和受权限限制的链接。独立 Linux 原件覆盖 held worker 和中途取消。 |
| 29 | `744b652` | 复现 FileHandle 关闭中的 Promise 构造器 getter 导致关闭中断。进入修复。 |
| 30 | `6a1ed56` | Windows 同步 byte pipe 的 CLI 文档与实现不一致。补验 SDK pipe 映射以及 CLI 清理预算耗尽。 |

第 28 票的共享 `options()` 在调用原生接口前检查编码。使用固定 Node v24.21.0 与 Ubuntu 供应的 `f153cd8` 对照 `readdir` 和 `realpath` 对存在及缺失路径的三种调用形式，12 项公开结果相同。无法访问的 POSIX 目录链接仍以链接项返回，未列出其目标子项，双方四种递归调用结果相同。对照报告分别位于审查目录的 `probes/encoding/` 和 `probes/readdir-denied-file-output/`。

第 28 票受控目录 worker 在进入真实 readdir 路径后被持有。调用 stop 和 close 后，零等待 quiesce 返回超时、destroy 返回 BUSY、操作仍占额。放行后 quiesce 与 destroy 成功，计量归零且用户回调未运行。第二个受控用例在实际 unlink 一个文件后发出 Abort，另一个文件保留，原生责任最终退役。原件保存在 `out/qaplet-m3/28-controlled-directory-f153cd8/` 与 `out/qaplet-m3/28-controlled-partial-abort-f153cd8/`。

第 29 票公开反例使用同一文件及其 FileHandle 读流。在固定 Node 中，应用的 Promise 构造器 getter 产生异步拒绝，流及描述符仍关闭。Ubuntu 供应的 `377c4f6` 在同一调用同步抛错，流未收到 close，描述符仍有效。原件位于审查目录的 `probes/handle-close/`。待验证修复将内部物理关闭和应用可见的 Promise 交付解耦。

第 30 票现有持有用例已证明普通文件在 stop 和直接 close 时经过 quiesce 超时与 BUSY。已执行的真实 CLI pipe、借用拒绝和借用文件覆盖保留各自范围。待补证据针对 SDK 可接入的实际 pipe、无效映射、Windows 同步 CLI pipe 与清理等待超时。

## 28 组合验证

固定组合为 `dab87e02089a2854d22eb1ed5dcd2099f78349e4`。Ubuntu 构建收据位于 `out/qaplet-m3/frontier-sdk-dab87e0/`。集成合入 `c0faddb` 与该组合的差异仅涉及先前接收及工单审查的 Markdown 记录。

| 对象 | SHA-256 |
| --- | --- |
| SDK 配方 | `cebbe5d452517258689811cbb8911c15ae58a1d3fe6cdeed9e9afe07aae22e1f` |
| SDK 聚合 | `758a556986add075e40bc9e1ab28ca2986330bd7b8153b967793a187675d532c` |
| SDK ZIP | `89d87f1b7349b9e43d69e6a36525f265c5ad733c0662947a95349e0cb10d062d` |
| CLI APE | `9e21b6a1a78371382ccf6b97a90137d5f94faf85b2cc3e4d82db9977bb228fe8` |
| 普通文件 C 消费者 APE | `88c2e57adb263343ce5d4764af9ed20596006a514c7550b3ee73d28cb9ae0d01` |

两端的普通 CLI 各通过 14 项文件差分、1 项 Abort 和 5 项 Duplex 差分。Ubuntu 包外 C 通过 6 项文件用例和 1 项 Duplex 用例。Windows 消费同一普通文件 C APE。真实链接元数据、递归列表和删除在两端通过 Linux symlink／Windows junction 验证。Ubuntu 另外通过受控 held-stop、分配拒绝和中途删除 Abort。12 项能力合同、能力目录和 Stream／FS 嵌入检查均通过。无 npm 输入。

重放原件位于 `out/qaplet-m3/frontier-sdk-dab87e0-replay/`，按宿主分别记录 CLI／C 与额外链接和受控检查。其他原生宿主、实际 64 KiB、耐久和严格证据仍待正式验收。

## 30 组合验证

固定组合 `e27035ac61a44fcd25e1c932e12dbaeb93820ecd` 由 Ubuntu 构建，以同一树 `53c6fd2` 合入。CLI APE SHA-256 为 `159ddcd8679b2d9daad71a68cb6eb3f91deddf5114b80d1eb336882bad11dffd`，SDK 配方为 `b6a4b58f43bf24ac0ce1a5856c2e3619dc2271357b3526ddacb68f4ae5676718`，SDK ZIP 为 `e50f14d4a33a37a6f073044ae10e75a32cfbe504c9dda0e9e435f26f2b99af36`。

Ubuntu 与 Windows x86_64 各通过真实文件、输入 pipe、慢输出 pipe、断管四项固定 Node v24.21.0 差分。两端分别重放显式退出及 Readable 三项、Writable 43 项。Windows 使用 Ubuntu 链接的相同包外 C 字节。两端验证借用 pipe 的数据、句柄和 flags，反向接入拒绝后完成回收，Windows 另验证无效句柄。

两端受控 CLI 只完成一次 close／quiesce，分别在应用退出码 0 与 17 下观察到清理超时，OS 返回 1。两种退出码下仍保留一个操作、20 字节及一个辅助线程，未确认 destroy。只执行退出钩子，未进入写回调。Windows 的同步管道 ReadFile 在真实取消后返回 995，门闩释放前仍保留 16,384 字节及辅助线程。放行后计量归零并完成 destroy。

| 收据（均位于 `out/qaplet-m3/`） | SHA-256 |
| --- | --- |
| `frontier-sdk-e27035a/sdk-build.json` | `670d8ed71c29152e6e6366e8870ab9245f71943f5dca01077d3b438eb0ce9402` |
| `frontier-sdk-e27035a-stdio-c-v2/report.json` | `91ae979e1a936cdf7f5fb7d326f203f550422a1b603af92023feb26873c8b840` |
| `frontier-sdk-e27035a-stdio-c-windows/report.json` | `b22361c9da2605c1f70c3464c2142d455126faa36349eaf713c12dd140569ea2` |
