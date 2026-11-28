# 27: 异步文件与 FileHandle

**What to build:** callback/Promise 文件读写与 FileHandle 操作可用，in-flight close、Abort/部分副作用与 worker-owner 责任可验。

**Blocked by:** [06 EventTarget 与 Abort 组合取消](06-event-target-abort.md)、[16 nextTick 与可续接 Node 检查点](16-nexttick-checkpoints.md)、[26 逻辑 fd 与同步文件读写](26-logical-fd-sync-files.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q24、Q31、Q44
**User stories:** US-085、US-087、US-089、US-090、US-094、US-096
**Contract coverage:** B14、B20、B22
**Acceptance coverage:** AC-M3-06、GX-03、GX-04

## Acceptance criteria

- [x] 提供open/read/write/close的callback以及Promise open返回FileHandle；FileHandle.fd/read/write/close/stat与高层readFile/writeFile/appendFile的callback/Promise声明重载可用。
- [x] 真实短读写、position/当前cursor、Buffer/编码和实际返回计数按Oracle；已有fd/handle传入高层API不代关。
- [x] FileHandle.close等待在途责任，逻辑关闭与物理退出分开；迟到完成、重复close、跨Runtime/失效token不访问已关Context或复用资源。
- [x] 异步FS共享work/I/O128、worker2/辅助最多4与既有总预算，worker不运行JS，输入接受时复制/保存当前env/cwd/path视图。
- [x] fd64、整文件8MiB、路径32KiB、操作8MiB/native16MiB与JS backing额度共同执行；逻辑取消或保留结果不提前免账。
- [x] Abort/取消/完成竞争只结算一次，不承诺回滚OS副作用；callback/Promise错误通道、字段与普通失败后复用可验。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-28：从集成提交 `a554360913b784d06e1c70dcae92535f1d30a945` 在 `codex/qaplet-m3-27` 领取。沿用 Q5／Q47／Q53 的公开 CLI、包外纯 C 与固定 Node Oracle 接缝，构建供应在 Ubuntu。

2026-11-28：完成实现候选 `bd934b4d50b1d47e8a693531be671186790b3871` 的 Ubuntu 固定输入供应。Linux／Windows 各四个公开差分通过，包外纯 C 在 Linux 验证真实在途读、低额度及活跃 Abort 的部分字节与实际退休。见[实施验证](../validation-27-implementation.md)。维持 `in_progress`，等待独立复审和根集成接收。

2026-11-28：组合已接收的14后冻结产品 `455395d7c07fc8cd2cdb6296086f69ab9ec5cb85`。Linux／Windows 各五个固定差分通过，包含 FS 和 FS Promises 的模块身份及命名导出同步。Linux 包外 C 重验 owner、真实阻塞与 Abort 部分结果，另保留 native calloc 拒绝与 engine heap 拒绝的首因及清理证据。见[组合验证](../validation-27-implementation.md#composition-with-accepted-esm-and-commonjs-interoperability)。维持 `in_progress` 等待复审与接收。

2026-11-28，`a74775a` 修复字符串写入编码、FIFO 额度与分配失败、以及混合 fd 的游标和关闭准入。组合 `cc78447` 两端各通过 6 项固定 Node 对照，Linux 通过 6 项包外 C，Windows 通过 2 项受控 C，另 4 项 FIFO 用例为 `not_run`。随后的 `3d6d076` 验收公开能力查询对可恢复 EBUSY 和物理关闭的说明。接收范围及分开保存的供应身份见[合入验收](../validation-21-23-27-merge.md)。
