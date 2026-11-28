# 23: Readable 消费、解码与迭代

**What to build:** read/push/pause/resume/setEncoding、字节/object 模式和 async iterator 可用，分块/限额/销毁可验。

**Blocked by:** [06 EventTarget 与 Abort 组合取消](06-event-target-abort.md)、[09 Buffer 构造、文本与共享 backing](09-buffer-text-backing.md)、[16 nextTick 与可续接 Node 检查点](16-nexttick-checkpoints.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q23、Q29、Q30
**User stories:** US-071、US-072、US-073、US-076、US-077、US-079、US-084
**Contract coverage:** B13、B20、B22
**Acceptance coverage:** AC-M3-05、GX-05

## Acceptance criteria

- [x] Readable核心hooks、read/push/pause/resume/setEncoding、字节/object模式与async iterator在公开fixture中可用；pipe连接由24补齐。
- [x] 跨块Unicode/编码解码、EOF/暂时无数据/错误、同步/异步生产与消费、destroy/close按Oracle分别验证。
- [x] 各适用HWM与公开长度单位遵Oracle，不能把字符串长度当实际字节额度；慢消费者有有限背压，不无限累积。
- [x] Stream128、每侧1MiB或256项、实例8MiB/4096项及backing/JS堆总额共同执行，超限接受前拒绝，无静默截断。
- [x] iterator正常/提前结束/错误/Abort及signal选项符合声明终结责任；stop/close之后没有用户交付或访问已释放Context。
- [x] 内部native分块/quota不凭空增加JS回调或重排已声明检查点，实际存活别名/未退役数据不提前免账。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-28，在 `9f37cec` 完成队列原子性、实际保留解码数据计费及 `Readable(options)` 修复。Ubuntu 与 Windows x86_64 通过定向 CLI 和包外 C，本地兼容差异及旧失败均见[定向复验](../validation-23-readable.md#审查修复的定向复验)。

2026-11-28，组合 `cc78447` 在两端通过 Readable CLI 与包外 C 回放，Linux 通过 43 项 Writable 回归。完成声明本地范围，后续流组合按第 24、25 票推进。见[合入验收](../validation-21-23-27-merge.md)。
