# 16: nextTick 与可续接 Node 检查点

**What to build:** CJS/ESM/回调中的 nextTick/Promise/queueMicrotask 顺序正确；小配额续接和 host:/qaplet:* 混用不插入假阶段。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q12、Q20、Q38
**User stories:** US-043、US-044
**Contract coverage:** B07、B20、B22
**Acceptance coverage:** AC-M3-08、GX-07

## Acceptance criteria

- [ ] 独立nextTick队列在CJS顶层、ESM顶层、普通回调与Promise/queueMicrotask上下文中符合固定Oracle相对顺序。
- [ ] 每推进合计256个nextTick/jobs、32交付、256KiB I/O；用小公开quota强制跨调用续接，证明未插入假检查点、I/O或新阶段。
- [ ] nextTick/jobs/交付计入不可跨driver重置的累计账本，无限链可受限终止；精确活跃时间和总deadline由18补齐。
- [ ] host:/qaplet:*保留其输入/资源语义，外部ready进入声明I/O-ready类别并执行Node检查点；旧M2调度保持。
- [ ] 业务事件FIFO、饱和拒绝与stop独立控制路径保持；关闭/FAILED后不领取用户jobs，不让待办持有关闭Context并产生UAF。
- [ ] 声明错误/拒绝检查点与后续21组合可扩展，不能用旧四类轮转或native64KiB分块改写Node可观察交付。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：仍not_started并等待12。有限原版参考以显式CJS/ESM相同源码、固定三flags和常规文件stdio，在Linux/Windows各通过40个因果模式；441项原件及源快照见 `out/qaplet-m3/16-checkpoint-seam-exploration/evidence-index.json`（`508ab3dceaf8f28199bfa05b28de1b66c4d776fde74ddf9c13c802e4bb826cc2`）。只读接缝建议为私有持久TICKS/JOBS/REPORT续接，双队列未结束不能插入新交付/假检查点，driver返回不重置累计账本。追加澄清在 `out/qaplet-m3/16-checkpoint-seam-exploration-v2/evidence-index-v2.json`（`ff0ad44b3b68bd0c5f51b0df5420067561d99184040c2167d7f384601e06fd42`）：本次回调检查点完成、根Promise仍pending、根累计账本保留、已完成owner handoff可退役是独立事实；不要将所有旧交付数据绑到整个根完成。执行者实际退出/join及native quiescence仍分别核对。原note/seal保持原字节，无新产品实现、包外C小quota运行或依赖解锁声明。

2026-11-19：12完整第四轮独立两轴零发现并以2c51b22cfe69af061b4193808b0e4ff7b06f6594验收，本票直接前置已接收。由fresh上下文implement_16_checkpoints从该已验集成基线领取nextTick／queueMicrotask与可续接检查点，独立分支／工作树，Execution为in_progress而Status仍ready-for-agent。沿用Q5／Q47／Q53、首次资源预算／错误／能力／真实退役、Ubuntu供应与固定Oracle同fixture边界；参考探索不晋级为产品结果，最终交接前合入最新集成。

2026-11-19：本票实现与实际验证交root独立审计，产品／fixture／recipe源 2f923e574702f81110866d8c820af931a410aa37；两宿主固定Node CLI各13、包外C各21、Abort各14、formats Linux33／Windows35、既有SDK Linux235／Windows234＋optional symlink privilege blocked，Ubuntu全检查527／248原条件skip＋C bootstrap完成。完整身份、8条pre-exit消费者链、默认Host多对象／UNKNOWN旧events临时path、真实sealed成员及所有红／routing／A-B原件见[16交接事实](../16-validation.md)与分层索引SHA acf061cd41f7f045b3beb8440d7ad0f54df1cc54088e9fa52adf3ec01a95b30d。Status ready-for-agent／Execution in_progress，验收条款与父要求不改，等待root完整fresh双轴及合并接收；未跑平台／正式M3／发布不晋级。

2026-11-19：完整候选8061f78（产品2f923e5）在固定7462基线、8提交／57完整非journal变更的fresh独立两轴审查均零发现；见[16完整审查聚合](../review-16.md)。分离packet与正文隔离在派发前验证，两轴仅静态审查，不新增执行成绩。等待fresh merger完成根合入验收，本票Execution仍in_progress，Status／原要求／DAG不变。

2026-11-19：fresh merger以4b22c12a9faec48bcb8110c0511c8a12ce691b6f无快进接收完整候选8061f78b9e842701c64593d980533b2cd454e80f，完成[根合入验收](../validation-16-merge.md)。682项MAIN raw/index/Git/候选/产品/冻结recipe及1227冻结源、503 SDK组件、531 ZIP成员一致；Ubuntu普通入口、生成一致性和七项能力合同通过。两轴原聚合／候选完整journal／规划原文及旧证据身份保留。本票声明范围Execution completed、Status仍ready-for-agent；17／18／22／23／27／28仅解锁未领取，13／19仍in_progress，父M3及正式门禁不晋级。
