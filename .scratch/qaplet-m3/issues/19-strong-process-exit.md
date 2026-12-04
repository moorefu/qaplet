# 19: process.exit 强终止传播

**What to build:** 宿主存活且纯 JS 不续行；覆盖 async/Promise/catch/finally/嵌套 exit，必要引擎补丁与输入显式版本化。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q4、Q18、Q42、Q51
**User stories:** US-042、US-053
**Contract coverage:** B03、B06、B20
**Acceptance coverage:** AC-M3-08、GX-06、GX-12

## Acceptance criteria

- [x] process.exit仅结束当前应用，CLI转换外部退出，包外C证明嵌入宿主和其他Runtime存活；正常路径同步exit、跳过beforeExit。
- [x] 同步/嵌套、async/IIFE、Promise executor/then、catch/finally覆盖纯JS续行观测，保证终止不被Promise拒绝包装吞掉。
- [x] exit钩子抛错/嵌套exit的次数、顺序与最终结果按固定Oracle单列；不靠仅拒绝后续Host mark证明纯JS未执行。
- [x] 采用实际可证明的专门传播机制；当前SDK stop/单次uncatchable标记不足时必须修复，不能转调宿主exit或降低已确认合同。
- [x] SDK stop/FAILED/close不执行用户退出钩子，不恢复核心首因；终止传播与普通JS异常/拒绝可区分。
- [x] 必要QuickJS补丁显式版本化，固定输入/recipe并保留旧回归与适用M0/M1/M2重验责任；独立引擎probe和公开产品case分别绑定身份。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：依赖未解锁，仍not_started。有限原版参考与独立引擎调查保存在 `out/qaplet-m3/19-exit-exploration/index.json`（SHA256 `05719a83ac03e0b9e022d75221800d218f6494f07355a2fa9845b3da1b163c19`）：固定Node两宿主15组stdout与退出码一致，普通exit不续行；exit监听器抛错可被外层捕获并续行/再次退出，嵌套exit及exitCode修改另按实际Oracle分支保存。原版canonical QuickJS与仅加trace的拥有副本27对结果一致，uncatchable及持续interrupt在短async/Promise链仍发生纯JS续行；具体异常转拒绝接缝和async调用者已定位，不能只依靠Host mark拒绝证明终止。532项原件、109引擎文件与119来源身份核验，93命令均实际wait/reap；保留受限WSL失败及独立timeout监督器canary。未选择传播补丁、未改共享引擎/锁/产品，不是公开SDK或本票验收；未来仍须覆盖module/TLA、异步生成器、重入和资源终止等未探测分支。

2026-11-19：12在2c51b22完成声明范围验收，本票直接前置已接收。由fresh implement_19_strong_exit领取并与13／16独立工作树并行推进，Status仍ready-for-agent，Execution为in_progress。先前原版／引擎探索只作参考，实际传播补丁、纯JS续行负测、多Runtime宿主存活与新普通供应须另行证明；最终合入最新集成，不新增依赖或触发CI／推送。


2026-11-19 candidate：普通 source `5da9ce3e14384cfb288400edf20ccfcaa36e2eaa` 完成强终止传播、accepted16组合、公开CLI28／C26两宿主与same-ABI weak8＋Coreweak5纯JS存储敏感性闭环；最新集成c103仅docs合入，产品inputs不变。完整source/recipe/SDK/ZIP/CLI/Host/input、235/45/68及12/26/16定向、实际13链接链、M0因果范围、负清理和旧失败均见[19-validation](../19-validation.md)。唯一当前证据 `out/qaplet-m3/19-final-evidence/index-v2.json` SHA256 `dcc3c0bf9a228860431fb4bd3fbdf8a4cdc76c4b81c67e7f9a3a61a18b1efef0`；全部自有执行实际reap，独立audit树排除。仍ready-for-agent／in_progress，等待根fresh FULL Standards／Spec及fresh merger，不勾验收或外推未运行平台。

2026-11-19：完整c103→a4ed fresh两轴均已返回，见[根审查聚合](../review-19.md)。Spec为0发现，Standards为0规范违反／1项非阻断P3重复callback错误策略建议。交fresh上下文收拢共享owner-side exception策略，随后重新固定完整范围两轴复审；当前不合入／不接收，Execution仍in_progress，旧输入／成绩保持各自身份。

2026-11-19 repair candidate：owner借用exception策略在execution集中，四adapter及相同旧pending-job owner路径保留core-first检查与各自JS值/交付所有权。新普通source `4ca040ad805c15220aaaa04c67b82f1990bc9807` 完成两host exit/16/26公开C及CLI、12formatCLI、weak8/Coreweak5、235与一次native check；完整身份、9新链接链、旧grade边界及actualreap见[repair validation](../19-review-fix-validation.md)。新layered入口 `out/qaplet-m3/19-review-fix-evidence/index.json` SHA256 `28bc8136dd57abbe6eaf23920de827a48f13175252ceb6cddf06eeac8d4ba5ad`，当前13464项/722861780B双遍核验；latest accepted MAIN ed8已显式合入。仍ready-for-agent/in_progress，不勾验收，待根新完整两轴与fresh merger。

2026-11-19：修整后完整ed8→4f68经fresh两轴复审均零发现，见[根复审聚合](../review-19-repair.md)。范围含完整18 commits／74 nonjournal／八补丁及actual compiled engine，非helper delta；两轴无新增产品执行。交fresh merger合入并核验实际MAIN及SDK／输入／生命周期范围，完成前Execution仍in_progress，Status和AC[ ]不变。

2026-11-19 root acceptance：完整候选4f68经fresh Standards 0／Spec 0，以0080c2d955ed32efdd51f561ddc924ab7d4f1c19正常无快进合入。716项MAIN raw/index/Git/候选/产品/冻结recipe及533 SDK／562分发／561 ZIP核对，Ubuntu12条适用主入口含7能力合同通过；18 actual engine inputs、9 C链／24对象／64 archive members及9 Windows images同字节。见[根合入验收](../validation-19-merge.md)。仅本票声明local范围completed并勾AC，Status仍ready-for-agent；原4ca执行与旧5da/M0成绩各保留source身份，缺失元数据和weak expected red不写cleanup成功。01–12、16、19、26已接收；13／17／18仍in_progress，14／15仍not_started，20仍等17。父M3与正式平台／64K／耐久／严格证据／发布门禁未完成。
