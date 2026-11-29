# 25: pipeline 与 finished 终结责任

**What to build:** callback/Promise 组合流正常/错误/Abort 可用，区分销毁链与取消等待，验证默认和显式 cleanup。

**Blocked by:** [24 Duplex、Transform 与管道连接](24-duplex-transform-pipe.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q23、Q30、Q44
**User stories:** US-079、US-080、US-081、US-082
**Contract coverage:** B13、B20
**Acceptance coverage:** AC-M3-05、GX-03、GX-04

## Acceptance criteria

- [x] callback与Promise pipeline/finished可组合真实管线，覆盖成功、读/写/转换错误、提前结束与重复完成竞争，各自保留声明错误通道。
- [x] pipeline Abort销毁相应链并传播结果；finished Abort只取消等待、不销毁底层流，两者用相同资源场景证明责任区别。
- [x] finished默认cleanup=false保留Oracle所需监听，显式cleanup及残留监听数量/时序可观察；不能用自动removeAllListeners伪通过。
- [x] 销毁、半关闭、end、drain、回调和error/close偏序按Oracle，取消不是数据排空，不回滚已发生I/O。
- [x] 组合对象/监听/队列仍受Stream128、监听256/4096及队列/native总额，已逻辑完成但未物理退役保留必要存储。
- [x] stop/FAILED/close不通过运行用户回调/finally清理，迟到完成只处理原生责任，类型/能力与实际实现匹配。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 24 票已完成声明本地验收，从集成基线 `71b1da4` 领取。固定 Node v24.21.0 与第 24 票供应的双宿主公开红线保存在 `out/qaplet-m3/25-pipeline-tracer/`，覆盖回调组合及显式 finished 清理。

2026-11-29，候选实现 `489b3e0eb70165ee8a6ae23d8345d0cefc2fc187` 基于最新集成 `ffd329b` 完成定向验证。`node:stream` 提供回调 `pipeline` 和 `finished`，`node:stream/promises`、bare 别名和 `stream.promises` 提供同一组 Promise 接口。组合沿用已声明的 Stream 类、管道背压、实例 Stream 限额与监听预算。显式 `finished` 清理按固定 Oracle 顺序移除 Stream 监听，回调清理后的 AbortSignal 单次监听在信号触发时退休。管线结束与在途写入存储退休分别结算。

Ubuntu 以主工作区缓存完成冻结 SDK 的 114 条供应命令。Linux x64 和原生 Windows x64 消费同一份 CLI APE 字节，各通过三项组合差分、原始回调 tracer、五项 Duplex 差分、43 项 Writable 和三项 Readable 回归。固定 Node v24.21.0 的组合比较包括读写和转换错误、提前关闭、回调次数、监听顺序、AbortError 形状及实际写入的文件字节。Windows 上通过 TypeScript 6.0.3 严格检查和 12 项能力合同，仓库预检通过。

包外 C 使用冻结 SDK ZIP 中的公开头文件及两种架构的库，在 Ubuntu 独立编译并验证链接成品，Windows 重放相同字节。受控预算与终结用例覆盖拒绝前零传输、监听回滚、流链上限、停止等待后的监听退休、管线 Abort 后的逻辑完成和活跃写入存储、请求停止、dispatch 耗尽进入 FAILED 及直接关闭。CLI 实际文件结果和受控 SDK 证据分别保存。

证据索引为 `out/qaplet-m3/25-validation-489b3e0/evidence-index.json`，SHA256 `49b13832a4f9372c04c5d41996b3542afb0e8e929871755daf4d44491ca4563f`。SDK recipe、SDK 聚合、CLI APE 和包外 C APE 的 SHA256 分别为 `ed71a8a57ee125f68e02e27b162bd492179fb03e9edee6cf8fbf793a4059dbc5`、`3ec5fc2956d712192b6d9bc2a42df32d9b46f5215a07ad3ff2e33f37514feef3`、`e12919d211a5cc9217cfb86f04b77c9d9d935a527a62ac564b299a21bca24ecb` 和 `4e7b046e1fedc811e902396c7d7a244afdf6f25b670c942c08bfa12c2b10efe8`。索引引用冻结源、原始命令、原始日志、红线与清理记录，所在目录保留重放脚本。本票没有 npm 输入。Darwin、原生 arm64、ARM64 64 KiB guest、新增引擎分配拒绝注入、远端 CI 和发行门禁未运行，能力保持 `partial`。候选交回独立审查与集成。

2026-11-29，固定组合 `032c6b2` 通过两轴复审、固定 Node 差分及 Ubuntu／Windows x86_64 包外 C 验收，以 `5285d54` 合入。见[合入验收](../validation-25-29-merge.md)。
