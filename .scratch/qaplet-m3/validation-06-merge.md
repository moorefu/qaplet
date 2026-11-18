# 06 已审组件合入与字节验收

2026-11-18，新鲜merger从干净集成 `68f5524ae1935787303d72f6e134f0671b40c68d` 接收最终两轴零新发现的候选 `aa2e8eaa9c437d7ca2cbd14249dae2cf4baa1e9a`，以 `42fbd888e201b2510ec2b7795673e075833b4df5` 无快进合入。两份packet再次验证通过；自动合并无冲突，只保留根最终06聚合及候选实现/验收并集。05/11已接收状态、聚合报告、`.cjs` LF政策不变，所有验收/聚合上下文路径唯一且归aggregate，父规格和设计保持规划基线原字节。

## 固定身份与本次验证

普通供应源为 `f540927b176bb817d7a3f8bcbda8a8398c98d721`，供应目录为主 `out/qaplet-m3/06-observer-sdk-f540927/`。配方SHA-256 `652164d804a112626bde70cfb5fab4d99d44b63859cca76619b9f9ef6862c845`；SDK身份 `9f609300438f72fc14f996d518b48c0d54c87b29ff690eba24983406ccbe0ee4`；sealed ZIP `06eb2f4f5660bb637ab5036a649e124783c64e83db710b496b5efb1c59d61b37`。公开header SHA-256为 `7c8041a0fc7b94ff9d5fd73e2ade05e542937b6342abd63d3bf929d2f131515d`，与da16相同。

新主收据位于 `out/qaplet-m3/06-merge-f540927/`：`before.json`固定合前保护对象；`initial.json`和`final.json`绑定合入源码、供应及逐文件身份；`recipe-receipt.json`为精确相同配方比较；`preflight.json`保存Ubuntu主入口实际通过。244项当前recipe与raw/index/Git、候选、产品及冻结供应逐字相等，重算同一配方；冻结source-snapshot全部724项摘要与长度通过。主Ubuntu预检通过语法、能力与类型生成、Abort/events嵌入、文本编码、输入锁及CI合同，并签发 `recipe_scope=identical`、`staged_recipe_inputs=244`。子Git仅本次进程使用 `core.autocrlf=input`，主物理缓存不变。

`generated_and_public_inventory`保存实际matrix/schema、生成器、能力头、Abort类型、两份JS/嵌入头、最终共享/diamond/移除fixture及公开C源的摘要与长度；生成一致由实际预检核对。候选至主树仅文档/上下文变化，未加入09引擎输入或07完整process实现。无需新供应或重复已通过profile；这不是把旧源码执行重签为merge HEAD执行。

## 原执行证据与明确边界

本次重新读取并核验 `06-review-da16dfc-inputs.json` 及 `06-observer-f540927-inputs.json` 的2021个不同文件身份；最终索引单独绑定23份报告和699个raw日志。它们继续引用实际源、recipe、SDK、公开header/archive、CLI/C APE、原Node可执行文件/flags和raw字节。完整原件入口仍为[首次验收](validation-06.md)、[da16组合修复](validation-06-review-fix.md)、[f540观察修复](validation-06-observer-fix.md)和[最终两轴聚合](review-06.md)。

| 固定源码/原件 | 实际执行与范围 |
| --- | --- |
| f540 `06-observer-abort-{c,windows}-f540927/report.json` | 两宿主各九项普通公开C、五项单列受控GC；Windows消费相同Ubuntu供应字节 |
| f540 `06-observer-oracle-{linux,windows}-f540927/` | 普通锁定flags各11项Abort、两项constructor差分通过 |
| f540 `06-observer-gc-oracle-{linux,windows}-f540927/report.json` | 各七项显式额外`--expose-gc`探针通过，与普通差分分开 |
| f540 `06-observer-shared-budget-f540927/{linux,windows}/report.json` | 同一公开C字节/CJS-first原fixture，EE/ET共享低额拒绝、移除复用、身份与清理通过 |
| f540 own engine45 | 实际1000次生命周期及公开C编译通过；loop68未因本次单观察判定修复重复执行 |
| da16 `06-review-{events,cjs}-{c,windows}-da16dfc/` 与普通Oracle四套suite | 05/06/11及具体constructor接缝真实组合执行：events 28/29、CJS各四项；普通Abort11/events12/CJS5/constructor2；已声明两个events差异保持mismatch |
| da16 engine45/loop68及受控责任原件 | 各实际千次生命周期；held TLS在CLOSED仍保留data/operation/helper，退出/join后才退役；unknown-fclose为cleanup-incomplete、destroy BUSY |

f540完整06旧语料及新共享/diamond/移除恢复覆盖公开预算/默认/回滚、owner timer/回调内计费、stop/close/FAILED首因、监听异常及实际退役。原两项fixture末尾timer期望的失败和独立公开观察证明保持原件；最终检查在callback返回后的真实边界，不把逻辑取消当作物理退役。普通Node保持锁定flags，受控GC不晋级普通平台或任意时点eager collection；npm未使用。

## 完成与后续

06仅本票已审组件、观察保留/预算/错误/退役及匹配定向验收completed，Status仍ready-for-agent。保留05/11已接收实现，07只包含具体eager constructor-value前置接缝；frontier为07、09，08仍被07阻塞、10仍被09阻塞、12仍被08阻塞。未签发父M3完成、正式五宿主、实际64K、耐久、strict最终门禁或release-ready。没有CI、推送、PR或工作树清理；原工作树和原raw由根协调者后续处理。
