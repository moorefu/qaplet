# 28: 目录、元数据与文件变更

**What to build:** stat/lstat/readdir/mkdir/rename/unlink/rm/access/realpath/existsSync 及三种形式、Stats/Dirent 和递归限额可用。

**Blocked by:** [06 EventTarget 与 Abort 组合取消](06-event-target-abort.md)、[16 nextTick 与可续接 Node 检查点](16-nexttick-checkpoints.md)、[26 逻辑 fd 与同步文件读写](26-logical-fd-sync-files.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q24、Q29、Q36
**User stories:** US-085、US-086、US-087、US-088、US-095、US-096
**Contract coverage:** B14、B19、B20、B22
**Acceptance coverage:** AC-M3-06、GX-04、GX-05

## Acceptance criteria

- [x] stat/lstat/readdir/mkdir/rename/unlink/rm/access/realpath提供callback/Promise/Sync形式，existsSync及基本Stats/Dirent可用，返回/错误按Oracle。
- [x] encoding/flag/mode/recursive/force/withFileTypes声明选项、文件/目录/链接/权限/缺失的成功和失败有实际case。
- [x] 目录4096项且名称1MiB、递归深度64/每次4096遍历项、fd64临时打开、路径32KiB及共享native/work总额同时执行。
- [x] 途中超限/Abort/权限错误保留稳定错误和实际已发生副作用，不伪造事务回滚；Promise与callback不偷换成同步throw。
- [x] 实际Windows UNC/junction/盘符路径和各平台symlink/lstat/realpath按适用性验证；严格UTF-8/file URL，不静默替换或引入Buffer路径。
- [x] worker-owner、Sync阻塞、当前视图提交快照及关闭后迟到完成责任延续；watch等未支持面保持准确缺失/拒绝。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-28，在 `codex/qaplet-m3-28` 推进。冻结产品 `f094b60` 的 Windows realpath 差异原件保留。后续 `c567d34` 增加 Windows 路径和 junction 处理及受限的 POSIX 递归删除，Linux 八项和 Windows 七项同步对照通过，包含 realpath。原件见 `out/qaplet-m3/28-sync-c567d34-linux/report.json` 与 `out/qaplet-m3/28-sync-c567d34-windows/report.json`。异步 stat/lstat 的 `e1bef00` 正在构建验证。

2026-11-29，`f153cd8` 完成独立复审与反例验证。Ubuntu 固定组合 `dab87e0` 在 Linux 和 Windows x86_64 通过公开 CLI 和包外 C，本地范围以 `c0faddb` 接收。其他原生宿主、实际 64 KiB 与正式 M3 门禁继续待验。见[组合验证](../review-24-28-29-30-continuation.md#28-组合验证)。
