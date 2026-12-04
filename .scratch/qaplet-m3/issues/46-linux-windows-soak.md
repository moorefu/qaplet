# 46: Linux/Windows 混合长测

**What to build:** 两端各10000混合生命周期＋1小时 OPEN 单应用 idle/load/cancel，固定基线并最终完成清理。

**Blocked by:** [42 可搬迁 CLI/SDK 与包外 C 应用](42-relocatable-sdk-c-host.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q50
**User stories:** US-139
**Contract coverage:** T05
**Acceptance coverage:** AC-M3-08、AC-M3-09、AC-M3-10、AC-M3-11、GX-10

## Acceptance criteria

- [x] Linux/Windows Full各消费固定供应字节，实际执行额外10000次Node混合生命周期和至少1小时OPEN单应用idle/load/cancel交替。
- [x] 小时场景使用合法保活令牌/资源，跨driver延续同一未最终完成应用并最终退出；不复用FINISHED Runtime伪造单应用长测。
- [x] 固定warmup、资源基线和混合资源/取消负载，实际次数/时长/raw日志单列；各实际屏障后资源无累积泄漏并完成native回收。
- [x] 纯idle进入真实等待不短轮询忙转，load/取消覆盖有限背压/活跃账本/物理保留；CPU/RSS/延迟作为带环境测量，不编造统一阈值。
- [x] stop/exit/失败及五秒主动清理到期情况独立观察，外部timeout/强杀不是成功清理；原件含source/recipe/SDK/消费者/OS等身份。
- [x] 本票不替代各平台1000+100或M8的24h发布soak；输入修订后不得复用旧字节长测冒称当前通过。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票按父规格对应正式门槛验收；缺必需目标/原件不得标完成。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-08：恢复因磁盘空间中断的已确认48票发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29：消费 #42 冻结的 `e559ef4` SDK，在 Ubuntu WSL2 Linux x86_64 与原生
Windows x86_64 各额外完成 10,000 次混合 Node 应用生命周期，并分别在一个
OPEN 应用上实际运行 3,601.122 秒与 3,600.386 秒的 idle/load/cancel。四份原件
经两端只读联接通过，所有应用正常退出并验证原生清理。另行完成普通退出、stop、
失败和五秒主动清理到期的原生／受控分轴验证。后续原生矩阵发现需修复的 warning 行为，修订供应后需重新验收适用场景；正式 Cross/Full CI 待授权。
旧供应的完整边界、输入身份和原件链接见 [46 本地验证](../46-node-endurance-validation.md)。

2026-11-29，固定 `48b9423` 重新验收本地 Full 工作负载。Ubuntu WSL2 和 Windows x64 各实际完成 10,000 次混合，两个单应用 OPEN 长测实耗 3,601.149 秒与 3,600.391 秒。四份原件均在两端通过只读复核，独立停止、失败和五秒清理到期场景也已实跑。第 46 票执行状态为 `completed`，正式 Cross／Full CI 仍待验。[当前供件和原件](../validation-48b9423-platform.md)

2026-12-02，Ubuntu WSL2 x64 和 Windows x64 各用第 52 轮冻结供应完成 10,000 次混合和至少一小时的单应用 OPEN 长测。四份原件已由两端独立回读。[第 52 轮供件及原件](../validation-46-round52-verified.md)
