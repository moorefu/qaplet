# 33: readline 非 TTY 行与 question

**What to build:** CR/LF/CRLF/尾行/EOF、Interface/Promise question、取消和行/历史硬限可在真实重定向运行。

**Blocked by:** [30 Node 标准流与真实重定向](30-stdio-redirection.md)

**Status:** ready-for-agent
**Execution state:** in_progress
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q32
**User stories:** US-120、US-121、US-122
**Contract coverage:** B18、B22
**Acceptance coverage:** AC-M3-11、GX-05

## Acceptance criteria

- [ ] 非TTY实际pipe/文件输入按CR/LF/CRLF、跨块分隔、EOF前尾行处理，EOF/close/取消/超限为不同结果。
- [ ] createInterface与声明Interface操作及readline/promises.question基础可用，输出通过配置流而非宿主全局stdio。
- [ ] 默认escapeCodeTimeout500ms/tabSize8/crlfDelay100ms/history30，声明选项和question的Abort/错误/重复结算按Oracle。
- [ ] 单行UTF-8 64KiB、单次粘贴256KiB、history30项/256KiB及未完成escape4KiB实施，不以截断伪成功。
- [ ] 当前实现可通过公开非TTY端到端验证；交互keypress/编辑由34扩展，未实现接口保持缺失/partial，不放占位函数。
- [ ] close/stop/FAILED移除必要等待和监听，不在关闭Context交付迟到输入，实际native与JS持有容量按各自屏障归还。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 30 票完成本地验收，从当时的集成基线 `5285d54` 在 `codex/qaplet-m3-33` 独立工作树领取。
