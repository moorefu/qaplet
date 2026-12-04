# 08: Path 与 WHATWG URL

**What to build:** 提供声明的双平台 path/URL 辅助；当前实例 cwd、UTF-8/file URL、UNC/盘符边界可差分。

**Blocked by:** [07 实例 process 视图与 OS 身份](07-process-instance-view.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q13、Q36、Q37
**User stories:** US-097、US-098
**Contract coverage:** B10、B19、B20、B22
**Acceptance coverage:** AC-M3-06、AC-M3-07、GX-04

## Acceptance criteria

- [x] 实现 basename/dirname/extname/format/parse/isAbsolute/join/normalize/relative/resolve/toNamespacedPath、posix/win32及sep/delimiter。
- [x] 提供 WHATWG URL/URLSearchParams 构造/访问器/标准查询迭代及 fileURLToPath/pathToFileURL，包括声明的 windows 选择。
- [x] 当前实例 cwd/per-drive 视图与显式平台风格区分；真实 Windows UNC/盘符/根相对和 POSIX 路径、file URL 转换通过相应公开case。
- [x] 严格UTF-8、百分号/分隔符/NUL/字符边界与非法类型错误按声明和Oracle验证，不静默替换字符；原始Buffer路径、legacy/Blob URL不支持。
- [x] 单路径UTF-8 32KiB与原生总额约束首次接入即执行，预检和实际OS拒绝分开，不把上限当作OS接受保证。
- [x] 辅助函数的返回值、错误通道、全局/模块导出和能力/类型保持一致，不改变旧模块URL策略。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：07最终独立修复及实际07＋09＋10组合经两轴零发现复审，以c8dab572合入并在63d0c390完成根验收。本票由fresh实施者从该已接收基线领取；沿用Q5／Q47／Q53及既有实例视图/有限预算/错误/实际退役边界。已有Path/URL原版探索及候选解析器有限可行性仅作输入，不自动晋级依赖选择或本票通过；正式选择需固定完整来源、闭包、许可证和精确已知差异。

2026-11-18：完整候选经两轴独立审查后，由fresh独立工作树修复P3私有globals重复及P2旧Unicode CLI输入损坏，并闭合新增URL配方列表的Windows排序拒绝。最终95aca890源码由Ubuntu供应；Windows/Linux两项受影响公开CLI、完整SDK包检查及457项严格有序配方守卫实跑通过。Runtime CLI/头/双架构库与原e916字节相同，旧执行保留原身份与范围；额外Linux开发生成器精确Acorn换行pin拒绝原样保留。见[修复与验证记录](../validation-08-review-fix.md)。本票仍in_progress，待fresh两轴复审及根验收，不签发父M3或未运行平台完成。

2026-11-18：完整实现候选的固定配方源码为 `e91626e2d75b0843e3ab57f6d544d2552425178a`，包括当前实例 Path、真实 WHATWG URL 私有图及其来源/许可证、所选 file helpers、导出/类型、有限预算和耦合所有权。已合入当前集成 `2f3aa6d`；独立两轴审查与父级验收仍待根代理处理。实施与逐项证据范围见[本票独有记录](../validation-08.md)；Status/Execution state 暂保持领取状态。

2026-11-18：fresh merger从干净8f9ab84集成保留完整两轮[审查聚合](../review-08.md)，将最终候选866c6e1以004525c7无快进合入；完整Standards 0／Spec 0后完成主raw/Git/index/冻结输入、457配方／966快照／329分发／300 SDK成员及索引核验，Ubuntu主入口和适用一致性／七合同通过。本票声明的Path/WHATWG URL、file helpers、来源/类型/有限预算/错误/实际退役范围completed，Status仍ready-for-agent；实际95aca89供应及旧e916执行各保留自身身份。见[根合入验收](../validation-08-merge.md)。12与26直接前置现已接收，两票仍not_started；父M3、五平台、实际64K、耐久、严格证据、旧M2和发布门禁未完成。
