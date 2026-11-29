# M3 第 34 票合入验收

2026-11-29，交接 `85a13012381bf568421148e2be738b7099c1ce48` 以 `e44fb850f6bea4be174a7c57c5e38917d3092cf3` 无快进合入。合入树与交接树相同，相对 Ubuntu 固定源码 `2ebdb4f7425dd03e45048b5ad9970a622a2a0e4c` 的差异全部为本地跟踪文档。沿用同一 SDK、CLI 和包外消费者字节。原件位置、命令及摘要见[冻结合成](validation-34-35-37-composition.md)。

## 独立审查处置

- Standards 指出的重绘拒绝仍提交编辑、直接 `line` 赋值绕过限额、重入 listener 注册残留及借用 raw 回滚问题，经 `11a6604051a3af6ad4996e7b94a97869daca8415` 修复。合成供应上的低额包外 C 与实际双宿主终端复验覆盖这些路径。
- Spec 指出的独立 keypress 在移除最后一个消费者后无法重新启用已修复，固定 Node 差分复验通过。真实 PTY／Console 留证输入、输出传输和模式恢复，包外 C 的持有场景另核对实际资源退役。未完成 CSI 夹入 Ctrl+C 时，固定 Node 与修复前 Qaplet 均报告未知键，该项发现撤回。普通 raw Ctrl+C 和实际 OS Ctrl+C 各有独立原件。
- 两轴修订材料各自通过 `scripts/review_packet.py verify`。原件位于 `out/qaplet-m3/reviews/continuation-20261129/34-11a6604-delta/{standards,spec}`，两份材料均固定到 `11a6604`。

## 固定原件复核

- 重新计算冻结合成记录中 15 份具名文件与两份包外 C APE 的 SHA-256，核对 SDK 配方、聚合摘要和干净源码身份。实际 Linux PTY／Windows Console 的 CLI 重放覆盖分块 Unicode、粘贴、resize、raw Ctrl+C 及模式恢复。包外 C 通过 7／8 条第 34 票终端路由，并复核第 32 票路由。验收限已实跑 Linux／Windows x86_64，完整 Clack 原包应用由第 41 票验证。
- 相同 CLI 通过第 35 票 Linux PTY 九条和 Windows 私有 Console 八条。Windows 原件位于临时验证工作树的 `out/34-35-37-signals-2ebdb4f-win-x64/`，八份报告均指向冻结 CLI 的同一 SHA-256。Windows OS 实投范围为 Console Ctrl+C。
- 独立 Ubuntu 合同日志 `out/qaplet-m3/reviews/continuation-20261129/contracts-34-35-37-2ebdb4f-independent-store.log` 报告 537 项，289 项通过、248 项跳过。

## 第 37 票待修

为保留已验的第 34 票产品字节，此次合入包含 [第 37 票](issues/37-execfile-cancel-maxbuffer.md) 的候选代码，该票仍在实施。独立复验使用同一 `2ebdb4f` CLI，在 Linux 和 Windows 确认 `prependListener` 与回调的交付顺序、显式 `encoding: undefined` 的 Buffer 输出与固定 Node 有差异，并在 Linux 确认实际 timeout 后再 Abort 的结果差异。原件位于同一临时验证工作树的 `out/37-event-order-2ebdb4f-{posix,nt}/report.json`。合成重放本次用于接收第 34 票，第 38 票继续等待第 37 票修复与验收。
