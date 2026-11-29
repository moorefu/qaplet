# 39: 完整预算、错误与能力一致性

**What to build:** 核对全部默认值、子额/总额、错误通道/首因及矩阵/查询/类型一致性；跨模块负测无漏项。

**Blocked by:** [10 Buffer 数值读写](10-buffer-numeric.md)、[13 包解析、条件与配置缓存](13-package-resolver-cache.md)、[14 ESM/CJS 双向互操作](14-esm-cjs-interop.md)、[15 JSON 模块与缓存桥接](15-json-module-cache.md)、[28 目录、元数据与文件变更](28-directory-metadata-mutation.md)、[31 util 与 console 实用闭环](31-util-console.md)、[34 readline 交互编辑与 keypress](34-readline-editing-keypress.md)、[38 混合资源终止与两阶段关闭](38-mixed-termination-close.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q20、Q29、Q44、Q45、Q46
**User stories:** US-013、US-039、US-069、US-070、US-131、US-132、US-133、US-134
**Contract coverage:** B02、B20、B21、B22
**Acceptance coverage:** AC-M3-01、AC-M3-02、AC-M3-03、AC-M3-04、AC-M3-05、AC-M3-06、AC-M3-07、AC-M3-08、AC-M3-09、AC-M3-10、AC-M3-11、GX-01、GX-04、GX-05、GX-08

## Acceptance criteria

- [x] 对照父规格B22全部45行资源/行为默认逐项登记责任票与实际case，配置0取有限默认、非法/溢出组合拒绝，Node合法0/Infinity不能免除硬限。
- [x] 组合检查count、byte、元数据与所属总额，Buffer/Stream重叠不增加总预算，native子额包含于16MiB；低公开额度验证预检拒绝后可用。
- [x] 共享backing/存活别名、C保留结果、逻辑取消/交付但物理未退役持续计费，真实退役后回基线；线程请求栈、内核/宿主存储和RSS单列。
- [x] 全部新增模块/选项的同步throw/callback/Promise通道及实际Node class/code/errno/syscall/path/dest按case核验，SDK保留原生域/值和安全有界诊断。
- [x] 真实分配拒绝/预算/控制故障即使被catch仍核心失败，两种记录顺序保留首次终止，清理不覆盖且CLOSED不复活。
- [x] 能力矩阵、CLI静态查询、SDK动态实例和类型覆盖每个声明方法/选项/profile/platform；缺失保持自然形状，未验不verified，不做整模块差异屏蔽。
- [x] 复核01–38的适用功能覆盖和正负边界，不把本票作为首次补预算/关闭安全的容器；遗漏真实可复验问题须在对应行为处修复并重验。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 38 票完成本地验收。本票已从 `e408546` 在 `codex/qaplet-m3-39` 独立领取。封存声明已复现 `QapletBuffer` 的严格类型检查问题，预算与能力一致性验证同步推进。

2026-11-29，以 `5e45ef0` 合入并完成声明本地验收。Linux／Windows x86_64 消费 Ubuntu 固定供应 `6dedcd9`，核对 B22 的 45 行、低额度共享 backing、原生错误与能力一致性。第 42 票已解锁。见[第 39 票合入验收](../validation-39-merge.md)。
