# 07: 实例 process 视图与 OS 身份

**What to build:** env/cwd/每盘 cwd、argv/execPath、Qaplet/QuickJS 身份及 os 子集可用，双实例不修改宿主视图。

**Blocked by:** [05 EventEmitter 事件闭环](05-event-emitter.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q4、Q13、Q14、Q15、Q37
**User stories:** US-029、US-030、US-031、US-032、US-033、US-034、US-035、US-036、US-037、US-038、US-040、US-041
**Contract coverage:** B02、B10、B19、B22
**Acceptance coverage:** AC-M3-07、GX-01

## Acceptance criteria

- [x] 提供 process 的当前实例 env、cwd/chdir、argv/execPath、pid/platform/arch、version/versions/release 及事件基座；默认/命名/全局对象共享正确身份。
- [x] 双实例 env 字符串化/delete/Windows大小写及 cwd/每盘cwd变更不修改宿主；真实 drive-relative/UNC/root-relative行为有同平台验证。
- [x] Node 路径/子进程消费者可取得当前视图与提交快照；旧 qaplet:runtime/process 初始快照和显式路径合同保留，模块相对导入不随 chdir 漂移。
- [x] CLI真实启动器/规范入口 argv 和 SDK显式argv可验；区分真实宿主 executable 与可用 JS launcher，不默认任意宿主支持自启动。
- [x] Qaplet/QuickJS身份诚实，Oracle目标另查，不伪造Node/V8/addon ABI；os platform/arch/type/release/endianness/EOL/homedir/tmpdir 按声明提供。
- [x] homedir/tmpdir使用当前实例env覆盖再OS回退；env默认1024对/1MiB、路径32KiB及原生16MiB总额在接受前检查，真实OS更低限制仍报告。
- [x] process的未来方法保持缺失/partial，不靠占位函数；普通错误与安全有界诊断不运行用户 getter/Proxy/toString。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：05 已完成独立修复/复审并合入，领取07于独立分支实施。先交付当前 process 事件基座实际需要的 per-Runtime EventEmitter constructor-value 接缝，再推进实例 env/cwd/身份与 os；沿用已确认公开接缝及预算/错误/真实资源责任，不把依赖组件成绩重标为本票或组合成绩。

2026-11-18: Full implementation and local vertical closure are ready for fresh independent review. See [validation07](../validation-07.md) and [identity index](../validation-07.json). Final source 29a2311 combines accepted 05/06/09/11, actual new pinned input, both-host ordinary/controlled supplied-byte checks and engine/loop lifecycle; formal platform/soak/release gates remain unclaimed. Status and in_progress are retained until parent review/acceptance.

2026-11-18：最终候选67a7f0307fee07856424c4f6216a3162211703d9经fresh Standards 0 / Spec 0复审，以c8dab572fa06f395083e607d24abc9498b201ee3无快进合入；原POSIX tmpdir路径预算P2关闭。本票声明范围Execution state completed，Status保持ready-for-agent。实际普通供应7e1a035c239e83d17d0e0eb85ff2dfc1fc059dc5、recipe ce8436c16a3b0d6a946008c22cd0880148c4d8c54e00e2fe697be4a8136ac2d6、SDK 8c157e51d603daf1018c154bebfd82eb2fe301e01b2ec654e0b9c55450a8c647；双宿主process29/32、capabilities19/20、包外Buffer C各1、process Oracle各22与Buffer文件各29通过。根合入348配方/853快照/10661身份/291 SDK成员及主Ubuntu预检、嵌入/能力/类型生成和七项合同通过，见[合入验收](../validation-07-merge.md)。诊断Proxy安全差异按B20、Windows缺公共root时真实OS回退按B10声明；未运行平台保留not_run/partial，NaN sign/payload仍为已接收10的已知partial。CLOSED、owner交付、实际退出/join与native quiescence分开，持有执行者的WAIT_TIMEOUT/BUSY负测不签发清理成功。旧618错误STOPPED期望失败仍失败；08已解锁，12仍等待08＋11，父M3及正式平台/64K/耐久/发布门禁未完成。
