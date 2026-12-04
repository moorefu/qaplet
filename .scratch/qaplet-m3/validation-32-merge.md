# M3 第 32 票合入验收

2026-11-29，声明的 Linux 与 Windows x86_64 本地范围通过验收。候选 `f66d16d9c15a9a3f8b693b39643fd5739a9f36c0` 从 `5da2155d4e9d637ade3e26f1b73dfac7ce4f1995` 以 `4d7bb80e5a1f69fac6daa18c35058ef12a55783e` 无快进合入，两者的树均为 `8013c707c62990ec0b4a34fa58e59724e7fb216d`。合入包含已接收的第 33 票。

Ubuntu 供应源为 `f0f7376f8dc84feb6311e9d307e566855e43d943`。到交接候选的差异只涉及验证脚本、fixture、供应输入清单和跟踪记录。`src/`、`include/`、`compat/` 和 `types/` 逐字相同。补修的包外 fixture 继续链接 `f0f7376` 原封装静态归档，使用原始供应身份。构建没有 npm 输入。供应、消费和受控原件的命令、终端轮廓与历史对照见[第 32 票执行记录](validation-32-node-tty.md)。

## 执行范围

- 独立 CLI 使用同一封装 APE，Linux 真控制 PTY 通过 5 条 Node 终端路由，Windows 真 Console／ConPTY 通过 9 条。两端覆盖 raw Ctrl+C、真实 resize、Unicode 和输入方向关闭。输出观察器在输入 `close` 后仍收到 `100×33`，同一组合还通过 `readline` 行交付。Linux 读回完整 termios 与共享 flags，Windows 读回启动前后的三路 mode `[503,15,15]` 与两种代码页 `[437,1252]`。Windows 异常及显式退出的业务码分别为 1 和 17。
- 包外 Node TTY C 消费者在 Linux 通过 8 条、Windows 通过 10 条，实际读取模式、借用端点与资源计数。SDK stop 路由验证 typed stop 结果及普通 Context close／quiesce 后的终端恢复。两端核对句柄额度拒绝时的完整回滚，随后将句柄额度增加一项，三路附接成功，实际 registrations 为 4。补修 fixture 在 HWM 0 下保留 A、B，硬队列到达两字节额度时以 `ERR_QAPLET_LIMIT` 拒绝 C，读取 AB 后完成退役。
- 包外终端 C profile 在 Linux 通过 14 项，在 Windows 按同一普通和受控 APE 字节通过 21 项。补修的受控 raw 回滚用例在 Runtime 公开状态仍为 OPEN 时验证，恢复受阻期间输入未交付 `close`，放行、有限 owner pump 和实际模式读回后才交付。Windows 的 `control-exit` 与 `exit-wake` 分别核对实际 helper 退出／join 前的物理计费和退出／join 后的 owner 唤醒。早期失败、固定 Node v24.21.0 Windows 静置 stdin 的 resize 超时，以及强杀后未恢复的原件保留原执行结论。

## 独立审查与原件身份

重新通过 `scripts/review_packet.py verify` 检查七份原始 packet。位置为 `out/qaplet-m3/reviews/continuation-20261129/` 下的 `tty-util/32/` 两轴、`tty-util/32-handoff/spec/`、`32-repair/` 两轴和 `32-harness/` 两轴。`831b7f5` 修复原生恢复责任，`0361225` 与 `698e5a6` 补齐句柄读回、故障作用域和队列验收。`b3432ff` 为测试数据显式指定 UTF-8。早期产品审查与修复复审保留各自的固定头。

合入工作树通过仓库预检，以及 4 项 Node TTY 证据、3 项 M2 guest 目录与 12 项能力合同。预检原件为 `out/qaplet-m3/reviews/continuation-20261129/32-merge-preflight.json`。

以下路径相对于 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。接收时重核了供应收据、封装和两端消费者的原始校验值。Linux CLI 的五份 `linux-followup-*.json` 及原始输出位于 `.cache/worktrees/qaplet-m3-32-bootstrap/out/m3-32-bootstrap-probe/`。

| 原件 | SHA-256 |
| --- | --- |
| `32-sdk-f0f7376/workflow.json` | `88d8cf585323db274b6a00efd279f1a01e12cbe0c3305e76c7bf8926934a6988` |
| `32-sdk-f0f7376/sdk-build.json` | `1814764e8a002d61f54d089d8159b3b2780b72084861b20e9d0a398484cae19a` |
| SDK 配方 | `e16c228c41b59440212a006946d7cde2cf3d272ba7f207bad23a83c5a393dae7` |
| SDK 聚合 | `d04b7e516d3001bfc29f54a260cbafef9ec609c2c204c30faeb74c42837165c0` |
| `32-sdk-f0f7376/artifacts/qaplet-sdk.zip` | `86af025fdf00b893c996ae29cd7d3f375c1b9f7c2f87f1298da4883975a36ff9` |
| 封装中的 `lib/libqaplet.a` | `f23d98a98a64c6870e1df8b5a8e3bdeed8d7617ec0e40c388485e7c7aa5564b2` |
| `32-sdk-f0f7376/artifacts/qaplet.com` | `09a0f04d8a52340b0a8b8a6d4318953eae577245e253719a3f7bfa98d06b5438` |
| `32-f0f7376-consumers/node-tty-linux.json` | `255119413e09952ca5f666b6383b7e2fa2af798fce3cf8fb7c08e4eddf81b169` |
| `32-f0f7376-consumers/node-tty-win.json` | `a2d64cb690d5f31fbe9ec3c1661835ce9fbe79aa00caa0e0837d5913306990a5` |
| `32-f0f7376-consumers/tty-linux.json` | `74f8e9d5a3d89755234d5ed036932227241663f295f0c2bcf257f57bfa8fc55d` |
| `32-f0f7376-consumers/tty-win.json` | `e3eae586692b9024e7eed886a280fae416d47889ae36c815a4c0765b96a874dc` |
| `32-f0f7376-consumers/node-tty-artifacts/qaplet-node-tty.com` | `a5f75db001ce523441f672e280e17a94786354a9eea41c336d38272649033cbf` |
| `32-f0f7376-consumers/tty-artifacts/qaplet-tty-host.com` | `6e6fa4f4c094b137051e00985c4d31cf207aa787851eaaac576e4279b6922a7a` |
| `32-f0f7376-consumers/tty-artifacts/qaplet-tty-faults.com` | `1af734c3db7e86fb7c538346a4732c9db26370a085e240d02eb3dedfac3ca424` |
| `32-profile-queue-followup-v2/qaplet-node-tty.com` | `850dc7acb7e03ca2707052cf476d572d42d492d42fde5a06fa5de17f99eba10c` |
| `32-profile-queue-followup-v2/fault.com` | `3f7f24f9db5e8e2c9ce84ee742e5b86275e46e19db898a10bf219a067ecb73e0` |

补修的同字节 host 和脚本记录在 `32-profile-queue-followup-v2/final-linux/host.json` 与 `32-profile-queue-followup-v2/native-host-win.json`。受控回滚见同目录的 `final-linux/rollback.log` 和 `native-rollback-win/report.json` 及原始 stdout。

已完成 01–30、32、33 共 32/48 票的声明本地验收，第 34、35 票的直接前置均已满足。其余原生宿主、实际 64 KiB、耐久、严格证据、旧 M2 正式欠项和发布门禁待验。
