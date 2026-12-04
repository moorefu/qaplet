# 36: Node spawn 与托管直接子进程

**What to build:** 当前 PATH/env/cwd、argv/stdio、真实 kill 信号、exit/EOF/reap 和 unref 后终止回收可用。

**Blocked by:** [30 Node 标准流与真实重定向](30-stdio-redirection.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q13、Q27、Q40
**User stories:** US-113、US-114、US-115、US-116、US-117、US-118
**Contract coverage:** B10、B16、B20、B22
**Acceptance coverage:** AC-M3-09、GX-03

## Acceptance criteria

- [x] Node spawn使用当前实例PATH/env/cwd和提交快照，shell=false；Unicode/空格/特殊字符argv和实际路径搜索以同平台Oracle验证。
- [x] 三路pipe/inherit/ignore及声明缺省可用，inherit仅实例授权映射；不能继承的Host流拒绝，不回退宿主全局stdio或泄漏内部句柄。
- [x] stdout/stderr独立保序并发消费，短写/EPIPE、exit/error/close、各路EOF、owner交接与最终reap分别观测，避免内部继承延迟EOF。
- [x] ChildProcess.kill仅真实验证SIGTERM/SIGKILL，其他信号unsupported；Windows不虚构POSIX效果，最终强取消不能冒称温和信号。
- [x] 所有直接子进程托管，unref仅改变保活；自然/显式/stop/FAILED/close终止时取消/reap，不提供detached/fork/IPC/整树/shell=true或任意PID process.kill。
- [x] child32、argv256/合计argv+env+path1MiB、native句柄256和共享I/O/Stream总额接受前检查，未物理退出继续占额；部分创建失败无泄漏。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 30 票完成本地验收，从集成基线 `f2033ff` 在独立工作树领取。

2026-11-29，产品固定提交 `7e02d56` 的 Ubuntu SDK 供应通过，Linux 与真实 Windows 各执行 8 项固定 Oracle 比较，Ubuntu 包外 C 全部 107 项通过，Windows 同字节包外进程回收通过。详见 [36 实施验证](../validation-36-managed-child.md)。

2026-11-29，以 `f2443af` 合入并完成声明本地验收。固定供应 `ef332b1` 在两端各匹配 8 项 Oracle 比较。Ubuntu 包外 C 常规 109 项、受控 25 项全部通过，Windows 同字节包外 Host 通过 admission、retirement 与 limits 三项，监督器清理前保留进程均为零。见[合入验收](../validation-31-36-merge.md)与[定向修复](../validation-36-admission-repair.md)。
