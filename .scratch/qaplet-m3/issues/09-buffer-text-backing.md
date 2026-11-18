# 09: Buffer 构造、文本与共享 backing

**What to build:** 构造/静态/文本/复制视图方法、全部编码、TextEncoder/Decoder 可用；清零与 backing 限额正确。

**Blocked by:** [04 内建发现、能力查询与真实 API 形状](04-builtin-capability-discovery.md)

**Status:** ready-for-agent
**Execution state:** completed；本票声明的 Buffer 构造/文本/共享 backing、版本化引擎输入、预算/错误/实际退役及匹配源码定向验收、最终独立两轴复审和根合入完成；numeric 票10及正式 M3/平台/64K 门禁保持后续范围。
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q15、Q21、Q29、Q36
**User stories:** US-057、US-058、US-060、US-061、US-062
**Contract coverage:** B11、B19、B22
**Acceptance coverage:** AC-M3-03、AC-M3-07、GX-05

## Acceptance criteria

- [x] 实现 Buffer alloc/from/allocUnsafe/byteLength/isBuffer/isEncoding/concat，以及 toString/write/fill/copy/equals/compare/subarray/slice。
- [x] UTF-8、UTF-16LE/UCS-2、ASCII、latin1/binary、hex、base64/base64url及别名的合法/非法/截断输入和返回字节按Oracle验收。
- [x] from 的共享/复制及 slice/subarray 别名修改/生命周期可观察；allocUnsafe也清零并登记明确差异。
- [x] 单Buffer8MiB、受管理backing16MiB包含于64MiB引擎堆；共享实际backing一次计量，存活别名不能提前免账。
- [x] 提供全局/内建一致 Buffer 身份及 TextEncoder、UTF-8/UTF-16LE TextDecoder，覆盖分块/非法字符的声明行为。
- [x] 低公开额度预检仅拒绝当前操作，真实分配拒绝不可恢复；正常/stop/close后的实际引用释放与能力/类型更新可验。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。 记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-18：从已验 04 和共享 Node 容量接缝领取，由新鲜上下文实施者在独立分支/工作树推进；初始 backing 生命周期探索仅作设计输入，不算产品成绩。沿用 Q5／Q47／Q53，保留全部预算、错误首因和真实别名退役责任。

2026-11-18：实现及定向验证见[validation-09](../validation-09.md)。最终普通 SDK 冻结 d9577e2，最新主集成 074506e 已合入且配方核对一致；Ubuntu/原生 Windows 同字节公开文件与包外纯 C 通过。已识别 metadata 预检、receiver 转换次序 red 均先留原件再修正；旧 loop 首次并发等待失败原件保留，独立精确重放及新完整 loop 尝试通过，不宣称已知首败原因。能力保持实际 partial，numeric 票10未实现；独立审查与正式平台收口未签发。

2026-11-18: Both first-review axes implemented on the accepted06 integration in isolated review-fix branch; source 7a9583c has a new ordinary combined SDK, same-byte two-host public/C regressions and engine45/loop68 with actual1000 cycles each. See [review-fix validation](../validation-09-review-fix.md). Execution state remains implemented_pending_review and Status ready-for-agent; root independent re-review/acceptance is pending. Old failures and supplier identities remain separate.

2026-11-18: The remaining BigInt fill Spec P2 is repaired in fresh isolated source da31d6a using actual ToNumber rejection semantics. New ordinary Ubuntu supply and both-host 16 frozen Buffer fixtures, six byte-exact reviewer originals, unchanged sealed public C source with new unwind/recovery fixture, and frozen preflight/embed/types/capability checks pass. See [BigInt repair validation](../validation-09-bigint.md). The native/resource/engine and public POD input bytes remain identical to 7a; its older broad combination results retain that source scope. Latest integration e798844 is incorporated. Status stays ready-for-agent and execution state implemented_pending_review; independent root re-review/acceptance remains pending.

2026-11-18: Fresh final source9e7cb30 repairs the residual default-empty fill P2 using the actual pinned Node argument flow and a public overload/coercion/view matrix. Final ordinary Ubuntu supply, both-host19 frozen Buffer fixtures, seven exact reviewer originals plus original317-byte tracer, unchanged sealed public C source with actual empty-owner baseline/unwind/recovery checks, and frozen consistency/contracts pass. See [fill default repair validation](../validation-09-fill-defaults.md). Initial e53 C failure was a fixture expectation that omitted live empty-receiver backing; its minimal public proof and failed report remain retained, and the corrected fixture was frozen/re-supplied. Native/resource/engine/input/POD source bytes remain unchanged; prior broad7a results and unexplained d957 failure retain their scopes. Latest main46a1638 is incorporated. Status stays ready-for-agent and execution state implemented_pending_review; independent root re-review/acceptance remains pending and the inherited review-context manifest still needs fresh root preparation.

2026-11-18: Fresh source037c22c repairs the remaining fill encoding-argument P2 after reading pinned Node's JavaScript `_fill` and native Fill/ParseEncoding. Encoding normalization/shortcuts retain the original native argument semantics; boxed/custom/function encodings use native UTF-8 fallback unless JS selects a numeric shortcut. New ordinary Ubuntu supply, both-host20 frozen public fixtures/nine exact originals, unchanged sealed public C source/backing fixture and frozen consistency/seven capability contracts pass. See [encoding argument repair validation](../validation-09-encoding-argument.md). All280 recipe/772 snapshot bytes are verified; production changes are JS/embed only. Initial main-cwd six-test checks and out-only index corrections retain their exact scope. Prior failures and broad profiles remain scoped to their sources. Latest main da3d1fc is incorporated; Status remains ready-for-agent and execution state implemented_pending_review, awaiting root's fresh separate-axis packets/re-review/acceptance.

2026-11-18：最终两轴有效复审均零新发现，候选4e0a1a0以557ee3d无快进合入。280项配方在主raw/index/Git、候选、产品037c22c和冻结供应逐字相同，772项冻结快照复核通过；首次接收版本化storage-observer及其pinned输入。见[根合入验收](../validation-09-merge.md)。本票范围completed，Status仍ready-for-agent；10解锁，07仍独立进行，08等待07、12等待08＋11。旧供应结果/失败、受控与普通证据均保留原身份。
