# M3 第 35 票合入验收

2026-11-29，第 35 票完成 Linux／Windows x86_64 声明本地范围。集成基线 `fe034faab345b6cf8276a927e0bbf15e49b44b85` 与交接 `6daee2b8fede5ae158c51c5da17176458330c60d` 以 `2cf71a1d1d5b8c54fc9768c0e7bd39cf2722d1ba` 无快进合入。合入树与交接树均为 `3ea7c649dd628a2244163b03f26ecaffaed2593d`。除 `.scratch/` 跟踪文档外，合入树与 Ubuntu 供应 `fde59100198dbab491cf0ac5ee68345ced3b7dd7` 的文件及 Git 模式一致。

原供应 `e663edc` 和原审 `2610e7a` 分别保留其产品执行与审查身份。原审发现及其红测、重链接补验、固定修复制品分别参见[原供应验证](validation-35-signals.md)与[续审修复](validation-35-review-repair.md)。固定修复的 Standards／Spec 增量 packet 位于 `out/qaplet-m3/reviews/continuation-20261129/35-fde5910-delta/`，两轴完整性及固定 head 重核通过。Ubuntu 执行 116 条 SDK 命令，配方包含 1191 个文件，构建和消费无需 npm 输入。供应、消费、反汇编及 Oracle fixture 的 SHA-256 与续审修复记录一致。

## 执行范围

- 同字节 CLI 在 Linux 真控制 PTY 通过九项，在 Windows 真私有 Console 通过八项。覆盖监听、不保活、`once`、无监听默认终止、raw Ctrl+C 字节／键盘记录与实际信号区分，以及同步回调运行中默认终止和已订阅回调的派发顺序。固定 Node v24.21.0 的 Linux 九项通过。Windows 八项的信号、偏序与退出结果一致，默认 raw 终止后 Node 的 Console 输入模式恢复检查保留为 `fail`。Qaplet 的恢复检查通过。Windows 真实系统投递限 Console Ctrl+C。Windows SIGTERM 证据来自包外宿主显式注入。
- 旧 CLI 协作 stop 在 Linux／Windows 通过八／四项。固定制品的两条满 stderr 诊断在两端均保留退出状态 1。Linux 有实际 `do_sys_poll` 闸和应用错误同步闸，Windows 在预填 stderr 的私有 Console 中以 Ctrl+C 唤醒。独立重链接 shim 在选中 SIGTERM 的默认重投期间递送迟到 SIGINT，Linux 仍按 SIGTERM 退出 `-15`。
- Ubuntu 从封存 SDK 构建包外 C，Windows 重放同一制品及模块字节。两端各通过普通路由、受控 `send` 拒绝和受控 `poll` 交接。公开结果覆盖满业务队列下的信号与 stop、宿主和 Runtime 隔离、回调／stop 顺序、应用及核心首因，以及关闭、通知挂起时 `BUSY` 和 join 后的 native quiescence。`send` 拒绝与 `poll` 闸各自标注受控条件。
- 独立 Ubuntu 合同执行 537 项，289 项通过、248 项跳过。Linux／Windows 各通过八次匿名管道 CLI 检查，分别用前一供应 `ef332b1` 和修复供应 `fde5910` 检查 help、version、capabilities 和非法全局预算路径。

## 原始收据

固定供应与消费的原始命令、摘要和 SDK 身份见[续审修复](validation-35-review-repair.md)。以下补充路径相对于 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。

| 收据 | SHA-256 |
| --- | --- |
| `35-blocked-diagnostic-fde5910-gated/report.json` | `a261ec2619219085ca5233d982b058e3e2c1f668e020383dd0ecdefb4c675aa8` |
| `35-late-sigint-fde5910/report.json` | `a4580b9cb84d54c6c0e43d8de757f5541fe0f5cfde7f11bade5bf2c2282e1553` |
| `35-windows-blocked-fde5910-final-diagnostic/report.json` | `1c7efaaff961d6dfe3b484b9a9ae0e6580f409f57d1c32cb571b07fbe7de64c5` |
| `35-windows-blocked-fde5910-invalid-budget/report.json` | `a420b9efe8e81f280222ad623d3bcae50db90faadb37395d7c0566e9f337da2a` |
| `35-signal-acceptance-fde5910/legacy-linux.json` | `389846feb871e21c7e5e19cf3b8e7161a6c2432c3f4c44a971421b4899e6e79c` |
| `35-signal-acceptance-fde5910/legacy-windows.json` | `411de3e07e590e097e1fb4a12629b2de8eeecee0094df5c779687a5f1c3ce642` |
| `35-signal-acceptance-fde5910/windows-default-raw/report.json` | `380c2f5574d22e7cbab9760c27f0d86a16d2a1eaf5082bb50349dba208c49ebd` |
| `35-signal-acceptance-fde5910/oracle-windows-default-raw/report.json` | `0aea3f9ad2c1fb92b3c09c1111c7f89b738e1ab31c39bcdeaa3c50e8e53ed316` |

以下独立验证原件相对于根工作区 `out/qaplet-m3/reviews/continuation-20261129/`。

| 收据 | SHA-256 |
| --- | --- |
| `contracts-35-fde5910-independent-store.log` | `f4576c9146d7f5353a344ab5261e4e4fc0637a635a8a9a187dbe94c00d4fd4b2` |
| `35-direct-pipe-posix/report.json` | `bfb77b35cdfd2f8d8631c7166a29b5f62e47b98dca44244cf50ddfd47be9fb1b` |
| `35-direct-pipe-nt/report.json` | `5f972a925a9ec623baf3dc894f0ea83e7f7c79ecbdea7dd53d0780c61dba9256` |

现已本地接收 01–33、35、36 共 35/48 票。第 34、37、40 票继续实施，第 38 票等待第 37 票，第 41 票等待第 34 票。其余原生宿主、实际 64 KiB 页、耐久、严格证据和发布门禁待验。
