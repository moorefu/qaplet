# 第 21 票拒绝批次复审修复

修复从包含已接收第 14、22 票的集成提交 `041eb7c003273d69a7cfc3257ab5dbd62b016d9b` 开始，合入原候选 `9509f460ee79dd85278dc13071a0a8ccbf28985d`。保留原 overlay 和原配方历史。新组合沿用第 14 票的十一项 overlay，依次应用原拒绝事件 patch 及本次修复。Ubuntu 从现有 Bellard Git 对象离线重放，逐项核对 pristine 及 patched 全量清单。

## 固定反例与受控供应

- 测试提交 `c28d9c4fbf65224018bc1e122aca45e3a990dee8` 保存复审的四份公开 fixture 原字节。固定 Windows Node v24.21.0 对四项均通过。旧 Ubuntu SDK `0d41fb00877d459538702d40ada6078955edbb99` 在同字节 fixture 上复现三项差异，迟加处理重入用例通过。有效报告为 `out/qaplet-m3/21-repair-red-windows-native/report.json`，SHA-256 `dd0eb3f5348c63cba9f11e47c49aad205cd83df35241720f1e05734f294bd1f7`。受限 Windows 进程中的首次回放超时，原件保留在相邻目录。
- 报告初始拒绝前固定当前成员。在前一监听器中给该批后续 Promise 补加处理器，后续 Promise 仍按原身份交付。初始监听器抛错时释放当前批次余项，再交给普通未捕获异常流程；独立迟加处理队列按原路径实时推进。Error 的惰性栈记录、显式删除和重新定义的自有属性可区分，分类直接查看对象状态，无需执行 accessor 或 Proxy。
- 选型源码 `0f2aed27a77d37fa7e67f767a79ae487c4b93b88`。受控 SDK 工作流及原件位于 `out/qaplet-m3/21-repair-sdk-controlled-0f2aed2/`。Ubuntu 和 Windows 对同一 CLI 分别通过仓库 6 项、保留原件 32 项及复审保留的 1 项 ESM 重入检查点。最后一项核验拒绝监听器安排的 nextTick、catch、迟加处理及其中安排的 Promise job 的顺序。Ubuntu 另以该供应的静态库及原样保留引擎头文件运行独立 engine probe。固定受控输入 ID 为 `582eedb28bb05bf0d2882088955613b74ebccfb534ae208ff7c140c217f0ec8b`。
- 固定父索引的 SHA-256 后，回放逐一核验当前宿主原报告、fixture 索引，以及两者共同标记的 fixture。向两个受保护原件的独立副本各新增一个空格后，runner 分别拒绝 `win-x64.json` 和 `fixture-index.json`，均在零项用例执行时退出 1。原件保留于 `out/qaplet-m3/21-repair-tampered-*-replay/`。
- 新包外 C 用例通过公开 Host marker 观察首个拒绝事件。单 job 配额把第二个拒绝留给后续 drive，真实 worker 同时占满一个 operation。Runtime 关闭后引擎持有归零，剩余拒绝与用户退出回调均未交付，真实 worker 仍计费，零时限 quiesce 未完成且 destroy 返回 BUSY。释放门闩后观察取消，完成退出和 join，quiesce 与 destroy 成功。受控 Ubuntu 原件记录 close 时 operation/data/thread 为 1/2/1，退役后为 0/0/0。使用公开 Host marker 避开同一有限 operation 预算中的文件 API 请求。

## 普通供应

晋级只修改 canonical `lock_state`，选型原件保存在 `toolchains/m3-21-rejection-batches-candidate.lock.json`。当前 QuickJS patched source 为 `5f1561ebedd31b1ba83865e34c8fa75092266f0e246eea8760487432014ae11d`，有序 patchset 为 `92acba7e3bab5e69bfbf39e9335a4ba8a8fdc5f3a2d33808943a0a99fe4c4075`，pinned 锁 SHA-256 为 `841f7ee94feccd8c2960aa7a77a321ed622c4358cd7feecc18af9b6f63092e6a`。Ubuntu 受控与 Ubuntu 普通供应保留独立源提交和报告。

普通供应固定源码为 `bc2a2cec31312400204267d0def4012ec028457d`。114 条 producer 命令的原始记录位于 `out/qaplet-m3/21-repair-sdk-ordinary-bc2a2ce-fixed/`。
独立逐字核验覆盖 1,766 个冻结 Git 文件、1,064 个 SDK 配方文件、863 个唯一 SDK ZIP 成员及其 CRC。核验收据为 `out/qaplet-m3/21-repair-fixed-ordinary-supply-verification.json`。

| 普通供应对象 | SHA-256 |
| --- | --- |
| SDK 配方 | `3d97f59a8de04b6a2c3252fcefc417b3df1f532694565894afd86bf4648600bb` |
| SDK aggregate | `ee0bb8219992e3a432e4b4f0dfcb807db4aa62bb85a717387c67deb6d9d32d11` |
| SDK ZIP | `c889cf6f48347fde3b695e63f9fc80ea6969bd62adf0faf5f7c88bcbcea4a715` |
| CLI APE | `780cf891fd84d08d929bd611df89dd8d2c7898c2e293402fd9927f37e795fb7f` |

普通包外 C 两宿主各通过 10 项，包含显式删除后重定义 stack accessor、Proxy 和持有 worker 的 close 负例。两边的 `held-observation.json` 均记录从 1/2/1 到 0/0/0 的实际退役。独立链接故障两宿主各通过 3 项，继续观测 allocation 和时钟首因。C 编译与消费见 `out/qaplet-m3/21-repair-ordinary-c-*/`。

首次辅助回放从旧 checkout 读取能力矩阵，普通 CLI 退出 0 而矩阵对比失败。重跑将辅助矩阵和源 fixture 显式绑定到冻结供应 checkout。同一普通供应在两宿主分别通过仓库 6 项、保留原件 32 项、产品负测与能力对比 6 项。另复跑检查点 13 项、强退出 28 项和自然结束 12 项，原件在 `out/qaplet-m3/21-repair-ordinary-cli-*-fixed/`。

最终 runner 对每份 fixture 输出其实际检验及改写所用字节的身份。两宿主以普通供应各重放 32 原件，报告位于 `out/qaplet-m3/21-repair-bound-reference-*/`。

组合供应继续覆盖第 14、22 票。两宿主各通过 18 项 ESM/CJS 互操作、1 项 Stream 内建同步、5 项 CJS、9 项 JSON，以及同字节包外 C 互操作配额用例。嵌入 NUL 导出名按已记录差异再次核对。两宿主各通过 Writable 44 项，使用同字节的 Ubuntu 包外 C APE。首次 Windows Writable 辅助执行在 Ubuntu C 报告完成前达到等待上限，保留其 43 项结果。绑定已完成 C 报告的重跑通过 44 项。组合原件位于 `out/qaplet-m3/21-repair-composed-validation/`。

验证索引 `out/qaplet-m3/21-rejection-repair-evidence-index.json` 绑定 60 份报告及 10,887 个文件，SHA-256 为 `2c4dbb1ee72252fc72024d630521afb6c6746ac955a9b6266d1510ce8944f848`。本轮使用 Ubuntu 22.04 WSL x86_64 和 Windows x86_64，未引入 npm 输入。macOS、FreeBSD、原生 ARM64、64 KiB guest 和耐久门禁继续由相应后续票核验。
