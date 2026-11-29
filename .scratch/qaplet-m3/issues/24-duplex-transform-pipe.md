# 24: Duplex、Transform 与管道连接

**What to build:** Duplex/Transform/PassThrough、pipe/unpipe、双侧 HWM/队列、半关闭及错误顺序可运行。

**Blocked by:** [22 Writable 背压与有限队列](22-writable-backpressure.md)、[23 Readable 消费、解码与迭代](23-readable-decoding-iterator.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q23、Q30
**User stories:** US-071、US-072、US-073、US-075、US-076、US-078
**Contract coverage:** B13、B22
**Acceptance coverage:** AC-M3-05、GX-05

## Acceptance criteria

- [x] Duplex/Transform/PassThrough类与继承身份、自定义核心hooks、pipe/unpipe可组合真实Readable/Writable双向流。
- [x] 独立readable/writable objectMode/HWM与encoding/decodeStrings/defaultEncoding、allowHalfOpen、autoDestroy/emitClose/signal按声明验收。
- [x] 半关闭、转换错误、回调、end/drain/destroy的Node偏序和重复终结/解绑行为可差分，不将destroy记成排空。
- [x] 双侧硬队列与实例对象/字节/条目总额同时约束；一侧满或取消不泄漏另一侧队列/监听，接受前硬限拒绝不变core FAILED。
- [x] 共享backing/队列按实际持有计费，未退出原生操作保留必要引用；关闭后迟到数据不能运行JS或命中复用资源。
- [x] 全局/内建导出/Stream类型、相应选项与能力/类型同源，未选WebStream等面保持未支持。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-28，从 `cdc630d` 在 `codex/qaplet-m3-24` 的独立工作树领取。首份半关闭 fixture 和 Ubuntu／Windows x86_64 原件位于 `out/qaplet-m3/24-duplex-tracer/`。固定 Node v24.21.0 的类身份、`end` 中最后一笔写入、回调、`finish`、`close` 轨迹在两端一致。组合供应 `cc78447` 在构造 Duplex 时失败，作为实施红线。

2026-11-28，实施候选从集成基线 `6f11b5b` 冻结为 `6320f7f528d722811596ddb43e9d1098c9fe06ca`。单个 Duplex 共用一个 Stream 归属记录，两侧的字节和条目额度独立。Transform 和 PassThrough 在可读侧背压下控制写入续接。pipe/unpipe 在目标结束、出错或关闭后清理连接监听器。

Ubuntu 以根工作区缓存完成 114 条供应命令。Linux x64 和 Windows x64 使用同一份 APE 字节，各通过四项固定 Node v24.21.0 的公开差分、43 项 Writable 回归和三项 Readable 回归。原始半关闭 fixture 保留 978 字节，使用已接受供应的红线和新供应的绿线均保存在索引中。Windows 的 TypeScript 6.0.3 严格检查、Ubuntu 预检和 12 项能力合同均通过。

包外纯 C 消费者在 Ubuntu 只使用封存 SDK 的公开头文件和 archive 编译。Linux x64 和 Windows x64 执行同一 C APE，观测了硬限拒绝、共享 backing、监听器回退、两侧持有、stop、直接 close、quiesce 和 destroy。补充用例在实例仍有余量时触发两侧各自的硬限。普通限额拒绝后 Runtime 保持 OPEN。关闭后队列、backing、监听器和引擎字节归零，迟到 timer 未作 JS 交付。

固定 Node 在显式销毁一条仅因可读背压而停住的 Transform 写入时，可以在 close 后保留该写入。Qaplet 以 ERR_STREAM_DESTROYED 结算并归还写队列额度。实测两端都保留此前已接收的可读数据，均未发出 drain 或 finish。该差异保存在能力矩阵和独立原始回放中。

证据索引为 `out/qaplet-m3/24-validation-6320f7f/evidence-index.json`，SHA256 `29ca51fb4e62f6b4c8dd7c5dbb26370cfdacc918a39bea31e3701f9ffc152419`。SDK recipe、SDK 聚合、CLI APE 和包外 C APE 身份分别为 `a2f52f7f953de27ae93509b5878253696be496557a7681d242270e09f127379a`、`b1936a5765cb157b856c161044d9e0133e0480ed271f5f1dcfe1f3be2eebde08`、`366f3bf0fae1c5eb88fa41694d9494e96187ca5860f5f2bc5b1c6c98b526c9f4` 和 `bddff4a0f731417c7093ead4577f3a775a5220da2bfc092e4331de1788885349`。本票没有 npm 输入。其他宿主、64 KiB guest 和新受控引擎注入保持未运行。候选交回独立审查与集成。

2026-11-28，独立审查发现保留 128 个带有 UTF-8 不完整字节的已关闭 Duplex/Transform 对象后，原候选拒绝下一次构造。冻结修复源码为 `08e601d93962204f6114dfd3ecf3cedf431f1a15`。Duplex 在销毁开始时归还未形成可读文本的尾部字节和条目。已入队的可读数据与尚未结算的写入继续按各自的持有时间计费。关闭后调用 `setEncoding()` 仍可处理已入队数据，转换产生的不完整尾部不再占用队列额度。

Linux x64 和 Windows x64 使用 Ubuntu 生成的同一份 CLI APE，各匹配五项固定 Node v24.21.0 公开差分，并通过 43 项 Writable 回归和三项 Readable 回归。包外纯 C 消费者使用同一份 SDK 在 Ubuntu 编译，两个 x64 宿主消费同一 C APE。低限额采样验证了尾部额度释放、可读文本保留、未完成写入继续计费、写入结算后释放 Stream 对象，以及对已关闭 Duplex 进行编码转换后的对象释放。

独立回放也覆盖销毁后显式调用 `push(null)`。固定 Node 的 Duplex 和独立 Readable 均能把 UTF-8 尾部以替换字符读出。Qaplet 的 Duplex 延续销毁后拒绝迟到 EOF 的规则，只读到销毁前形成的文本。Qaplet 的独立 Readable 和固定 Node 的 Readable 结果一致。

证据索引为 `out/qaplet-m3/24-review-repair-v2/evidence-index.json`，SHA256 `b979ebfa1493fd7dcb262a943e343dc2a8ca8defbfb0878bb65c4e3cdfa8bee6`。SDK recipe、SDK 聚合、CLI APE 和包外 C APE 身份分别为 `735422ffde031a8e2c5d3a7c533899ad62aed13af07287c9d9705fcf330dce80`、`997a96bebc9fc9252383c3667557e56c24fee4c09254364ab060ecd9b26511b1`、`c8647d0211f53f923929a3220e81b9a69545a40b8a77df08ada8a2c37bbb580e` 和 `9a160b1ba8cee5ae641f310310ef2095c2b232542a0a755e1be3c99adc1edd50`。本次修复没有 npm 输入。其他宿主、64 KiB guest 和新受控引擎注入保持未运行。修复交回独立审查与集成。

2026-11-29，独立 Standards／Spec 审查均无阻塞项。两份固定材料位于 `out/qaplet-m3/reviews/continuation-20261129/24/`，复核了修复索引的 20 项原件及摘要。交接候选 `577bac50e16b14d07eabab821ecbf514459a5fdf` 在冻结产品 `08e601d93962204f6114dfd3ecf3cedf431f1a15` 上仅追加本票 Comments，经 `f1f1186aef93146fcd66c73ec78d44025be174db` 无快进合入，合入树与交接候选完全一致。双宿主 CLI 和包外纯 C 成绩归属冻结产品。包外 C 证明实际持有的 JS 队列及其预算和退役，Duplex 沿用现有 Stream 归属记录。声明本地范围已验收，第 25 票直接前置已满足。正式 M3、其余原生宿主、实际 64 KiB、耐久、严格证据、旧 M2 欠项及发布门禁待验。
