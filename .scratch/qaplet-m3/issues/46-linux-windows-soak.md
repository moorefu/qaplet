# 46: Linux/Windows 混合长测

**What to build:** 两端各10000混合生命周期＋1小时 OPEN 单应用 idle/load/cancel，固定基线并最终完成清理。

**Blocked by:** [42 可搬迁 CLI/SDK 与包外 C 应用](42-relocatable-sdk-c-host.md)

**Status:** ready-for-agent
**Execution state:** not_started
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q50
**User stories:** US-139
**Contract coverage:** T05
**Acceptance coverage:** AC-M3-08、AC-M3-09、AC-M3-10、AC-M3-11、GX-10

## Acceptance criteria

- [ ] Linux/Windows Full各消费固定供应字节，实际执行额外10000次Node混合生命周期和至少1小时OPEN单应用idle/load/cancel交替。
- [ ] 小时场景使用合法保活令牌/资源，跨driver延续同一未最终完成应用并最终退出；不复用FINISHED Runtime伪造单应用长测。
- [ ] 固定warmup、资源基线和混合资源/取消负载，实际次数/时长/raw日志单列；各实际屏障后资源无累积泄漏并完成native回收。
- [ ] 纯idle进入真实等待不短轮询忙转，load/取消覆盖有限背压/活跃账本/物理保留；CPU/RSS/延迟作为带环境测量，不编造统一阈值。
- [ ] stop/exit/失败及五秒主动清理到期情况独立观察，外部timeout/强杀不是成功清理；原件含source/recipe/SDK/消费者/OS等身份。
- [ ] 本票不替代各平台1000+100或M8的24h发布soak；输入修订后不得复用旧字节长测冒称当前通过。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票按父规格对应正式门槛验收；缺必需目标/原件不得标完成。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-08：恢复因磁盘空间中断的已确认48票发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。
