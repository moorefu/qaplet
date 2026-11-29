# M3 第 41 票合入验收

2026-11-29，集成基线 `6ec42e8e169cb69648c949ba7f01a1ca888ac874` 以 `0d23682e9a1c504834c8e8f8f0eabef121c70bdf` 无快进合入已审候选 `610a4cca2feac43b3a98de5e40d2acfa4740410d`。合入树与候选树一致，应用、终端驱动和包外 C 源与实跑提交 `01a24ca270905a09f01b6c4999b0be72be892b1f` 一致。复核全部 1,198 项 Git 配方文件的大小和 SHA-256，均与 Ubuntu 固定供应 `23fe2889f6ee42b1617dca7f9ad7b879b5c41562` 的冻结快照相符。Windows 工作区有九项仅有检出换行差异。合并新增的包外验证文件均在供应配方之外。

- 原审查头 `17d2f05` 和修复差量 `17d2f05..610a4cc` 的 Standards／Spec 材料均通过 `scripts/review_packet.py verify`，位于 `out/qaplet-m3/reviews/continuation-20261129/41-17d2f05/{standards,spec}` 和 `41-610a4cc-delta/{standards,spec}`。复验确认 Escape 返回原包取消符号，应用保留结构化文件错误，报告区分全量、子集与不适用回放，并拒绝旧 C 源绑定和所选 Linux loader 缺失。包外构建核验活动缓存中的编译器，运行核验实际 loader、ZIP、C 源与消费者二进制的绑定。
- 固定 Node v24.21.0 与同一封存 CLI 在 Linux 真 PTY 通过 9 项，在 Windows 真私有 Console 通过 8 项。双宿主各通过 12 项同字节包外 C 路由。实际 prompt 等待约 31 秒，期间收到真实 resize，随后成功写出配置。覆盖独立 Escape、raw Ctrl+C、EOF、保存失败、适用 OS 信号与终端恢复。Windows 原生 SIGTERM 记为 `not_run`，双宿主的公开 SDK SIGTERM 路由通过。强退出在真实 raw 与在途 I/O 下返回 17，另一条真实总期限路由进入 FAILED，均核对首因和退役。真实持有负对照在 Linux 回收进程组，在 Windows 以 owned Job 从 4 个活跃进程收束至 0，两条超时均保留失败。强杀后 Linux 样例保留未恢复的终端状态。
- 重算供应报告、SDK ZIP、CLI APE、双宿主最终报告、包外构建报告及消费者 APE 共八项 SHA-256，与[实跑与补证记录](validation-41-clack.md)一致。复核早期 377 份及最终 584 份留存文件的大小和 SHA-256。两组 `path-mapping.json` 分别位于 `out/qaplet-m3/clack-23fe288-retained` 和 `out/qaplet-m3/clack-41-reviewed-retained`，摘要分别为 `5691c711a23b583a050ed0508cf9b4565425c9acb8da20af038fc72aa5011832` 与 `2ab791a84d696c34189f8d21e894db705f34b33d1e6803bcf9c9472c3caa6cdc`。

第 41 票完成 Linux／Windows x86_64 声明本地验收，累计接收 01–37、40–41 共 39/48 票。第 38 票仍在审查，第 39 票等待第 38 票，第 42 票等待第 39 票。macOS、原生 ARM64、实际 64 KiB 与长期耐久仍待正式平台门槛验证。
