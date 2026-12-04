# 38: 混合资源终止与两阶段关闭

**What to build:** 满队列 stop、强 exit/失败、close/quiesce/destroy 及五秒清理以混合资源验证，无 JS 清理续行和提前释放。

**Blocked by:** [18 活跃账本、总期限与 performance](18-active-budget-performance.md)、[21 普通异常与拒绝事件](21-exception-rejection-events.md)、[25 pipeline 与 finished 终结责任](25-pipeline-finished.md)、[29 文件 Stream 与 fd 所有权](29-file-stream-ownership.md)、[35 保留信号身份的 CLI/SDK 路由](35-signal-routing.md)、[37 execFile 超时、取消与输出上限](37-execfile-cancel-maxbuffer.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q18、Q29、Q41、Q42、Q44、Q51
**User stories:** US-014、US-055、US-069、US-070、US-083、US-084、US-104、US-109、US-110、US-112
**Contract coverage:** B03、B04、B05、B06、B17、B20、B22
**Acceptance coverage:** AC-M3-05、AC-M3-08、AC-M3-09、AC-M3-10、AC-M3-11、GX-01、GX-02、GX-03、GX-04、GX-05

## Acceptance criteria

- [x] 以timer、work、文件流、stdio、直接子进程与宿主事件组合验证饱和：业务256槽/1KiB FIFO与NO_HANDLER/超大/QUEUE_FULL拒绝不影响stop、信号、可靠完成和回收。
- [x] 原生操作接受前预留完成/数据容量；发布后wake故障保留已接受返回并独立报控制故障，检查为空到入睡无丢唤醒。
- [x] stop与事件接受/领取、取消与完成两种先后均验证；请求方只发布/唤醒，owner确认STOPPED/FAILED即取消并启动child回收，无需等close。
- [x] 强exit后无用户续行，SDK stop/FAILED/close不执行exit/beforeExit/jobs/finally；普通应用码与核心首因/清理错误分开，首次原因不被后续覆盖。
- [x] PENDING/终止/最终完成均可合法幂等close，CLOSED不复活；quiesce仅CLOSED，0检查/有限等待可重试，未quiescent destroy为BUSY。
- [x] 至少一个真实执行者仍运行的负向例证明userdata/缓冲/记录/容量保留到物理退出；迟到完成和generation复用不访问Context/UAF，外部生产者撤下/join责任明确。
- [x] 自然输出等待实际写入和owner回调，显式exit/取消不冒称drain；TTY恢复与CLI累计5秒native主动等待耗尽独立报告失败，不能unsafe destroy。
- [x] 共享native16MiB/操作8MiB/128操作、引擎64MiB与各子限额按实际屏障计费；RSS/内核栈/控制句柄非零不伪造为操作泄漏或已全部清零。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 37 票完成本地验收。本票已从 `ae441b2` 在 `codex/qaplet-m3-38` 独立领取，开始混合资源与两阶段关闭验证。

2026-11-29，以 `86ec187` 合入并完成 Linux／Windows x86_64 声明本地验收。两端以同一包外 C Host 各通过八项。真实执行者保留用例在释放前保持 `CLEANING` 和 `BUSY`，释放后经 quiesce 核对物理退役。第 39 票已解锁。见[第 38 票合入验收](../validation-38-merge.md)。
