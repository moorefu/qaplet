# M3 第 38 票合入验收

2026-11-29，集成基线 `1cca2a6b4fffc421e746ca2284fd5b905be1a894` 以 `86ec1873ffcd38e889b9c8f851eac4bf9d947102` 无快进合入候选 `392d561d617b397a313154ac8e548d9f76b0e475`，合入树与候选树一致。新增文件用于消费者验证，冻结供应仍为 Ubuntu 源 `23fe2889f6ee42b1617dca7f9ad7b879b5c41562`。配方对照覆盖 1,198 项路径，差异为零。

- 原审查头 `f00963b36e36d36cae1966d6711b57a6199f454b` 与修复差量 `f00963b..a5b8e334a2178b0a9df7a2f807bc3582d6990040` 的 Standards／Spec 材料均通过 `scripts/review_packet.py verify`。材料位于 `out/qaplet-m3/reviews/continuation-20261129/38-f00963b/{standards,spec}` 和 `38-a5b8e33-delta/{standards,spec}`。修复关闭两轴发现，文件与 stdout 回调无条件记录，实际 stdout 在 owner 回调内经 `fstat` 为 6 字节，两个共享额度场景均核对拒绝、保留和恢复。纯 JS 强退出探针与界线后回调分别有灵敏度对照。复核同一个实际 loader 路径、进程生命周期跟踪，以及放行真实 worker 后独立 quiesce 再 destroy。
- Linux／Windows x86_64 原生各通过八项，实际页大小均为 4 KiB。两端使用同一个包外 C APE `7953c4bae648744062838423c0074d6d7b71592c1dd2584c5e5c833f7d822683`。独立隔离缓存的 Ubuntu 合同在 `392d561` 执行 537 项，289 项通过、248 项跳过。
- 同一供应保留独立 wake、顺序与旧 native 受控证据。双宿主持有实际输出的五秒等待对照覆盖应用码 0 与 17，均返回清理失败，观察器未见 destroy。实际 Linux PTY 和 Windows Console 均验证产品恢复终端。固定 Node v24.21.0 的 Windows Console 恢复对照记录为失败。原件、复跑入口和各证据边界见[混合终止实跑记录](validation-38-mixed-termination.md)。

| 复核对象 | SHA-256 |
| --- | --- |
| `validation-38-mixed-termination.md` Git 字节 | `df792ac285935409b0a6ba3e2ac59c37bb1cd173f513bbd2259e6b9dccba84a7` |
| `out/qaplet-m3/38-review-merge-recipe.json` | `ea0136420f9e175251b60537c27c2a4855805939c4f4ba5a9bb571c6a5726e72` |
| `out/qaplet-m3/38-review-merge-linux/report.json` | `ef8c2bc79175511816ebb15e2478fc41517e253a137a73609e9adff50a7c7e2a` |
| `out/qaplet-m3/38-review-merge-windows/report.json` | `7ea0aa7b022168fe851a9d5e1aa5dac37ce85b8fcd355c0831feb8765b11674c` |
| `out/qaplet-m3/38-review-sensitivity-linux/report.json` | `c8ee31e164e897877ad5540d1b54e7d370a570a485b1a63beef05c4acc556a55` |
| `out/qaplet-m3/reviews/continuation-20261129/contracts-38-41-392d561-independent-store.log` | `c253f5e667c7c7f29e4eb2cc01dedad2eb2e723435054708b31f4a3b728a601a` |

第 38 票完成声明本地验收，累计接收 01–38、40–41 共 40/48 票。第 39 票已解锁并负责完整子额度矩阵，第 42 票等待第 39 票。其他原生宿主、实际 64 KiB 与长期耐久由后续正式门槛验证。
