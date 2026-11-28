# 14: ESM/CJS 双向互操作

**What to build:** 同步 require(ESM)、TLA 图拒绝、CJS namespace/静态导出/特殊导出及 builtin 导出同步可差分。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q11、Q15、Q34
**User stories:** US-026、US-027、US-028
**Contract coverage:** B09、B21
**Acceptance coverage:** AC-M3-02、GX-04

## Acceptance criteria

- [x] require(ESM)支持同步静态整图，直接/间接TLA图均ERR_REQUIRE_ASYNC_MODULE，不能阻塞等待或偷偷绕过依赖图判定。
- [x] ESM导入CJS的default/namespace、静态named与reexports按明确的固定Oracle语法/组合清单验证，包括循环和先后加载。
- [x] 特殊ESM字符串导出'module.exports'及对应require结果纳入清单；不从运行后对象枚举伪造live named bindings。
- [x] syncBuiltinESMExports按其声明更新已支持导出；普通require.cache替换本身不暗中同步全局/ESM，node:绕过规则仍成立。
- [x] 模块/源码额度、失败分类、稳定身份和实际持有计费沿用已有合同；普通interop错误不能恢复已触发的核心终止。
- [x] 新增识别/引擎行为若需要补丁，显式版本化输入/recipe并保存差分与旧回归责任，不能静默升级或删除反例。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：仍not_started并等待12。有限原版参考21组×CJS/ESM roots×Linux/Windows共84个完成driver，各宿主116项公开观察/21项捕获负向；固定flags、清理Node环境键、子进程PATH仅指向固定Node目录、三路常规文件、15秒限时均明示。索引 `out/qaplet-m3/14-interop-exploration/evidence-index.json`（`b1f1e6c10c4b4de9f674dc76e7fa40e7b265070bcd7fda069ea08202806ba5ac`）封存822项文件及报告。实际固定Node为merve1.2.2原生C++20 lexer，来源/许可已固定；纯JS cjs-module-lexer2.1.1只取得原包并验证SRI，未选择或执行QuickJS/语法一致性。静态CJS names/reexports不能用运行后枚举代替；require(ESM)需在执行前检查整个静态图TLA，不能执行后看Promise或偷drain jobs。Namespace/default/module.exports/require facade、缓存与builtin同步的实测组合见原件；唯一root-profile差异为sloppy CJS忽略namespace赋值、strict ESM抛TypeError。109项canonical引擎与16项repo/lock输入未改，无产品/原生编译/SDK/新输入晋级或本票通过。

2026-11-19：12与19均已接收声明范围；fresh implement_14_interop从已验集成基线8ea4374正式领取本票，独立工作树按Q5／Q47／Q53公开接缝实施。原DAG与Status不变；既有原版探索及8-patch源码准备不当作产品成绩，lexer／新增引擎输入仍须显式选择、版本化及实际验证。编译供包窗口由root协调；父M3和正式门禁保持未完成。

2026-11-27，基于包含已接收 15 号票的固定产品源码完成 [输入晋级](../14-input-promotion.md) 和 [普通双宿主验证](../14-ordinary-validation.md)。Ubuntu 供应固定为 `4ccbb90cec9743d0ac55d33784e987c89ae10b0f`，Ubuntu x64 和 Windows x64 使用同一 CLI 与包外 C APE。普通证据索引封存于本票工作树 `out/qaplet-m3/14-ordinary-handoff-4ccbb90.json`。独立审查、集成接收及更广平台门禁待完成。

2026-11-27，独立审查发现的 require 文件身份、混合循环、reexport 判型和分阶段回滚问题已修复并两宿主复验。新的普通供应固定为 `f40f2e5ec879d1ec17b91c8765a84ba3e9975c81`，包含已接收的第 20 票。固定可执行 manifest、公开 C 额度及源文件改写、M0/M1/M2 定向连续性和各自原件见 [复审修复验证](../14-review-repair-validation.md)。待独立复审及接收。

2026-11-28，经独立 Standards 和 Spec 复审，以 `90fb5968287d6497ea8a56602d42ec9b53b3e88e` 无快进合入。Ubuntu 和 Windows x86_64 在同一 Ubuntu 供应上完成声明范围，`local_complete=true`。内嵌 NUL 导出名差异、执行中 ESM 缓存可见性差异和显式删缓存后 typeless `.js` 改写重判型差异留有原始证据。更广的 Node 兼容及正式门禁待各自验证。见[合入验收](../validation-14-merge.md)。
