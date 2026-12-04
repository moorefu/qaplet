# 13: 包解析、条件与配置缓存

**What to build:** node_modules/exports/imports/main/自引用、createRequire/resolve 与固定条件工作；缓存失败分类及 realpath 经过验收。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q8、Q33、Q34、Q35
**User stories:** US-019、US-020、US-025、US-028
**Contract coverage:** B08、B09、B20、B22
**Acceptance coverage:** AC-M3-02、GX-04、GX-05

## Acceptance criteria

- [x] 真实文件包通过node_modules、exports/imports/main、自引用及bare legacy-main回退加载；ESM exact与require扩展/目录搜索不能互相套用。
- [x] 提供声明的createRequire/require.resolve核心选项，import/require条件与node/module-sync/default对象规则分别验收，node-addons禁用及Oracle对应flags明确。
- [x] 默认realpath及symlink成功/失败按实际OS证明；preserve-symlinks系列、自定义conditions、loader hooks、.node和隐式网络安装明确拒绝。
- [x] package首次成功/缺失元数据固定，CJS删除不清元数据；普通缺文件、无效JSON配置、已建ESMjob失败逐层probe，不统一永久负缓存。
- [x] 单package.json256KiB、缓存256作用域/2MiB、resolver1024项/1MiB均在native16MiB内；淘汰仅重算允许项，不改变固定身份/配置。
- [x] 声明API/选项的正向与缺失/非法/越界case、错误通道和缓存重载资源计费齐全；未持有source可释放、逃逸对象保留，不提供ESM图重置。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：仍not_started并等待12。有限原版参考22组×CJS/ESM driver×Linux/Windows共88次最终子进程，逐次公开fstat证实三路stdio为常规文件；每宿主304项观察含128项已选负向记录。仅 `*-regular-files-final` 是最终配方，preliminary pipes/intermediate原件不重标。索引 `out/qaplet-m3/13-package-cache-exploration/evidence-index.json`（`5926a6e5f377f880ad6b8b2e6d93f0882403b372c1afa2147bb813e905d632a2`）封存7132项自有文件及22项引用；历史主工作区源码有固定快照，映射 `out/qaplet-m3/13-exploration-source-retention-map.json`，后续正常修改不改写原索引。实际参考区分JSON语法失败修复可重试、成功读取后语义无效exports仍固定、普通缺目标文件可修复、CJS删除不清元数据或既有ESM namespace。条件key顺序及数组fallback、null、exact/search等由原件说明，不从错误code统一推断缓存层。无Qaplet运行/实现/包外C/新平台通过或依赖解锁声明。

2026-11-19：12完整第四轮独立两轴零发现并以2c51b22cfe69af061b4193808b0e4ff7b06f6594验收，本票直接前置已接收。由fresh上下文implement_13_package_resolver从该已验集成基线领取包解析／条件／配置缓存，独立分支／工作树，Execution为in_progress而Status仍ready-for-agent。沿用Q5／Q47／Q53、首次资源预算／错误／能力／真实退役、Ubuntu供应与固定Oracle同fixture边界；参考探索不晋级为产品结果，最终交接前合入最新集成。

2026-11-19：完整d089→d013 fresh两轴已返回，见[根审查聚合](../review-13.md)。Standards为0规范违反／3项P3维护建议，Spec为2项（ESM已选legacy身份、CJS dot-segment查找）。两个反例由独立Windows固定供应CLI／Node对照实跑，当前不合入／不接收。交fresh修整并在新完整head重新两轴审查，Execution仍in_progress；旧原件保持原source身份。
2026-11-19：实现与当前两宿主原件已完成交接准备，等待fresh独立两轴／root验收，Execution仍in_progress且Status仍ready-for-agent。冻结源码2b983749233ff3f93ed5128bfc898da3d6a0b1de；已合入accepted16＋17 tracking tip d0894724caf0a3be14c4358f6aff297fb2866005。包解析、条件、固定配置／正路径身份、公开createRequire／resolve、预算／错误与实际退役均由当前CLI／sealed pure C／适用原版Node同driver闭环；详细scope／限制见[实现验证记录](../validation-13-package-resolver.md)。最终index `out/qaplet-m3/13-package-resolver-final-evidence/evidence-index.json`（995ad53c9f731d93d673a9f4f32cfd18e308ca8d40064e9f0674f2651d244cfe）；source/recipe/SDK/ZIP/CLI/Host精确绑定及新编译对象链在该层。旧失败、缺drive／routing／partial-input prototypes不改签；Windowsoptionalfile-symlink未跑、26旧额外8mapped probes未晋级，14／15和全M3／发布未解锁或宣称完成。

2026-11-19：fresh修整已完成当前双host实际验证，等待新的完整两轴复审及root接收；见[审查修整验证](../validation-13-review-fix.md)。供应bfd3e296311f0009a0d5fd479d1b42bada62519f；新ESM logical选择与canonical job分离计费，CJS lookup在探测前归一化，并处理三项维护建议。当前package C为19/19两host，完整SDK为Linux235 pass／Windows234 pass＋1optional blocked；16/12/26/08及native定向检查通过，全部自有进程实际reaped。新current／preliminary／sealed-parent分层索引不晋级旧2b／32f或无效setup原件。Execution仍in_progress，Status与AC不改。


### 2026-11-19 — 已接收19组合验证交接，native缺口仍保留

组合产品d585a2d（13修整＋已接收19/input405），新recipe4ed6fc45／SDKcdd0ea0b，918 recipe／729组件／757 ZIP；后合最新已接收586d275领取docs为00c3629，918输入逐字不变。双端package C19、P1/P2公开4、accepted12/16/26/08与capability、普通exit C26/CLI28及完整SDK235Linux／234Windows＋optional blocked均通过，实际16成功C链／32CPU对象与执行退出保留。原exit evidence metadata失败与新v3成功分层，不改原结果。

完整native两次各527／248skip／1 failure，CIreuse valid分支拒绝，bootstrap未执行；focused原两method23 subcases通过只作metadata诊断，未证明clock原因。prepared完整observer尚未执行，协调agent不可用；native不可记green。见[组合验证](../validation-13-composed-19.md)及out/qaplet-m3/13-compose-19-evidence/evidence-index.json（688bbcf33b78f98efa6a11dac9f5810ac72de6905cf5eb43c286d9e2955de97b，partial，31978条SHA/长度重放PASS）。等待native缺口处理与fresh完整两轴，Status ready-for-agent／Execution in_progress，AC仍全未勾选；不是自接收或正式M3完成。


### 2026-11-20客户端 — observed native extension，仅新增实际context

UTC11-19 16:37:07–16:39:38，固定152ddc的原完整native入口在明确instrumented context实际527／248skip／124.340s及system-C bootstrap PASS，PID392 actualexit0/reaped。observer只于原unit parent assertions后／原cleanup前留存23 synthetic metadata fixture（2465文件／0errors）；旧两次uninstrumented native FAIL不改记，本次124s与旧66s context／inter-case wall timing不同，旧CI flake根因仍UNRESOLVED，不宣告消失。新layer680e52ad链接旧partial688b而不改写；小manifest f71a50e8与原valid timestamp／公共refusal原件已交fresh diagnoser。参见[组合验证更新](../validation-13-composed-19.md)。无source／fixture／assertion／clock／freshness tolerance变更或额外pipeline执行；13仍in_progress、AC全未勾选、尚非review-ready／非接收。

2026-11-27：最终候选 `d20fc7e` 经独立 Standards／Spec 复审，以 `601d8ef` 无快进合入并完成声明的 Ubuntu WSL／原生 Windows x86_64 本地范围。Execution completed，Status ready-for-agent。保留 `8fee9a0`／`427711a` 的原始失败与 Windows 文件符号链接权限 1314 的可选未运行项。正式平台、实际 64 KiB 页、耐久、严格证据和发布门禁待验。见[合入验收](../validation-13-merge.md)。
