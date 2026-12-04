# 32: TTY 类型、raw、resize 与 Unicode

**What to build:** 扩展真实 TTY/Console 接入及类关系，raw 租约、Unicode/分块/resize 与所有终止路径完整恢复。

**Blocked by:** [30 Node 标准流与真实重定向](30-stdio-redirection.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q15、Q26、Q32、Q41
**User stories:** US-110、US-111
**Contract coverage:** B17、B18、B22
**Acceptance coverage:** AC-M3-10、AC-M3-11、GX-03

## Acceptance criteria

- [x] 将真实TTY/Console接入Node标准流，process.stdin/stdout及tty.ReadStream/Stream类关系、columns/尺寸与resize符合声明。
- [x] raw boolean/'raw'采用独占租约，冲突拒绝；'io'明确不支持，raw Ctrl+C保留字节输入而非假OS信号。
- [x] Linux真实PTY/Windows真实Console验证中文、组合字符、emoji、分块UTF-8/按键与输出，不用私有模拟器替代；显示记录固定终端profile。
- [x] resize按后端允许合并，tty.ReadStream HWM0与通用平台HWM区别可验，合法0不免除硬队列/句柄限额。
- [x] 正常、应用异常、显式exit、SDK stop、core FAILED、close全部读回原终端模式/共享状态，借用宿主句柄仍可使用。
- [x] 后台未退出/不能恢复的负向结果明确保留，不能将强杀或五秒清理耗尽称为恢复成功；资源身份和typed支持准确。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 30 票完成本地验收，从集成基线 `f2033ff` 在独立工作树领取。

2026-11-29，`f66d16d` 以 `4d7bb80` 无快进合入，完成 Linux／Windows x86_64 的声明本地验收。Ubuntu 供应 `f0f7376` 的独立 CLI 在两端通过 5／9 条，包外 Node TTY C 路由通过 8／10 条，终端 C profile 通过 14／21 项。SDK stop 路由验证 typed 结果及常规拆除后的终端恢复。受控回滚及 helper 实际退出／join 各自保留执行证据。第 34、35 票已解锁。见[合入验收](../validation-32-merge.md)及[原件记录](../validation-32-node-tty.md)。
