# 09 根合入验收

Execution state: completed，仅本票声明的 Buffer/text/backing/input/error/retirement 范围。Status 保持 ready-for-agent；父 M3 与正式平台、64K、耐久和发布门禁未完成。

2026-11-18，独立 Standards/Spec 最终有效复审均零新发现，根最终聚合为 [review-09](review-09.md)。候选 `4e0a1a0936978081e3a04d19bd9c0ab903e10088` 从干净集成 `bfe8fdd719f0157c3ffbb97ec9265cf9ccd018b4` 无快进合入 `557ee3de5b898e67d20e09cdad22ac97e12672d3`，自动合并无冲突。保留根最新09聚合、已接收05/06/11、`.cjs` LF规则及父规格/设计的规划基线Git原字节；未手工编辑产品/生成头。

## 固定供应与合入字节

| 身份 | 值 |
| --- | --- |
| 实际普通供应源码 | `037c22c11e97a54a1ee4ca93e2b87ce0ced7ead5` |
| Recipe，280项 | `f0434c96b278d3ba10100ef97df29f38211b1c12b8f0c499d4b0b09d38b83f84` |
| SDK aggregate | `5c7f9a1f693781f77cc6a56ea13b40b0a39b141168a5567c21ba227742e04f18` |
| Public header/POD | `7c8041a0fc7b94ff9d5fd73e2ade05e542937b6342abd63d3bf929d2f131515d` |
| canonical v3锁 | `c58b87d1a1e79c0a226236ab1618058d8f8a0a35ae293eacccdcbd54cf8f4080` |
| patch0003 | `62b60a0fa687d8a15dda56c2ad504bdb5d6a36c3271476c172feda8619ced613` |
| patchset | `b41422f0a5e074c7a4d0bb08afe5f8bc2ac239bc8565514f04a531a1ae20043b` |
| engine compatibility | `5ca3f7ea484238e8fa07babcfb28979c384ea64d86676cd932ca6a63c607258f` |
| input_id | `1fb84fe2700ecd0c97403a71bde8d0a7ce20e30458975b28963652deab1ead3a` |

新主收据目录 `out/qaplet-m3/09-merge-037c22c/` 中，`initial.json` 与文档提交后的 `final.json` 逐项核对全部280配方的主raw/index/Git、候选、产品和冻结快照字节，并重核772项冻结快照、七项artifact身份、唯一central context和受保护文档。供应入口为 `out/qaplet-m3/09-encoding-sdk-037c22c/{sdk-build.json,source-snapshot.json}`；根此前中立审计为 `out/qaplet-m3/09-encoding-root-byte-audit.json` 及 `reviews/09-encoding-037c22c/root-input-verification.json`。

这是主集成首次选择并接收版本化storage-observer输入。沿用现存物理 `.cache/quickjs/2833510432045f72915919cef680ba59e5153b16-b41422f0a5e074c7/source`，未修改缓存或重取旧source。`09-input-promotion.md`、`docs/development/input-lock.md`及 `out/qaplet-m3/09-input/` 保留旧source锁/transfer-zero失败、selected与pinned区别、controlled与ordinary晋级证明，未重标控制结果。

## 本次验证与已有执行范围

Ubuntu-22.04/WSL x64 主checkout实际执行 `dev.py preflight`、Buffer嵌入检查、能力/类型生成一致性及七项 capability contracts，全部通过；命令、普通文件stdout/stderr及摘要为 `validation.json`，主物理cache与pinned输入身份为 `preflight.json`。本次没有重建或重复已通过产品profile。out-only审计producer最初错误读取v3锁顶层input_id，未写初始收据；保留原producer及 `audit-producer-correction.json`，只修正从供应build.input_lock取派生身份，不是产品/验证失败。

新037c22c的实际双宿主各20公开文件、九份逐字reviewer/tracer原件、相同封存包外C/共享backing fixture、冻结生成与七项合同已通过，详见 [encoding验收](validation-09-encoding-argument.md) 和 `out/qaplet-m3/09-encoding-evidence-index.json`。前序BigInt、默认空区间、编码原始参数问题均在有效复审关闭。CLOSED、逻辑交付、owner handoff、实际exit/join和native quiescence仍分别证明，不通过提前释放伪造退役。

native/resource/engine自广泛7a组合后未改变；05/06/11、engine45/loop68及两个宿主各实际千次生命周期只保留7a实际源码范围，不称为037新执行。旧d957未解释loop首败、e53错误backing期望、main-cwd六项合同尝试、out index/routing错误等全部保持原身份。未签发正式M3/Cross/Full/64K/release或全平台 sweep。

## 持久上下文与frontier

central `review-context.json`保留67个唯一路径的持久Git条目，所有新增09验收/输入/修复/合入叙述均为aggregate。2628个ephemeral file-backed raw/旧axis入口从central移除；不可变每次out contexts/packets/indexes继续保留完整证据，未修改或删除，也未把冻结snapshot的scratch正文导入common。

09本票完成，10直接前置解除，numeric仍未实现。当前frontier为07＋10；07完整process仍独立in_progress且未接收，08等待07，12等待08＋11。未运行CI、push、PR或工作树清理；其他活动工作树未修改。
