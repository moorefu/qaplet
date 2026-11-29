# 35: 保留信号身份的 CLI/SDK 路由

**What to build:** SIGINT/SIGTERM 监听/默认路径、宿主显式注入、raw Ctrl+C 区分及满业务队列控制路径可验。

**Blocked by:** [32 TTY 类型、raw、resize 与 Unicode](32-tty-unicode-restoration.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q39
**User stories:** US-123、US-124、US-125、US-126
**Contract coverage:** B18、B20
**Acceptance coverage:** AC-M3-11、GX-02

## Acceptance criteria

- [x] CLI用signal-safe入口保留SIGINT/SIGTERM身份，由owner派发；SDK仅接受宿主显式路由，不自动安装进程全局handler。
- [x] 监听不保活，安装后替换默认应用终止；无listener按已验平台默认路径结束，不冒发beforeExit/exit。
- [x] raw Ctrl+C字节/keypress与OS信号区别可观察，满业务队列仍可接受控制信号/stop，不依赖业务空槽，OS允许合并不计逐次业务数。
- [x] Windows实际Console SIGINT、SIGTERM订阅/宿主注入与OS实投分开留证，不将不可实投信号宣称平台支持。
- [x] 普通thread-safe SDK不能直接用于不适用signal handler；关闭/handler撤下/通知竞争不UAF，宿主/其他Runtime信号责任不被破坏。
- [x] Node信号路径与旧CLI中断转协作stop合同各自回归；TTY恢复、应用结果、核心首因和native清理分别报告。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 32 票完成本地验收，从集成基线 `278017e` 在 `codex/qaplet-m3-35` 独立工作树领取。

2026-11-29，固定产品 `fde5910` 从 Ubuntu 供应，经两轴发现修复复验后以 `2cf71a1` 无快进合入。真实 Linux PTY／Windows 私有 Console 分别通过 9／8 项，旧 CLI 协作 stop 通过 8／4 项，包外 C 在两端各通过普通路由、受控 wake 拒绝与受控 wait 交接。Windows 实投范围为 Console Ctrl+C，SIGTERM 由包外宿主显式注入。固定 Node 的 Windows 默认 raw 终止保留输入模式恢复差异。验收限 Linux／Windows x86_64 的声明本地范围。见[合入验收](../validation-35-merge.md)。
