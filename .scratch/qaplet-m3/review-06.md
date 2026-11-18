# 06 首次独立审查

固定 base `6d885a8013cf81dc5ce21fac631e968a70cf8d64`、交接 head `31f5d007a86740821bea3034655b4149d435ba74`，实际供应为 `6e362cf842ac289560c74e2471288cc3d7cd5a4b`。两轴分别生成、验证 packet，以新鲜上下文审查；以下在两份报告收齐后聚合。原件位于 `out/qaplet-m3/reviews/06-6e362cf/`。06 暂不签发根验收。

Standards：零文档规范违反；一个 P3 Fowler 建议，JS/C 接缝以 unnamed numeric operations 和通用 helper 相互对应，可给具体操作和 dispatcher 命名，避免手工跨语言推断。该项是维护性判断，不是已观察的运行错误。

Spec：两个已复现问题。P1 为 composite 仅作为 EventTarget 的 signal option 时没有开始跟随 source，source abort 后用户监听仍会运行；同一原始 fixture 在固定 Node 成功、供应 Windows CLI 失败。P2 为一个 composite 完成时无条件清除其所有 source 的 native root，使仍有独立 abort 监听的 timeout source 可能被收集；原版 Node 的显式 `--expose-gc` 与供应受控 GC C consumer 的同 fixture 结果不同。第二项仅为受控引擎证据，不签发普通平台支持。

新的独立实施者将修正观察/跟随及各保留原因的实际所有权，停止清除仍由其他 observer 持有的 root，并处理或说明可选命名建议。应以公开 CLI 和包外 C 重现 red，再固定修复供应；先前 10 项双平台 Node 对照、九项普通 C 与独立 GC probe 的通过仍保持原源码身份。05 的新警告/once 修复和 11 已审 CJS 组件已在主集成，新的 06 修复需合入并保留它们；组合 constructor-value 接缝与跨票新配方须单独核验。

## 组合修复供应后的复审

固定 base `8551e92600ac1e297330ac8b94cdc366c73067cc`、交接 `22007d2f324300425de5312930cf92ae4c71214d`，实际供应 `da16dfc2f2283b83d2867cf6e12d6fd264c4c68e`。该供应保留已审 05/11、修复两项原反例，并纳入 07 实际需要的 eager constructor-value 接缝与具体操作命名。两轴材料重新生成、验证，各轴只收到本轴前次报告。以下在新两轴报告收齐后记录；原件位于 `out/qaplet-m3/reviews/06-da16dfc/`。

Standards：零文档规范违反、零新建议，原 P3 命名建议已关闭。Spec：两项原反例已修复，但新增一个受控 GC 的 P2：两个仍被观察的 any() 共享 timeout 时，第一个组合完成触发 root 重算，排除了剩余 compositeLink observer，timeout 会被收集而无法满足另一个仍存活组合。原版 Node 的受控 GC 成功、供应受控 C 失败；这是实际保留责任问题，未据此声称普通平台差分通过或失败。

其余组合原件保留自身通过范围：双平台普通 abort、EventEmitter、CJS、constructor identity suites，包外 C、受控 cleanup-incomplete 负测、根补充的 CJS-first EE/ET 共享低额拒绝/恢复、engine 45/loop 68 及各实际千次生命周期均已执行。根复核了 1,045 项原件身份及 241 个配方文件。新鲜实施者将统一核对普通 abort listener、signal-option binding 和仍活跃 composite-link 的观察责任，补共享/传递/最后移除反例；当前 06 继续等待修复及复审，不把已有局部通过外推为全部保留关系正确。

## 共享观察责任最终复审

固定 base `22007d2f324300425de5312930cf92ae4c71214d`、交接 `aa2e8eaa9c437d7ca2cbd14249dae2cf4baa1e9a`，实际供应 `f540927b176bb817d7a3f8bcbda8a8398c98d721`。新实施者仅将仍活跃 compositeLink 纳入已有统一观察判定，并补共享 timeout、diamond 和移除后重新观察用例。两轴 packet 分别生成并验证，各轴只收到自己的前次报告；以下在新两轴报告均返回后聚合，原件位于 `out/qaplet-m3/reviews/06-observer-f540927/`。

Standards：零文档规范违反、零建议；观察责任仍归具体 Abort 模块，未新增 ABI 或泛化生命周期，受控标记与最终关闭/静默屏障符合仓库规则。Spec：零新发现，前次 P2 已关闭；剩余共享 composite observer 保持 timeout root，最终 host 检查对应 callback 返回后的真实观察点，没有把逻辑取消冒称物理退役。

新供应的 Linux/Windows 各九项普通包外 C 和五项独立受控 GC 通过；固定原版 Node 的普通 abort/constructor 及受控 GC 各自通过，根补充 CJS/ET 共享低额度用例也通过。新配方 engine45 通过，未重复配方以外没有变化的旧 loop68；旧 da16 结果仍保留旧身份。原来两个新 fixture 的 host footer 错把 await/import 后边界当作 timer callback 内部，将其从2修正为实际仍占用的1项；旧失败、独立公开快照证明及仍验证 callback 内占用的既有 timeout-host 用例全部保留。原版 Node 跨任务 GC 对照只证明实际测试的可达性，不外推任意时点 eager collection。

根复核了244个配方文件与供应原字节，原件索引 `out/qaplet-m3/06-observer-f540927-inputs.json` 绑定23份报告和699个原始日志；独立根校验位于本轮 review 目录 `root-byte-verification.json`。现在可交给新鲜 merger 合入已审组件；本段本身不签发最终合并、正式 M3、多平台或 release-ready。
