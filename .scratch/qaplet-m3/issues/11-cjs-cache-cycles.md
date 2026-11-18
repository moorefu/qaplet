# 11: CJS 文件加载、循环与可变缓存

**What to build:** 显式 CJS 文件及相对 require 可运行；循环先缓存、失败重试、cache 注入替换删除和 builtin 覆盖规则可验。

**Blocked by:** [04 内建发现、能力查询与真实 API 形状](04-builtin-capability-discovery.md)

**Status:** ready-for-agent
**Execution state:** completed；本票已审 CJS 组件与监督修复合入，原供应验收保持组件范围。
**Pending:** 05/06/11 新组合配方、shared default 与 CJS constructor-value 接缝须另行实现、独立审查、供应及复验；正式平台/耐久门禁保留原范围。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q8、Q9、Q33
**User stories:** US-018、US-022、US-023、US-024
**Contract coverage:** B08、B09、B21、B22
**Acceptance coverage:** AC-M3-01、AC-M3-02、GX-05

## Acceptance criteria

- [x] 显式CJS文件和本票声明的相对文件require形成公开可运行闭环，提供相应包装/模块元数据；完整package判型和包解析由12/13扩展。
- [x] CJS执行前缓存以支持循环部分导出；普通失败只移除当前项，修复后可重试，成功依赖/副作用不回滚。
- [x] require.cache普通项读/插入/替换/删除与成功模块删除后重读可验，bare builtin覆盖及node:绕过按Oracle；不暗改全局或已绑定ESM。
- [x] 执行缓存与配置/ESMjob分层，不把所有缺失统一永久负缓存；核心终止不因重载恢复。
- [x] 单源码4MiB、源码缓存32MiB、模块256及原生元数据总额约束有效；无持有缓存/source可回收，逃逸对象/未退役记录仍计费。
- [x] 错误/导出/能力和旧冻结ESM隔离可验，不提供ESM图回滚、卸载或假热更新。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：CJS 实现已提交并固定产品源 `298614c6a8204ab4be51fc47a6b075b8a304c889`；Ubuntu 供应、包外公开 C、同字节 Windows、两端固定 Oracle 五场景及 engine 回归的实际原件见 [validation-11.md](../validation-11.md)。独立两轴及根接收尚未完成，[实现审计观察](../11-implementation-audit.md)仍待根协调者评估；因此本票保持 in_progress，不以局部通过关闭父规格或未跑平台。

2026-11-18：按根协调者要求修正原审计中的 native 扫描、未证明 close 的共享 native 容量与首个 ERRNO 域/值，并修正 root dirname 分隔符。最终产品/配方固定 `3b49aac5e8e264bd666d0115feec3d688e673fa3`；最终 Ubuntu 供应、包外公开/受控 C、同字节 Windows、双端原 fixture Oracle、受控 POSIX root-path 正负闭环及相关回归见 [validation-11-final.md](../validation-11-final.md)。受控 close 负例保持 cleanup-incomplete/destroy BUSY；Windows drive-root 与正式未跑平台没有晋级。实现待独立两轴及根接收，本票仍为 in_progress。

2026-11-18：新的独立实施者修复首次两轴的五个必修问题：FIFO 非阻塞打开、首个 realpath ENOMEM latch、dot-prefixed bare request 分类、Oracle 后代 writer 退役与保留输出预算。最终冻结源 `addd5d9ed320898322d825b16da2430fd2b4e7b3`；公开 red→green、Ubuntu 供应/包外 C、同字节 Windows、双端原版 Oracle、root metadata、156 项 supplied 回归及监督器完整自测见 [validation-11-review-fixes.md](../validation-11-review-fixes.md)。输出临时落盘的 polling overshoot 与最终严格 prefix 保留分开报告；close 负例仍 cleanup-incomplete/destroy BUSY。本分支已合入根集成 `dd9bff7` 的纯文档进展，等待独立复审与根接收，仍为 in_progress。

2026-11-18：修正 delta Standards P2：未知 POSIX 进程组观测不再当作零后代签发成功，无法证明清理时 complete 保留 null。新工具固定 `6020188`；全 171 项产品配方 raw 字节核验相同，复用原 `addd5d9` SDK，独立绑定新工具身份并完成 Linux/Windows 监督合同和原五场景 Oracle 对照。四个受控未知观测 red→green、稳定有界日志、原件/命令及保留清理范围见 [validation-11-proc-observation.md](../validation-11-proc-observation.md)。等待独立复审与根接收，保持 ready-for-agent/in_progress，不关闭父 M3。

2026-11-18：最终交接 `50eb592` 经独立两轴零新增发现，由新鲜 merger 以 `cada15a34d79676f533865eda04c1b5dd5dd0c04` 无快进合入。本票组件范围 completed，Status 保持 ready-for-agent；两原供应保留原身份，合并配方尚未供应/执行，cross-module constructor/shared-default 接缝仍待新的组合实现和复验。Ubuntu 主入口及逐项供应/源码 delta 见[组件合入记录](../validation-11-merge.md)。12 仍等待 08；父规格与未跑平台未关闭。
