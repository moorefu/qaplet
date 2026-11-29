# 34: readline 交互编辑与 keypress

**What to build:** prompt/write/cursor/terminal、keypress/helpers、escape/粘贴和 Clack 选项在 Linux PTY/Windows Console 实测。

**Blocked by:** [32 TTY 类型、raw、resize 与 Unicode](32-tty-unicode-restoration.md)、[33 readline 非 TTY 行与 question](33-readline-nontty-question.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q32、Q48
**User stories:** US-111、US-121、US-122、US-123
**Contract coverage:** B18、B22
**Acceptance coverage:** AC-M3-11、GX-05

## Acceptance criteria

- [x] 实现Clack实际createInterface含无output用法、prompt/write、line/cursor/terminal/close和keypress/emitKeypressEvents/moveCursor/clearLine。
- [x] 支持声明的编辑与write键操作、Clack显式escape50ms/tab2配置；cursor按JS字符串索引，不承诺完整grapheme编辑。
- [x] 真实LinuxPTY与WindowsConsole覆盖中文/组合字符/emoji、分块UTF-8/按键、粘贴、resize及退出后完整模式恢复。
- [x] escape超时、未完成序列/单行/粘贴/history各限额、Ctrl+C取消、EOF及普通结束分开，不能静默截断或伪造取消符号。
- [x] raw Ctrl+C走字节/keypress，与35的实际OS信号/宿主注入分别验证；重复close与错误/stop/FAILED不留下监听或租约。
- [x] 公开Interface/Stream/TTY类身份、支持选项和能力/类型准确，无路径prompt、raw 'io'或任意字体保证的范围扩张。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 32、33 票完成本地验收，从集成基线 `278017e` 在 `codex/qaplet-m3-34` 独立工作树领取。

2026-11-29，两轴发现修复后，以 Ubuntu 固定供应 `2ebdb4f` 的产品树在 `e44fb85` 无快进合入。真实 Linux PTY／Windows Console 通过同字节 CLI 与包外 C 交互、限额、拒绝回滚及完整模式恢复。验收限 Linux／Windows x86_64 声明本地范围。第 41 票负责完整 Clack 应用。见[合入验收](../validation-34-merge.md)。
