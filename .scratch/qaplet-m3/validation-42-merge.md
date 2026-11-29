# M3 第 42 票合入验收

2026-11-29，集成基线 `6351331b0368ee49612646c2e46142ecd514e9c4` 以 `3db73d34042c3bee7eb47624918e858d4c6b26de` 无快进合入候选 `d46c74c1db16a8e19b67eefbbf7481b00538ab79`。两者的树均为 `ea99a332ea68a7e868f27e003b820c177582e231`。

Ubuntu CLI、安装用静态 SDK 与内置文件夹具来自 `e559ef433e78275b27721786c6f25191239d3f6b`，生产配方 SHA-256 为 `54658bc72ced0b44a0125c9a69a3614170cfbbf697ce86ebe89f661a57219746`。1,205 项配方输入对照仅有已单独测量的 `a10eafc` 跨宿主重放入口差异，`d46c74c` 追加实跑记录。复验了三轮 `42-647b511`、`42-e559ef4`、`42-a10eafc` 的六份独立材料完整性，最终 Standards 与 Spec 均清除发现。材料位于 `out/qaplet-m3/reviews/continuation-20261129/`。

- Ubuntu 从解包后的公开输入编译包外纯 C Host。Linux／Windows x86_64 以同字节 Host 和 CLI 从搬迁目录各通过九项，两个宿主均实测 4 KiB 页。覆盖三路映射与 ignore、复制的 Host Module 和事件、队满、停止首因、实例查询和结果、close/quiesce/destroy。受控原生阻塞管道拒绝核实工厂回滚和句柄退役，宿主继续使用原句柄并创建新实例。
- Linux 的通用 Host、Commander 和 Clack 分别在隔离网络命名空间运行，仅启用 loopback，外部连接返回 `ENETUNREACH`，运行进程的有效 capabilities 为零。通用 Host 实际执行跟踪记录固定 loader 启动和零次 Node/npm 启动。Windows 使用原生 PE 与 Job 监督，搬迁消费者的 PATH 与 Node/npm 查找证据随原件保存，网络隔离为 `not_run`。
- 同字节 CLI 在两端各通过 12 项真实 Commander 对照。真实 Clack 在 Linux PTY／Windows 私有 Console 通过 9／8 项 CLI 对照，两端各通过 12 项包外 C 场景，实际提示等待均超过 31 秒。两端各通过 31 项 Buffer 夹具及 `Buffer.concat()` 公共回归。第三方应用按固定 npm 原包与文件树备料，Oracle 与运行输入各自有摘要。
- 七项物理封存包拒绝、CLI 缺入口与相对导入拒绝、ABI 整数类型合同，以及六份夹具对 21 份封存声明的严格 TypeScript 检查通过。独立 Ubuntu 合同在 `e559ef4` 执行 538 项，289 项通过、249 项跳过。Windows 的封存拒绝报告路径经原有 D 盘 junction 解析，报告摘要与原件一致。

| 已复核原件 | SHA-256 |
| --- | --- |
| `out/qaplet-m3/42-relocated-c-e559ef4/handoff.json` | `3508f82a089dc674586a5b30084b1f53035b0c229d11a80ea37e20c3399afc5c` |
| 交接清单中的 `qaplet-sdk.zip` | `d6a39c63b25f22f53b069f5b6047cf9495a72ac8353e1509aa6ed0f6696a5a7b` |
| 交接清单中的 `qaplet-node-example.com` | `32e83dd6f86260b563bd40410869f116efc3edc857c9ecef2f6ecd8112cd072d` |
| `out/qaplet-m3/42-relocated-apps-e559ef4/independent-index.json`（17 份原件的大小与摘要逐项复核） | `03fb288e5223785d5695740e3a6a234c810dcc7111b4403d24a23e6b8c31d1d0` |
| `out/qaplet-m3/reviews/continuation-20261129/42-a10eafc-recipe-comparison.json` | `7604fffdfc772713b9c977432b574b1aaf71e433c178a7cc8bafccedde09ac44` |
| `out/qaplet-m3/reviews/continuation-20261129/contracts-42-e559ef4-independent.log` | `ef961a67faec625e156e5a83f7794f7e59a7019bf903e10aaf9d7b8d1d4abe1a` |

第 42 票的 Linux／Windows x86_64 范围为 `local_complete`，累计本地接收 01–42 共 42/48 票。第 43–46 票解锁，固定产品、SDK、夹具与能力信息以交接清单为准。Linux ARM64、两个 macOS 架构、实际 ARM64 64 KiB、连续性、耐久及最终门禁待各票验收。[可搬迁供应实跑记录](validation-42-relocatable-sdk.md)保留命令与原始证据的入口。
