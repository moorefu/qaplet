# M3 第 37 票合入验收

2026-11-29，集成基线 `e4ce878c6448c8e6d8665e9b21588069eb4e00bc` 先以 `1763e5f3df4449ff70208dc146b901f9da195cf6` 无快进合入共同候选 `8564f8f34f10a3a877f3de12f225e27d4e02b4ec`，再以 `d433e9797b4940bed249f9da9b81aac3f433748f` 无快进合入第 37 票封存交接 `a4fd5baa1e4e81783821f5061acce177babc060c`。合入树相对 Ubuntu 固定源码 `23fe2889f6ee42b1617dca7f9ad7b879b5c41562` 只有第 37、40 票的验证文档差异。

## 独立审查处置

- Standards 和 Spec 材料各自通过 `scripts/review_packet.py verify`，固定审查头为 `19a5bcb77aadf84fd59dc6ad8c71b6554837af48`。材料位于 `out/qaplet-m3/reviews/continuation-20261129/37-19a5bcb/{standards,spec}`。
- 独立复验在冻结 `2ebdb4f` 的 CLI 上对照确认了 `prependListener` 交付顺序、显式 `encoding: undefined` 的 Buffer 输出和 Linux 持有子进程场景下的 timeout→Abort 差异。原始报告位于临时验证工作树的 `out/37-event-order-2ebdb4f-{posix,nt}/report.json`。三处由 `f84e6a06382305a4bc8680b89ea69058b4ac0af3` 修复，并在 `23fe288` 共同封存供应上复验。

## 固定原件复核

- 重算[封存验证](validation-37-execfile.md)末节的 17 份具名文件 SHA-256。`out/qaplet-m3/fixed-23fe288-retained/path-mapping.json` 的五份仓库留存副本与供应原件的大小和 SHA-256 一致。配方身份为 `10ec3f4d395048f6d85d8489551bb5216768782a069ae9a137011a10d4030682`，SDK 内容身份为 `87dc84348848ba4139f21c7a4060622ae67cd54511ce340572f35382e0941efb`。
- Linux／Windows x86_64 使用同一 Ubuntu 供应，固定 Node v24.21.0 对照通过 19／17 项。Linux 包外 `package-consume` 通过 112 项。Windows 使用同一包外 C Host 和 PE child 通过五项，监督器清理前 Job 内活动进程为零。21 份封存声明通过 TypeScript 应用检查，完整库检查仍报告既有 `QapletBuffer` TS2430。
- 真实 Linux 持有场景在 Abort 回调内观察子进程存活和保留输出，在 Context close 前验证 wait status 已收取，随后在 close 和 quiesce 后核对资源归零。Windows 的 POSIX 持有场景为 `not_run`。双宿主另以封存 SDK 在包外复验受控 `--cancel-physical`，记录 child reap 后仍持有的 helper 与容量，并在放行后核对 join 和 quiescence。
- 独立 Ubuntu 全合同日志 `out/qaplet-m3/reviews/continuation-20261129/contracts-37-40-23fe288-independent-store.log` 记录执行 537 项，289 项通过、248 项跳过，SHA-256 为 `dae98f20c5eafc4a887274de2e707bdf9b3038536a43dcc3bf79ab508f24e5d0`。

第 37 票完成 Linux／Windows x86_64 声明本地验收，累计接收 01–37 共 37/48 票，第 38 票已解锁。第 40 票候选随共同供应合入，拟合及读取预算与实际错误字段仍在核验。第 40、41 票继续实施。父 M3 与正式平台验收继续按后续票执行。
