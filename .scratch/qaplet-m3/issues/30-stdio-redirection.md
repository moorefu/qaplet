# 30: Node 标准流与真实重定向

**What to build:** 文件/pipe/ignore 的显式标准流成为 Stream；统一异步写、自然排空/显式 exit 差异、借用状态和断管可验。

**Blocked by:** [20 自然完成、退出钩子与应用结果](20-natural-finish-app-result.md)、[22 Writable 背压与有限队列](22-writable-backpressure.md)、[23 Readable 消费、解码与迭代](23-readable-decoding-iterator.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q15、Q26、Q41
**User stories:** US-083、US-102、US-103、US-104、US-105、US-106、US-107、US-108、US-109
**Contract coverage:** B05、B17、B20、B22
**Acceptance coverage:** AC-M3-10、GX-03

## Acceptance criteria

- [x] SDK三路显式attach/ignore形成有效Stream，ignore为EOF/丢弃端点；文件/pipe/无效/不安全映射逐项验收，CLI重定向真实可用。
- [x] process标准流与内建/Stream实例身份一致；TTY/Console具体类与交互能力由32扩展，未实现能力保持准确partial。
- [x] 统一异步stdout/stderr队列处理任意二进制/NUL/Unicode、短读写、慢消费者、断管及末尾大输出；记录与Node平台同步矩阵的明确差异。
- [x] 自然完成等待已接受写入和owner回调交接；显式exit/同步exit钩子后不保证排空，取消/关闭不能记作drain或继续用户JS。
- [x] borrowed close保留宿主句柄及共享flags，不安全接入拒绝且创建失败回收完整；不从私有TTY探针推断真实stdin类型。
- [x] Stream/操作/native预算和控制容量独立于满业务队列，接受/完成责任不丢；待物理退出数据持续计费，清理错误与应用码分开。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-28，第 20、22、23 票已完成声明本地验收。本票首份公开对照保存在 `out/qaplet-m3/30-stdio-tracer/`。同一 fixture 在实际文件重定向、空 stdin 和有界监督下运行。固定 Node v24.21.0 在 Ubuntu 和 Windows x86_64 均输出预期的二进制 stdout、stderr，包含 NUL 和 UTF-8 字节。当前供应 `3d6d076` 在标准流实例身份检查失败。

2026-11-29，已复核 `6a1ed56` 的双宿主原件。正在补齐独立审查发现的 SDK pipe 映射与 CLI 清理期限验收，见[续审记录](../review-24-28-29-30-continuation.md)。

2026-11-29，审查补验在新组合 `e27035a` 重新构建并通过。合入 `53c6fd2`，完成声明本地范围。TTY／Console 交互类由第 32 票推进，正式平台和耐久门槛待验。见[组合验证](../review-24-28-29-30-continuation.md#30-组合验证)。
