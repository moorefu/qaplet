# 42: 可搬迁 CLI/SDK 与包外 C 应用

**What to build:** Ubuntu 供应自包含包，搬迁/离线/无运行时 Node/npm 消费同字节 CLI/SDK 与纯 C 示例。

**Blocked by:** [39 完整预算、错误与能力一致性](39-budgets-errors-capability-consistency.md)、[40 真实 Commander 文件 CLI](40-commander-file-cli.md)、[41 真实 Clack 配置向导](41-clack-config-wizard.md)

**Status:** ready-for-agent
**Execution state:** not_started
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q5、Q43、Q52
**User stories:** US-137、US-138
**Contract coverage:** B02、B24
**Acceptance coverage:** AC-M3-01、AC-M3-12、GX-01、GX-11

## Acceptance criteria

- [ ] Ubuntu构建并供应CLI/静态SDK/Node模式纯C示例，其他宿主消费同一供应字节；包内含必要Node内建实现、公开头/库、类型及能力信息。
- [ ] 在搬迁目录、离线且无运行时Node/npm依赖下，运行文件应用和包外纯C组合例；不能转调系统Node、依赖源码工作目录或隐藏安装。
- [ ] 包外C证明显式三路映射/ignore、Host Module/事件、实例查询/结果以及close/quiesce/destroy与宿主继续存活；不需要私有引擎头或Context。
- [ ] 第三方应用仍按文件/node_modules供应；Commander/Clack固定输入身份与产品/SDK依赖分开，不提前要求QJB或应用APE。
- [ ] 缺文件/坏包/错版本/不兼容ABI与不安全映射的负向消费正确失败，原件摘要、source/recipe、消费者和实际运行输入可追溯。
- [ ] 交接固定可供43–46共同消费的产品/SDK/fixture快照与能力声明，记录Linux/Windows实际local_complete及缺失正式范围；最终字节变更须重验适用消费者，不能改旧原件身份。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。
