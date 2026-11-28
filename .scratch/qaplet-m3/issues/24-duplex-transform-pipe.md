# 24: Duplex、Transform 与管道连接

**What to build:** Duplex/Transform/PassThrough、pipe/unpipe、双侧 HWM/队列、半关闭及错误顺序可运行。

**Blocked by:** [22 Writable 背压与有限队列](22-writable-backpressure.md)、[23 Readable 消费、解码与迭代](23-readable-decoding-iterator.md)

**Status:** ready-for-agent
**Execution state:** in_progress
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q23、Q30
**User stories:** US-071、US-072、US-073、US-075、US-076、US-078
**Contract coverage:** B13、B22
**Acceptance coverage:** AC-M3-05、GX-05

## Acceptance criteria

- [ ] Duplex/Transform/PassThrough类与继承身份、自定义核心hooks、pipe/unpipe可组合真实Readable/Writable双向流。
- [ ] 独立readable/writable objectMode/HWM与encoding/decodeStrings/defaultEncoding、allowHalfOpen、autoDestroy/emitClose/signal按声明验收。
- [ ] 半关闭、转换错误、回调、end/drain/destroy的Node偏序和重复终结/解绑行为可差分，不将destroy记成排空。
- [ ] 双侧硬队列与实例对象/字节/条目总额同时约束；一侧满或取消不泄漏另一侧队列/监听，接受前硬限拒绝不变core FAILED。
- [ ] 共享backing/队列按实际持有计费，未退出原生操作保留必要引用；关闭后迟到数据不能运行JS或命中复用资源。
- [ ] 全局/内建导出/Stream类型、相应选项与能力/类型同源，未选WebStream等面保持未支持。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-28，从 `cdc630d` 在 `codex/qaplet-m3-24` 的独立工作树领取。首份半关闭 fixture 和 Ubuntu／Windows x86_64 原件位于 `out/qaplet-m3/24-duplex-tracer/`。固定 Node v24.21.0 的类身份、`end` 中最后一笔写入、回调、`finish`、`close` 轨迹在两端一致。组合供应 `cc78447` 在构造 Duplex 时失败，作为实施红线。
