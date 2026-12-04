# M3 warning 输出与截止时间复验

2026-11-29，`codex/qaplet-m3` 以 `1a891a2c3af679532828da0fccfd540820938ec4` 合入候选 `48b9423453335ac6f687aa8d0cb4355dc42f77ce`。合入树与候选一致，五个变更文件同 Ubuntu 冻结供应逐字节一致。独立 Standards 无书面规范违规，Spec 无发现。两轴材料由 `out/qaplet-m3/reviews/continuation-20261129/warning-48b9423/` 下的独立清单复核。

首个 warning 在入队时保留原有写入资源预留。默认监听器实际调用后，owner 才允许该写入执行。派发前移除默认监听器时，应用仍收到一次 warning，物理写入取消并沿原路径退役。获准的写入在同一驱动中使用剩余 I/O 字节预算，发出前重新检查执行期限。

| 候选 | 实际结果 |
| --- | --- |
| `e559ef4` | 两种 x86_64 宿主在入队后移除默认监听器时均多写 72 字节。入队前移除的对照通过。 |
| `201b6a4` | 两端各九项固定 Node CLI 对照通过。既有单次驱动的普通 TLS 退役用例在两端均超时。 |
| `f830b03` | 两端 CLI、普通 TLS 及其他公开 C 退役复验通过。受控活跃期限和总期限在两端都保留 `DEADLINE_EXCEEDED`，各多写 72 字节。 |
| `48b9423` | 两端各九项固定 Node v24.21.0 CLI 对照通过。Ubuntu 九项与 Windows 六项包外 C 用例通过，其余三项依赖 POSIX pipe。两端各两项受控期限测试保留 `DEADLINE_EXCEEDED`，完成 quiesce 和 destroy，stderr 为零字节。实际 ARM64 64 KiB 来宾的三个 warning 用例通过。 |

Ubuntu 的独立源码检出执行 538 项仓库合同，289 项通过、249 项按条件跳过。公开 C 用例保留受控分配容量、实际 TLS executor 持有、`WAIT_TIMEOUT`、`BUSY`、真实退出和 join 及终态 quiescence。Linux 额外通过满管道等待、停止及断管诊断。早期运行和命令日志保留各自的源、包和原件身份。

| 最终供应或原件 | SHA-256 |
| --- | --- |
| [SDK 供应索引](../../out/qaplet-m3/warning-replay-48b9423/sdk-lineage.json) | `3502c2b327a45ee9295749a2aedbbaa3a13abe68a491eebda466f7e80ed7afee` |
| SDK recipe | `0200bf380ec7864948fef9cd08d49735adbcc6c63ba782b28225487847222034` |
| SDK ZIP | `86e33a935f66a7fc7b8a57d1d2cd30858046515953502e1fe87c149aa8829a06` |
| CLI APE | `20a71b0c6e2ed08a50f528053bfdf028555edd6db01838cc6215479308f6d68c` |
| [Linux 受控期限](../../out/qaplet-m3/m3-warning-deadline-control/48b9423-linux-x64/report.json) | `b36c316e14c5490e8507d22b222b221953a61d2b1f980319701262f5322f1e47` |
| [Windows 受控期限](../../out/qaplet-m3/m3-warning-deadline-control/48b9423-win-x64/report.json) | `ebca8472e4a42da16f97c8ba021bd9407fa68984c40d4d2ff9d96fe539d456b4` |
| [实际 64 KiB 回读](../../out/qaplet-m3/warning-replay-48b9423/actual64k/verified.json) | `f1e693f813752db66475c60ddb8b5d61ad00270b72d3dfdf7d2eefa40d6c7487` |

新 SDK 的包外 C 搬迁已在实际隔离网络的 Ubuntu 和原生 Windows 各通过九项。两端原版 Commander 各通过 12 项，原版 Clack CLI 通过 9／8 项且包外 C 各通过 12 项。Ubuntu Commander 首次未取得 Oracle 进程组完整观察，在独立 PID 与网络命名空间重跑通过，首轮的 stderr、退出与观察结果仍保留。原版应用的新原件集中在 `out/qaplet-m3/warning-apps-48b9423/`，通用 SDK 在 `out/qaplet-m3/warning-relocated-48b9423/`。

正式原生矩阵、旧阶段完整连续性、当前供应耐久、严格合并门禁与发布仍按第 43–48 票独立记录。已经取得的 `e559ef4` 结果保留其原范围。
