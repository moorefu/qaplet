# 26: 逻辑 fd 与同步文件读写

**What to build:** open/read/write/close 和整文件同步读写可用，短计数/游标/所有权、stale fd、文件数及数据限额正确。

**Blocked by:** [08 Path 与 WHATWG URL](08-path-whatwg-url.md)、[09 Buffer 构造、文本与共享 backing](09-buffer-text-backing.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q24、Q29、Q31
**User stories:** US-085、US-088、US-089、US-091、US-092、US-094、US-095
**Contract coverage:** B14、B20、B22
**Acceptance coverage:** AC-M3-06、GX-03、GX-05

## Acceptance criteria

- [ ] 仅当前实例打开/明确映射的逻辑fd可用，跨实例/已关闭fd不命中新资源，不承诺数值等于宿主OS fd；复用有generation/生命周期隔离。
- [ ] open/read/write/close同步及readFileSync/writeFileSync/appendFileSync形成真实文件读写，位置、游标、Buffer/编码、短计数和部分错误按Oracle。
- [ ] 传入已有fd的高层API不代关，关闭/释放所有权明确；Sync阻塞owner并被活跃计量观察，不承诺硬抢占。
- [ ] 管理fd64包含高层临时打开并属于native句柄256；整文件8MiB、路径32KiB与native/engine实际总量共同约束。
- [ ] 非法路径/flags/mode/编码、缺失/权限/OS错误按来源保留字段/同步通道，预检拒绝不core FAILED；中途写入不虚假回滚。
- [ ] 初始化/打开中失败、关闭、stop/FAILED及句柄复用之后资源责任可验，不暴露宿主未授权fd或提前释放物理使用中的数据。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：依赖未解锁，仍not_started。现有具体资源/文件接缝已做只读梳理，固定原版Node同一fixture在Linux/Windows各运行20组观察；87项原件及引用输入在 `out/qaplet-m3/26-fd-seam-exploration/evidence-index.json`（SHA256 `508f46f93546c6970a5e71538d22fe2a64f2cf0dc37550a750e23c596ec8aace`）。参考提示正计数fd验证使用signed31-bit范围，某些无效fd零字节read短路返回0；已有fd高层调用沿用游标、不代关或强制append，O_APPEND打开后的positioned写另有真实OS行为；Windows/Linux Node errno不同。实施时按实际来源/平台及原始接缝验证，不能把宿主fd值或per-Runtime从3起计数当跨实例/旧token隔离。有限process-lifetime issuer＋本实例成员表仅为候选设计，未实现/验收，不新增依赖或提前领取本票。

2026-11-18：08以004525c7合入、e5a2514完成声明范围验收；本票直接前置已接收，由fresh实施者从该基线领取。保留Status ready-for-agent，Execution独立记为in_progress，沿用Q5／Q47／Q53及本票首次接入即执行的预算／错误／能力／实际退役边界。既有有限探索仅作输入，不晋级为本票实现或通过；不新增依赖、不触发CI／推送，父M3与正式门禁继续未完成。

2026-11-18：活动实施的额外原版重载参考完成：两宿主各48＋25＋2用例，涵盖公开byteLength getter／参数校验顺序、零字节短路、位置重载、UTF8快路与append选项复制；负数-2位置的已有游标行为有实际平台区别。原始命令／文件副作用／stderr／回收及原包身份保存在 `out/qaplet-m3/26-overload-reference/evidence-index.json`（SHA256 `cdaee6d06af456d8bcb07cde386cae673d75691b4f6692fe39e1dc4ef0d1c20f`），根重核171原件＋报告＋4原包／执行文件身份。公开Function.toString仅为实现参考，不是私有binding或行为断言；该调查不等于Qaplet执行或验收，不改变本票范围与状态。

2026-11-19：新候选d9a6cb0经第四轮完整独立复审，仍需修复，见[Windows flags复审聚合](../review-26-windows-flags.md)。Standards为fault harness数字协议命名的P3判断项；Spec为非空FILEMAP|TEMPORARY在section额度预检拒绝后删除已有文件的P1准入顺序问题，包外公开C已在隔离fixture重现。当前scope未接收，原SDK02/探针和物理观察不改写；交fresh修复者后对新head匹配供应及完整复审。
2026-11-18：完整同步文件实现已在隔离分支收口，产品冻结 `d2d2bde8d98d279ff9a01cc48caab93bbced2c75`，Ubuntu SDK13 与同字节 Windows 消费完成本票定向公开 CLI／包外纯 C 验证。实际普通 OS、独立 native／allocator／engine probe、uncertain close 保留 BUSY 的负向责任及旧失败均分开保留；不把 process-exit 记为 Runtime quiescence。当前原件、recipe／SDK／consumer 身份、路径保留映射与执行范围见 [aggregate实施验证](../validation-26-implementation.md) 和主 `out/qaplet-m3/26-handoff/evidence-index.json`。Status 保持 ready-for-agent，Execution 保持 in_progress，待 root 生成并验证 full 两轴材料、fresh 独立审查及合并；父 M3 和未运行平台／耐久门禁继续未完成。

2026-11-19: Both initial Spec P2 findings were repaired on a fresh isolated branch. New Ubuntu supply and direct Linux/Windows CLI/C execution are retained in out/qaplet-m3/26-review-fix/evidence-index.json; the aggregate execution narrative is [validation-26-review-fix.md](../validation-26-review-fix.md). Status remains ready-for-agent and Execution remains in_progress pending fresh independent review and acceptance. Original reports and all earlier scope remain unchanged.

2026-11-19：fresh Windows公开flags及私有dispatcher命名实现、实际section/view预算与退役修复已冻结为9bf6f9b，匹配SDK02与Linux/Windows公开CLI、包外C及独立OS/fault定向检查完成；完整命令/身份/原始失败/实际清理范围见[aggregate执行记录](../validation-26-windows-flags.md)。旧SDK01及旧审查材料保持原scope，票据需求正文未改；Status仍ready-for-agent、Execution仍in_progress，等待fresh完整两轴与fresh merger，未自行接收或清理。

2026-11-19：fresh准入修复以f5d39f4冻结，匹配普通SDK02及公开CLI／包外C、原P1精确断言、低额度／readonly错误字段和旧native故障目录均完成定向验证；过程失败和拒绝的reopen方案保留原scope。见[aggregate准入修复记录](../validation-26-admission-fix.md)及主out/qaplet-m3/26-admission-fix/evidence-index.json。Status仍ready-for-agent、Execution仍in_progress，待fresh完整独立两轴与fresh merger，不自行接收；父规格／设计及正式未跑门禁不变。

2026-11-19：新候选d4a75bb（产品f5d39f4）完整44提交/72变更文件独立两轴复审均零发现；原OPEN准入P1和命名P3关闭，见[admission完整复审聚合](../review-26-admission.md)。公开CLI及包外C保持Q5/Q47/Q53，实际计量与预留容量、未知清理/BUSY及实际退出屏障分别留证。待fresh merger完成根合入核对，本票仍in_progress；旧成绩/失败/缺失临时路径观察不重签。

2026-11-19：fresh merger将完整候选d4a75bb以be09b92无快进合入，声明范围的逻辑fd／同步文件／预算／错误首因／实际退役接收为completed，Status保留ready-for-agent。完整44提交／72文件的Standards与Spec均零发现，根515配方raw/Git/候选/产品/冻结、1035冻结源、348SDK、376ZIP及11,033当前索引成员重核通过；主Ubuntu预检、生成一致性及七合同通过，见[26根合入验收](../validation-26-merge.md)。26单独不解锁后票，仍待16；12继续in_progress，父M3／正式平台／实际64K／耐久／发布门禁未完成。原失败、历史持有执行者和348缺失原tmp路径UNKNOWN保持原身份，不把进程退出或目录缺失签发为Runtime清理。
