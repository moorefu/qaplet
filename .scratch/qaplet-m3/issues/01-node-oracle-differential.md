# 01: 固定 Node Oracle 差分闭环

**What to build:** 锁定原版 Node v24.21.0、flags 与运行身份；同 fixture 双端执行，差异/缺跑可判定。

**Blocked by:** None (can start immediately)

**Status:** ready-for-agent
**Execution state:** completed；固定原包/签名及 legacy 文件 CLI 差分闭环已验收；不表示 Node 模式 API、正式平台或 M3 完成。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q5、Q47、Q53
**User stories:** US-135、US-136
**Contract coverage:** T01／T04–T07 的对应测试/证据合同
**Acceptance coverage:** GX-09

## Acceptance criteria

- [x] 固定原版 Node v24.21.0，取得声明目标的原 archive，记录独立 SHA、签名取得/实际验证状态及来源；仅有发布页或 metadata 不能记为原包已核验。
- [x] 固定 module-sync 开、node-addons 关的 Oracle profile，记录 OS/arch/kernel/页大小/flags；先用既有可运行文件行为打通双端原始 fixture 的执行与结果读取。
- [x] 比较结果、存在的错误字段、退出/文件副作用及事件偏序；时间/竞争采用范围或允许结果集，路径根/PID/时钟仅逐字段明确规范化。
- [x] 以明确差异和缺任一端实跑的负向例证明 runner 不会假通过；not_run、运行失败和不匹配分别保留，逐 API/选项/profile/platform/case 登记差异。
- [x] Oracle 测试依赖与产品运行依赖分开；产品源码/recipe、fixture、Oracle archive 和 raw 日志独立绑定，64K 产品证据不借用 Oracle 页信息。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：01 implementer 已领取；基于 integration 679061c，在 codex/qaplet-m3-01 独立 worktree 实施固定 Oracle 获取/核验与公开 CLI 同 fixture 差分。

2026-11-18：实现、原件与公开正负闭环完成，见[01 验收记录](../validation-01.md)和[工具合同](../../../docs/development/node-oracle.md)。五个目标原 archive 独立 SHA 核验及固定官方 primary fingerprint 的实际 gpgv 验签成功；Linux/Windows 实跑 v24.21.0 与固定条件 profile。相同原始 fixture 通过 Ubuntu 供应的同一 CLI legacy run 在两端取得成功/异常退出匹配，并由真实 console.log 缺失取得明确 mismatch。缺任一端分别 not_run，spawn/timeout/output-limit 分别 run_failed；Oracle 对 Oracle 受控 comparator probe 单独记录，不冒充产品支持。Windows restricted context timeout 与 escalated context 成功并存。无新增 Runtime 资源/产品 API；监督器有限截止和输出预算，外部终止不记产品清理。macOS/ARM64 产品实跑、Node 模式与更广 API/C Host/OS/TTY/耐久继续由其责任票实际验收，未借用本票原包/Oracle 信息晋级。
