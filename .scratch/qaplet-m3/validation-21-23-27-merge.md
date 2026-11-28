# M3 第 21、23、27 票合入验收

## 组合与复审

集成基线为 `49c7120995d08d6e5c2c1d01e8f28ee65403a392`，Ubuntu 供应绑定组合产品 `cc78447d0d2ad3f7539416c139c77b32d38a9cf6`。三次组合保留候选历史。第 23、27 票合并时按组合能力矩阵重新生成能力与版本头文件。第 23 票的文档跟进 `ad0d690f3ce9179e39a3738b5d35b30eddd1dfd2` 以 `80987bd304dac5b551454fdb21d8878a2f110e90` 合入组合工作树，仅修改该票验证文档。

[原复审与公开反例](review-21-23-27-continuation.md)的基线为 `041eb7c003273d69a7cfc3257ab5dbd62b016d9b`。重新核验了原审查和修复跟进的十二个独立 packet。根目录为 `out/qaplet-m3/reviews/continue-041eb7c/`。

| 票 | 原审查头 | 修复跟进范围 | 组合所用候选 |
| --- | --- | --- | --- |
| 21 | `6883c40` | `6883c40…26bdfd8` | `219e50f`，含 `26bdfd8` 的供应记录 |
| 23 | `1e58c9c` | `1e58c9c…9f37cec` | `9f37cec` |
| 27 | `e84aa6a` | `e84aa6a…a74775a` | `a74775a` |

组合上的 process、Stream、文件内建嵌入源及能力／版本生成一致性复核通过。Git 差异的空白检查仅报告两个固定 QuickJS 补丁的空行上下文标记。按原锁保留补丁字节。

## 各候选的本地执行

第 21 票在 `26bdfd8` 使用具名退出及异常钩子，绑定四项拒绝事件回归的能力证据。[跟进验证](21-review-followup-validation.md)记录两端各 6 项仓库 fixture、32 项保留 fixture 的固定 Node v24.21.0 对照、6 项能力及不支持选项负测、13 项检查点、28 项强退出、12 项自然结束回归，以及各 10 项公开包外 C 和 3 项独立受控故障。真实 worker 被持有时，Runtime close 后仍有 1 项 operation、2 字节和 1 个 worker，零等待 quiesce 超时且 destroy 返回 BUSY。放行且实际退役后归零，destroy 成功。

第 23 票在 `9f37cec` 用私有队列避免读取时触发应用修改的 Array species，解码额度按保留文本和待完成的解码状态计，支持直接调用 `Readable(options)`。两端同一 CLI 通过两项固定 Node 对照及一项产品预算检查，同一包外 C APE 验证低限下的计费、超限后读取以及 stop 和直接 close 后的退役。Linux 的 Writable 回归 43 项、TypeScript 6.0.3 零诊断及 12 项能力合同通过。首次包外 C 消费因未提供显式 loader 停在执行前，Linux 重放使用锁定 loader。显式 `Readable.call(receiver, options)` 返回新实例的兼容差异已登记。见[定向复验](validation-23-readable.md#审查修复的定向复验)。

第 27 票在 `a74775a` 验证 callback／Promise 的异步文件与 FileHandle、未知编码回退与奇数长度十六进制错误通道、逻辑 fd 的混合同步／异步准入，以及 FIFO 短读、受控分配失败和物理退役。两端各 6 项固定 Node 差分通过。Linux 包外 C 执行普通持有和 Abort、短读预算、混合 fd、增长分配失败、原生分配失败及引擎堆失败共 6 项。Windows 执行原生分配失败和引擎堆失败两项，另四项原生 FIFO 相关用例在该宿主为 `not_run`。

| 原件（位于 `out/qaplet-m3/`） | SHA-256 |
| --- | --- |
| `21-followup-validation-26bdfd8/root-replay-audit.json` | `7508564b99a59e16b55c1254dfe23f838acdb1e9aa2d266802551bc9d9e8a92a` |
| `23-sdk-9f37cec/sdk-build.json` | `96899c6d95e86fd24de973bcd41c463dca45279aa6df7b86504e01bab21630fb` |
| `23-linux-cli-9f37cec/report.json` | `f378bdde6192213442ad759da69792a79efa4024234ea1a97acc093f1ce53585` |
| `23-windows-cli-9f37cec/report.json` | `9d5e01817747a700f91e2c8ce1f3bf139bd0f8d8a89e557ddfa12ef9710e92a6` |
| `23-review-repair/c-linux-x64/report.json` | `1292892a166a44ca52206564c44dc2af1dad93f01ea7c31bff8f4d9c9cd04807` |
| `23-review-repair/c-win-x64/report.json` | `ef24548d6e830ed38438351706c2b73175fa43439f7f40b6e05b395623b224d9` |
| `23-writable-linux-replay-9f37cec/report.json` | `4647b190b10d820aadaa47f98f454f63a4a7d6e3a40b0f816af6de8ddf92e0c0` |
| `27-review-repair-handoff-index.json` | `8cddcb320af4fe9c947bad72d7f747ceb9eece5e15aaa82ccb62a90d3af9d184` |

## 组合供应

Ubuntu 供应以组合产品的独立源码快照构建，使用物理仓库根 `.cache/`。在 `out/qaplet-m3/compose-21-23-27-staging-audit.json`（SHA-256 `7456a0e2b8a5403e38278b43ede72e87d68de9abcb4b667a07be81043a5c1c37`）复核 1,799 个冻结源文件、1,075 项 SDK 配方、873 项分发文件、872 个 ZIP 成员及 CRC，并核验第 27 票索引中的 468 个文件。记录也包含十二份 packet 的身份。各候选原件继续使用各自的源码与供应标识。

| 对象 | SHA-256 |
| --- | --- |
| 组合输入 ID | `582eedb28bb05bf0d2882088955613b74ebccfb534ae208ff7c140c217f0ec8b` |
| 组合配方 | `33db5a5d96be60609ceda3ee8845e248656659a9ec74a5e1fafd56090c688f50` |
| SDK | `f87e29ed48a5cecbd9da168b8fa6225e7fbc94887d7a7717705592d9a72679f1` |
| SDK ZIP | `3ac1a77801b9a02a8b18d065b9ca2a79b68aa628e30eeff43efa162f888c4f64` |
| CLI APE | `39bc8512a876cbb15484f807557d8d43d0e7de366142045fe788759c84869d6c` |
| C Host APE | `cdb2a212fd7f5909ded8a11f1fcb37c7256ff63b181bf6f0859203c3fac83588` |
| 供应收据 `compose-sdk-cc78447/sdk-build.json` | `a19728b6f566e298fb53cfcaee2559178dc5172b1ee9eab5bb3bc2273389dc91` |

## 组合产品定向重放

Ubuntu 22.04 WSL x86_64（4 KiB）和 Windows x86_64 消费 `cc78447` 的同一供应。原件及日志见 `out/qaplet-m3/compose-21-23-27-behavior-audit.json`（SHA-256 `956450c1fcd91b61136663e94648830c53602731b6fc12b042c67c47ffa36c5c`）。

- 第 21 票两端通过固定 Node 对照、能力与不支持选项检查、检查点、强退出、自然结束、包外 C 和独立受控故障。真实持有者在 Runtime close 后的 BUSY 屏障继续由包外 C 覆盖。
- 第 23 票两端各通过三项 Readable CLI 用例及包外 C 的预算和终结检查。组合 C APE 的 SHA-256 为 `f101a6bbc551291679e4b23eaf68070c9c29eb696f53e6ed5c33ef113d464a16`。Linux 的 43 项 Writable CLI 回归通过。首次两端 Readable CLI 使用了缺少版本子目录的 Node 缓存路径，在执行用例前退出。以已存在的 `.cache/node-oracle/v24.21.0/` 重放，原失败和通过报告分别保留。
- 第 27 票两端各通过六项 CLI 差分。Linux 六项 C 用例均通过，复验 FIFO 持有、低限短读、混合同步准入和实际关闭、三个分配失败路径。512 KiB 写入遭 Abort 后，仍可从 FIFO 读出 131,072 字节。Windows 实跑两个独立分配失败用例，四项 FIFO 用例为 `not_run`。
- Ubuntu 固定快照预检、嵌入及能力生成一致性和 12 项能力合同通过。

## 第 27 票能力查询跟进

独立 Spec 跟进无 P0–P2，P3 指出混合逻辑 fd 的可恢复 EBUSY 尚未出现在公开查询。固定产品 `3d6d076a28feb2c6cf5b2a73ab94609565643657` 增加能力条目和[原 Linux C 证据绑定](27-capability-evidence.json)。挂起期间同步调用即时拒绝，游标和描述符可继续使用。同步关闭成功前完成物理关闭。两端以该次 Ubuntu 供应执行公开 `capabilities --json` 和异步字符串写入冒烟，确认完整矩阵匹配、相关 API 描述和证据范围。查询中的行为证据仅声明已通过的 Linux x86_64 FIFO 用例。该次两个宿主的查询执行与 `cc78447` 的行为重放分别保留。

本次 SDK 配方保持 1,075 项输入，较 `cc78447` 仅能力矩阵、能力生成头和版本生成头的三个摘要变化。复核 1,800 个冻结源、873 个分发文件、872 个 ZIP 成员及 CRC。最终合入 Git 和 index 的配方字节比对、原始工作区字节核验见 `out/qaplet-m3/compose-21-23-27-integration-audit.json`。

| 对象 | SHA-256 |
| --- | --- |
| SDK 配方 | `1b5a136a0970407316f231d159b926579d8ff24ee2327b9c38afff41bc44320a` |
| SDK | `f99d7c8dba64b7d418e435e3f97a9701dd5ae6cd73d0caa8a2c6bb1e31301b72` |
| SDK ZIP | `cee819a2b2ecd2cf97f32e0fe5146fe9d0cd4984906893e126e9e4e2898d8c88` |
| CLI APE | `054e3be31081148944480cf4682428454a9899b82b627283e8d2e5db6402c3b3` |
| 供应收据 `27-capability-sdk-3d6d076-root/sdk-build.json` | `c41fbb3121e08ad44ec1413d240f015bf064a7dca4102d99e55aa419deaf5973` |
| 核验 `compose-21-23-27-metadata-audit.json` | `906654d1fc7a1936e805742ae4be1b2cf8c53d9317436d992fa097d5fbd5cd9f` |
| 查询 `27-capability-query-3d6d076/linux-x64/report.json` | `5106f266aa8496a523ae63bf5b4d6cf16e52e61e3111e9b08c9bbecab68a32c4` |
| 查询 `27-capability-query-3d6d076/win-x64/report.json` | `d18c0129739658f4e8c452b5266fe15b43107f66667544fda0b5287e3594b10e` |

## 接收范围

第 21、23、27 票的声明本地范围为 `local_complete=true`，Execution 为 `completed`，Status 为 `ready-for-agent`。当前 25/48 票完成本地接收。第 24、29、30 票满足直接前置。其余原生目标与实际 64 KiB 页为 `not_run`，正式 M3、耐久、严格证据、旧 M2 欠项与发布门禁待验。 `formal_complete=false`，`release_ready=false`。
