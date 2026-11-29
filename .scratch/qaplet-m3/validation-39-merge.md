# M3 第 39 票合入验收

2026-11-29，集成基线 `17bef379b2689f231e0990c04864d4bdec7faf7b` 以 `5e45ef03ba411a647ebb9b7eb8a257a42dbea40c` 无快进合入候选 `b81749a735aa8fe9478f3098f249ced97e39865e`，两者树相同。Ubuntu SDK／CLI 固定供应来自 `6dedcd9418d5c920761edb987f1e32ca9724d1d6`。配方对照覆盖 1,202 个供应路径，候选差异为两个内建模块测试夹具与 `scripts/sdk_capabilities.py`。双宿主的包外修订测试使用 `b81749a` 夹具字节。

- 复验 `39-3815265`、`39-6dedcd9`、`39-b81749a` 的六份 Standards／Spec 材料，均通过 `scripts/review_packet.py verify`。最终两轴均无发现。材料均在 `out/qaplet-m3/reviews/continuation-20261129/`。
- Linux／Windows x86_64 实际页均为 4 KiB。同供应验证 B22 的 45 行记录、10 MiB 拥有堆下 alias 入队和退役、严格 TypeScript、CLI／SDK 能力查询及 21 项内建注册。Windows 受控 copy 读失败保留 NTSTATUS，recursive remove 的 `NtOpenFile`、`NtQueryDirectoryFile`、`NtSetInformationFile` 三路分别保留 `ntstatus/-1073741790`、shim errno 13 与对应 JS `EPERM` 字段，并复验解除拒绝后的实际退役。
- 原封存的旧注册列表失败、早次 File C 空 stderr 条件失败，以及 `6dedcd9` 首次隔离合同的 synthetic CI-reuse freshness 失败均有独立原件。`6dedcd9` 同提交隔离复跑通过。`b81749a` 最终独立 Ubuntu 合同执行 537 项，289 项通过、248 项跳过。供应、复跑入口和原始输出见[预算、错误与能力实跑记录](validation-39-budgets-errors-capabilities.md)。

| 独立复核原件（`out/qaplet-m3/reviews/continuation-20261129/`） | SHA-256 |
| --- | --- |
| `39-independent-exact.json`（十份原件的大小与摘要均已复核） | `4c5d1804f89eeede8f53f6d8f4738ccd48a7a21480339d304cdbfe6baef2657f` |
| `39-b81749a-recipe-comparison.json` | `86ba09a6467936d4316b9658864f16d15484c71a584ebcc602b0d3288c5682ea` |
| `contracts-39-b81749a-independent.log` | `116535bcac432c47ef19b33bdf43bda3732fd58a6b0fc80daec40fb32a109706` |

第 39 票完成声明本地验收，累计接收 01–41 共 41/48 票。第 42 票已解锁，负责核验包含修订夹具的可搬迁供应。其余原生平台、实际 64 KiB 和长期耐久由后续门禁覆盖。
