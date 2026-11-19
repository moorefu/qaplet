# 12: Node 文件判型与完整 ESM URL 身份

**What to build:** 打通 mjs/cjs/package type/无标记 js 判型、动态 import/TLA、主模块元数据和完整 URL 身份。

**Blocked by:** [08 Path 与 WHATWG URL](08-path-whatwg-url.md)、[11 CJS 文件加载、循环与可变缓存](11-cjs-cache-cycles.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q7、Q10、Q34、Q35
**User stories:** US-015、US-016、US-017、US-021
**Contract coverage:** B08、B09、B22
**Acceptance coverage:** AC-M3-01、AC-M3-02、GX-05

## Acceptance criteria

- [ ] .mjs/.cjs、最近package type、无标记.js默认语法判定均按固定Oracle；运行时异常绝不触发另一格式重跑副作用。
- [ ] ESM相对/绝对文件exact、动态import/TLA、主模块与依赖元数据、Node文件源码解码均有正负case；不把路径UTF-8限制误作源码内容规则。
- [ ] 规范化realpath完整file URL身份保留query/fragment差异，各自执行且占模块额度；旧模式URL与冻结身份策略不变。
- [ ] package scope元数据的单256KiB、缓存256作用域/2MiB，与单源码4MiB、源码缓存32MiB、模块256及native16MiB同时检查。
- [ ] 成功/缺失package配置、无效配置及已建ESMjob失败分类有实际Oracleprobe；后续CJS删除不清固定配置，不能用缓存淘汰改变身份。
- [ ] 格式/加载/链接/求值错误、失效URL及symlink行为有真实平台证据；本票不隐式加入自定义loader、conditions或preserve-symlinks。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：依赖未解锁，仍not_started。新增有限受控探索原件在 `out/qaplet-m3/12-parser-boundary-exploration/evidence-index.json`（SHA256 `823074290b74717065d0121792c78156c8ea760805b5ce3199e93c9880dc940f`）：仅跳过resolve仍残留旧模块身份；不注册并立即销毁的候选语法接缝在128次同URL修复循环中无临时注册/loader/体副作用，但不是选定输入或本票通过。精确CJS体 `}); mark(15); (function(){` 被文本wrapper策略接受，而固定Node公开compileFunction及实际CJS加载均SyntaxError/无副作用；实施须解决真实函数体语法界限及不依赖可变JS字段/消息的typed retry/诊断来源，不能以Function构造器、伪loader、第二应用Context或执行后重试替代。私有引擎探针与原版公开参考分别留证，canonical引擎/锁/产品未改。

2026-11-18：08以004525c7合入、e5a2514完成声明范围验收；本票直接前置已接收，由fresh实施者从该基线领取。保留Status ready-for-agent，Execution独立记为in_progress，沿用Q5／Q47／Q53及本票首次接入即执行的预算／错误／能力／实际退役边界。既有有限探索仅作输入，不晋级为本票实现或通过；不新增依赖、不触发CI／推送，父M3与正式门禁继续未完成。

2026-11-19：最终候选9da0b67经完整独立两轴审查后仍待修复，见[12审查聚合](../review-12.md)。Standards为四项规范Node环境清理/记录缺口及source-close计量重复；Spec为BOM package元数据、未知ESM扩展执行以及所提供材料缺少实际原版配置/失败mutation参考。原报告/探针保持不变，本票仍in_progress，交由fresh修复者后对新head完整复审，不以原有通过成绩接收当前候选。

2026-11-19：51801acf修复候选已作完整fresh双轴复审，见[修复复审聚合](../review-12-fix.md)。原BOM/任意扩展正文/实际Oracle探针缺口已解决；Spec仍发现已识别未提供的ESM格式应报ERR_QAPLET_UNSUPPORTED而非未知扩展，Standards提出source/native-handle准入重复的P3判断项。继续交fresh修复者收口，本票仍in_progress、未接收，既有原件保持各自scope。
2026-11-19：完整声明范围实现已交付 root 独立审查，Status 仍 ready-for-agent、Execution 仍 in_progress。最终普通产品／夹具源 `6d6bd8f30b8a888dbe025bbf5112a9d61489ccf0` 的 Ubuntu matching SDK 供应、两宿主 CLI 各25项、包外 C Linux28／Windows26、实际 OS Linux6／Windowsjunction2 均通过；完整 SDK 目录 Linux235通过，Windows234通过及1个optional文件symlink权限blocked。v3输入晋级、受控差异、历史红色和消费者修正的实际范围见 [12验证聚合](../12-validation.md) 与其neutral索引；不表示已通过独立review或未运行平台。Requirements前缀及验收条款保持原文，勾选／接收由root后续记录。

2026-11-19：fresh修复分支完成第一轮完整两轴发现的实现与实跑闭环，最终产品／fixture／recipe源fb6df11，最新集成23e7d83已UNION合入。四变量环境、source-close计量接缝、single-BOM原始预算、canonical ESM扩展与actual Node配置／失败mutation均留有红→绿及当前同字节证据，详见[12第一轮审查修复交付](../12-review-fixes.md)。CLI两宿主各41、包外C Linux30／Windows28、实际OS Linux8／Windows2、完整SDK Linux235／Windows234＋optional symlink privilege blocked；原失败／受控差异与未跑平台保持各自范围。Status ready-for-agent、Execution in_progress，等待root新head完整复审与合并验收。

2026-11-19：第二轮完整复审两项 finding 在fresh独立分支完成实现、受控因果检查及新普通供应，见[12第二轮修复交付](../12-deferred-admission-fixes.md)。已识别 deferred ESM 格式与真正 unknown extension 分开；四处 source admission 共用 typed pending→actual/abort 接缝，public POD／OS failure 负例保留 old red／new green。Status ready-for-agent、Execution in_progress，仍待root独立审计、完整fresh双轴复审与合并验收；父要求及历史scope不改。

2026-11-19：accepted26主集成230022已机械并入本票，组合源44c9085新普通SDK及12／26交汇真实消费完成，见[组合验证](../12-combined-validation.md)。两票hooks/catalog保留、共享pending容量只一份；matrix cap196608和全部case IDs保留，展示重复文字压缩至实际196112。12仍ready-for-agent／in_progress，等待root基于accepted26后的完整第三轮fresh双轴及合并验收；9394及旧26供应不改签。
2026-11-19：候选f5bbd07（组合产品44c9085）完整第三轮两轴已收齐，见[组合复审聚合](../review-12-combined.md)。Standards零规范违反、SDK消费者登记重复P3判断；Spec一项P2：真实Windows ACL拒绝源读取时，候选EACCES/-13与固定Node EPERM/-4048不符。8个公开CLI原版对照进程均实际回收、ACL恢复；旧六类延后格式问题和83处说明语义均已关闭。继续fresh修复／新供应／完整复审，本票仍in_progress，不晋级旧source执行或父M3。

2026-11-19：第三轮两项finding在fresh分支收口，最终普通源1b9d1df取得新SDK及当前两宿主公开／包外C／SDK目录验证；实际Windows ACL EPERM与sharing EBUSY、Native errno独立保存，OS ENOMEM与真实allocator NULL、Native预算回收分别留证。SDK descriptor保留顺序／case IDs；中间7b两项新回归及工具routing失败保留身份，详见[第三轮修复交付](../12-windows-errors-fixes.md)。Status ready-for-agent、Execution in_progress，仍待root独立审计及完整fresh双轴接收；未修改父规格／设计／ADR或晋级历史／未跑平台。

2026-11-19：候选94ab619（产品1b9d1df）完整第四轮两轴均零发现，Windows实际错误身份及SDK消费者登记问题关闭，见[最终Windows修复完整复审](../review-12-windows-errors.md)。真实OS／受控分配／原生探针／当前SDK消费各保留身份，7b回归与旧失败不重签。本票待fresh merger完成根合入核对，仍in_progress；父M3与正式门禁未提前完成。

2026-11-19：fresh merger以f7360e99接收完整第四轮已审候选94ab619／产品1b9d1df；647项MAIN raw/index/Git/冻结recipe、完整索引及适用Ubuntu入口通过，详见[根合入验收](../validation-12-merge.md)。Execution completed仅为本票声明范围，Status保持ready-for-agent；01–12及26已接收，13／14／15／16／19现在解锁但尚未领取，父M3及正式未跑门禁不变。旧失败和各生产者身份保留，未重建SDK、重跑已通过profiles或清理工作树。
