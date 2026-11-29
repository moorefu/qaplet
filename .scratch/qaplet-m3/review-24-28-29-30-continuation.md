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
