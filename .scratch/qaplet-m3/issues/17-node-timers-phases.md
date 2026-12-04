# 17: Node timers 与阶段偏序

**What to build:** timeout/interval/immediate、句柄 ref/unref/refresh、Promise timers 和 Abort 工作，竞争按因果偏序验证。

**Blocked by:** [06 EventTarget 与 Abort 组合取消](06-event-target-abort.md)、[16 nextTick 与可续接 Node 检查点](16-nexttick-checkpoints.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q25、Q38
**User stories:** US-045、US-099、US-100
**Contract coverage:** B07、B15、B22
**Acceptance coverage:** AC-M3-08、GX-05

## Acceptance criteria

- [x] 全局/node:timers提供timeout/interval/immediate及clear，参数转换按Oracle；各句柄适用的ref/unref/hasRef及timer refresh实际可用。
- [x] Promise setTimeout/setImmediate与Abort、ref选项的声明子集工作；Promise interval迭代保持未支持。
- [x] 同批immediate FIFO、其中新增immediate下一轮及I/O内immediate-before-timeout成立；顶层竞争以允许集合/因果验证。
- [x] quota暂停续接原阶段/检查点，不能制造公平轮转或重置累计执行量；与nextTick/Promise和混合外部回调组合验收。
- [x] timer+immediate1024限额包含活跃/未安全回收记录，受native总量与句柄/操作总额约束；unref不取消、不提前归还容量。
- [x] 取消/到期/stop/close竞争至多一次结算，不为清理执行用户JS；实际分配/控制故障保留核心首因。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-19：本票仍not_started、依赖16未解锁，仅完成有界固定原版Node参考。索引 `out/qaplet-m3/17-timers-exploration/index.json`（SHA256 `a43ece9742b1a393904e7c056df85774af1d912b47c835da806abcdf7a51ffb8`），共享外部说明 `qaplet-m3-17-timers-exploration.md`。16组×CJS/ESM×Linux/Windows共64次实际执行，三flag及四项环境变量清理固定，全部退出0并完成监督回收；记录388项参考检查。顶层timer/immediate竞争保留宿主/格式差异，回调检查点及I/O后的因果偏序分开断言，覆盖已选参数、取消、ref/refresh/primitive/dispose和Promise/Abort分支。root核对327索引项、332个物理文件、20个固定Git blob及两宿主32份相同fixture，记录 `out/qaplet-m3/17-root-verification.json`。无Qaplet差分/验收；公开小quota续接、预算/真实OOM、stop/close/物理退役及其余平台等仍须本票实施，不由原版参考成绩替代。

2026-11-19：16在85c99ce9013356f8c13bbd513b907664b5410e02完成根验收，06／16直接前置均已接收。fresh implement_17_timers的只读准备现转为正式领取，独立分支／工作树从该已验集成基线推进Node timers与阶段偏序。Execution为in_progress，Status／原要求／DAG保持；沿用Q5／Q47／Q53、Ubuntu供应、原版同fixture、首次资源预算／首因与真实退休边界，既有原版研究不晋级产品成绩。

2026-11-19：首段公开callback facade红→绿完成，冻结产品14c62c2c69cfb009d203e8bb22203a2737bc2ab9，Ubuntu供应及Linux/Windows同字节identity单fixture对照通过；原115缺生成头的供应失败保留。因root需要审查槽，在producer/四个CLI子进程实际wait/reap后保存[partial恢复记录](../17-implementation-checkpoint.md)安全yield。未完成Promise/阶段/预算故障及全票验收，Status仍ready-for-agent、Execution仍in_progress，不供全票审查/合入。

2026-11-19：第二安全checkpoint按root审查容量要求yield。abb9参数/warning、651 Promise/Abort/ref三个公开fixture均已Ubuntu供应及Linux/Windows同字节Node对照实际通过，各producer/children均wait/reap；536/5d新增持久phase及矩阵/types仅source/preflight，尚未编译/执行，不冒充绿。详见[第二恢复记录](../17-second-checkpoint.md)及out17-second-checkpoint分层索引；C/预算故障/物理退役/最终组合验收未完成，Status ready-for-agent、Execution in_progress不变。

2026-11-19：第三安全checkpoint按root19审查容量yield；c2bc Immediate clear/派发前ref状态修复与既有四fixture，Ubuntu供应及Linux/Windows产品+固定Node共20子进程全0并实际reap。仅此五项成绩；借用/GC根/C预算故障/物理退休及完整types仍未完成，详见[第三恢复记录](../17-third-checkpoint.md)。Execution in_progress不变。

2026-11-27：固定最终候选 `41fea49` 经两次独立复审，以 `d8bfbe3` 无快进合入并完成声明的 Linux／Windows x86_64 本地范围。`5924091` 的广泛组合和 `41fea49` 的最终定向复验均保留各自供应与首次失败。Execution completed，Status ready-for-agent。正式平台、实际 64 KiB 页、耐久、严格证据和发布门禁待验。见[根合入验收](../validation-17-merge.md)。
