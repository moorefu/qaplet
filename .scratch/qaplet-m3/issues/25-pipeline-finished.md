# 25: pipeline 与 finished 终结责任

**What to build:** callback/Promise 组合流正常/错误/Abort 可用，区分销毁链与取消等待，验证默认和显式 cleanup。

**Blocked by:** [24 Duplex、Transform 与管道连接](24-duplex-transform-pipe.md)

**Status:** ready-for-agent
**Execution state:** in_progress
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q23、Q30、Q44
**User stories:** US-079、US-080、US-081、US-082
**Contract coverage:** B13、B20
**Acceptance coverage:** AC-M3-05、GX-03、GX-04

## Acceptance criteria

- [ ] callback与Promise pipeline/finished可组合真实管线，覆盖成功、读/写/转换错误、提前结束与重复完成竞争，各自保留声明错误通道。
- [ ] pipeline Abort销毁相应链并传播结果；finished Abort只取消等待、不销毁底层流，两者用相同资源场景证明责任区别。
- [ ] finished默认cleanup=false保留Oracle所需监听，显式cleanup及残留监听数量/时序可观察；不能用自动removeAllListeners伪通过。
- [ ] 销毁、半关闭、end、drain、回调和error/close偏序按Oracle，取消不是数据排空，不回滚已发生I/O。
- [ ] 组合对象/监听/队列仍受Stream128、监听256/4096及队列/native总额，已逻辑完成但未物理退役保留必要存储。
- [ ] stop/FAILED/close不通过运行用户回调/finally清理，迟到完成只处理原生责任，类型/能力与实际实现匹配。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 24 票已完成声明本地验收，从集成基线 `71b1da4` 领取。固定 Node v24.21.0 与第 24 票供应的双宿主公开红线保存在 `out/qaplet-m3/25-pipeline-tracer/`，覆盖回调组合及显式 finished 清理。
