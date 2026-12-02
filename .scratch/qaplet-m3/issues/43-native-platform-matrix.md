# 43: 五原生合同与生命周期验收

**What to build:** 五原生各跑适用合同、1000 生命周期与100 混合场景，平台缺失保持可见。

**Blocked by:** [42 可搬迁 CLI/SDK 与包外 C 应用](42-relocatable-sdk-c-host.md)

**Status:** ready-for-agent
**Execution state:** in_progress
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q49、Q50
**User stories:** US-138、US-139
**Contract coverage:** B24
**Acceptance coverage:** AC-M3-01、AC-M3-02、AC-M3-03、AC-M3-04、AC-M3-05、AC-M3-06、AC-M3-07、AC-M3-08、AC-M3-09、AC-M3-10、AC-M3-11、AC-M3-12、GX-10

## Acceptance criteria

- [ ] Linux x64、Windows x64、macOS x64、macOS ARM64、Linux ARM64逐一消费固定供应输入，对全部声明AC/GX的适用公开合同实际运行。
- [ ] 各目标至少1000次Node应用创建/关闭/销毁及100次混合资源场景，固定warmup基线并记录真实次数/结果与资源退役。
- [ ] TTY/Console、Unicode、路径/权限、信号按真实backend适用矩阵验证，NodeOracle优先同OS/arch；unsupported负测不提升为支持。
- [ ] 每个已声明方法/选项/生命周期有实际case和精确差异，缺必需目标/case或fail/skip/not_run/timeout不能签发正式通过。
- [ ] OS/kernel/CPU/arch/页大小、运行方式、source/recipe/SDK/APE/消费者/Oracle/npm/raw日志独立绑定；旧成绩和local_complete不填充新平台。
- [ ] 实际64K与额外Linux/Windows10000+1h由45/46独立取得，本文不替代它们；问题修复改变输入时重跑受影响平台。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票按父规格对应正式门槛验收；缺必需目标/原件不得标完成。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29：固定 #42 供应的 Linux x64 和 Windows x64 分别完成 1,000 个 Node 生命周期和 100 个混合周期。原生平台矩阵严格重放为 `incomplete`。三个原生目标无原件，两个本地目标仍有合同差异及未运行路由。当前输入、原件及缺项见[本地进展](../validation-43-native-platform-matrix.md)。

2026-11-29，新供应 `48b9423` 在两端各重跑 1,000 次生命周期和 100 次混合资源，均通过。严格矩阵的 Ubuntu 行通过 85 项，Windows 行通过 84 项，各保留两项已知差异，分别还有 346 和 348 个必需项未计分。三个原生目标待执行，部分专用 C、终端／信号、子进程及原版应用报告仍待接入。执行状态为 `in_progress`。[当前供件和原件](../validation-48b9423-platform.md)

2026-11-30，接入五个 GitHub 原生目标的固定 Node 差分和 1,000／100 验收。Darwin 已实现原生 CPU／Rosetta、Mach-O、私有进程组及 XNU 资源观察。实际 macOS x64／ARM64 和 Linux ARM64 仍待在新供应上运行。第 43 票保持 `in_progress`。[CI 接入和原件](../validation-github-ci.md)

2026-11-30，保存两轮 GitHub 五个目标的原始 ZIP。`0fb9b96` 通过两种 Linux、两种 macOS 的 1,000／100，以及 Windows 的混合 100 次。Windows 两轮在第 122 次销毁后超出资源基线，第二轮实测 150 个句柄，基线 149，线程仍为 7。两轮同供件的 Windows 本机 1,000 次严格复核均通过。五平台固定 Node 实跑保留兼容差异及必需矩阵缺项。本票为 `in_progress`。[两轮结果与原件](../validation-github-ci.md)

2026-11-30，第三轮的两种 macOS 已通过修正后的 `chdir` 原生差分。两种 Linux 和两种 macOS 再次通过 1,000／100，Windows 的 100 次通过，第 122 次生命周期仍超基线，新诊断确认额外槽位类型为 `Event`。同供件 Windows 本机 1,000 次通过。五原生矩阵仍有兼容差异和 339–348 项必需目录未运行；封存 `48b9423` 的新增搬迁回读保留原供件身份。本票继续为 `in_progress`。[第三轮原始作业与矩阵](../validation-github-ci.md#第三轮验收)

2026-11-30，第四轮 `5fb8cac` 的 Windows 第 122 次销毁后超出一个句柄。原始诊断确认新增 Event 位于当前线程的 Cosmopolitan 缓存。具体触发 I/O 待证，保留原始失败和固定资源门禁，正在验证测量前初始化有界缓存的做法。本票继续为 `in_progress`。[第四轮诊断](../validation-github-ci.md#第四轮验收)

2026-11-30，`de4170b` 的五个 GitHub 原生目标均通过 1,000 次生命周期和 100 次混合资源。Windows 复核全部 1,000 个销毁屏障，每次均为 150 个句柄，基线为 150，线程不超基线 7。初始新增 Event 的实际触发 I/O 仍待证。固定 Oracle 差异及必需目录缺项保留，本票继续为 `in_progress`。[第五轮工作负载和原件](../validation-github-ci.md#第五轮候选本地验收)

2026-11-30，合入的 `04-discovery` 映射用冻结套件重读第五轮五个原生目标的内建模块发现原件，每个目标新增一项通过。独立归档重放和改写原始输出的负测已完成，历史报告仍各归属原供件。正式目录仍有 338–347 项必需用例未运行，执行状态保持 `in_progress`。[原始套件与矩阵](../validation-github-ci.md#第五轮候选本地验收)

2026-11-30，五个原生 CI 目标的 Oracle 路线接入 #36 的 8 项 `spawn` 和 #37 的 17 项 `execFile` 公共差分，两个 Linux 目标另接入 2 项 SIGTERM 后的竞态。以封存的 `de4170b` Ubuntu SDK 和签名 Node 输入本地执行并重放，Ubuntu WSL x64 的 27 项和 Windows x64 的 25 项均通过。重放拒绝更新了摘要的产品 argv、继承 stdin、Unicode PATH 副本及 Windows SDK 子程序改写。两种 macOS 和 Linux ARM64 的新增路线仍待真实执行，POSIX 空管道继承与专用 SDK C 用例仍待接入。执行状态保持 `in_progress`。[本地原件与回读](E:/qaplet-m3-build-work-20261129/43-child-oracle-ci/)

2026-11-30，冻结第五轮供件新增 Buffer 实际差分，在 Windows x64 与 Ubuntu WSL x64 各通过 18 项必需目录和 13 项补充夹具。改写固定夹具或原始输出时，读取器拒绝被改写的 `09-construction`。这一分数对应原夹具的断言，`Buffer.allocUnsafe` 的独立存储断言、C 限额与 NaN 表示由各自专项提供。子进程的 25 项 Windows 与 27 项 Ubuntu 原件也已在工作树清理后复核。其它三个原生目标及剩余目录仍待验，执行状态保留为 `in_progress`。[新增验收及原件](../validation-github-ci.md#新增原生用例与-64-kib-验收)

2026-12-01，第七轮原版 Commander 在五个 GitHub 原生目标各通过 12 项，独立读取原件确认 60 项。三平台历史 C9 的 1,000／100 通过。两份同提交 Windows 原件均在 Node 混合的稳定 OPEN 资源断言失败。实际辅助执行者回收修复和 CJS U+0000 修复进入第八轮。第七轮五行严格矩阵仍各有 295–304 个必需项未运行，执行状态为 `in_progress`。[第七轮 GitHub 验收](../validation-github-ci.md#第七轮-github-验收) · [第八轮候选](../validation-github-ci.md#第八轮候选)

2026-12-01，第九轮五端耐久和当前已计分项通过，旧 Oracle 作业失败保留原件。第十轮接入 18 项模块格式和 7 项检查点差分，五端耐久仍通过。Intel Mac 的 12-long-query 触发实际产品活跃期限，四端通过。最新矩阵各有 270–279 项必需合同仍未运行，本票继续为 in_progress。[第九、十轮 GitHub 原件与独立回读](../validation-github-ci.md#第九轮-github-验收)

2026-12-01，第十一轮 `25f5b28` 的五个 GitHub 原生目标通过当前已接入的原生合同和 1,000／100 耐久。Intel Mac 用原 50,000 字符夹具复验通过。五端每行仍有 233–242 个必需合同未运行，本票继续为 `in_progress`。[第十一轮原件和回读](../validation-github-ci.md#第十一轮-github-验收)

2026-12-01，Ubuntu WSL x64 和 Windows x64 使用同一供件完成并独立回读八项 Abort／EventTarget 包外 C 合同。旧夹具在应用自然结束后仍要求保留监听的五项失败各自留存。新夹具核对自然结束、监听与 timer 退役，受控内存及 GC 回归单列。其余原生目标待新一轮实跑，第 43 票继续为 `in_progress`。[证据原件与拒绝对照](../validation-43-abort-c.md)

2026-12-01，第十二轮 `ba7d249` 五个 GitHub 原生目标均通过当前接入的验收与 1,000／100 耐久。独立复核涵盖八份原件、五个平台的 Commander 和两端真实终端的 Clack。五端每行仍有 207–216 个必需合同待执行，本票继续为 `in_progress`。[第十二轮原件和回读](../validation-43-round12-verified.md)

2026-12-01，第十三轮 `fba4ca49` 的五个 GitHub 原生目标通过当前接入的验收与 1,000／100 耐久。独立回放确认实际长等待和本轮新增的 AbortSignal C、定时器结果。五端每行仍有 193–202 个必需合同待执行，本票继续为 `in_progress`。[第十三轮原件和回读](../validation-43-round13-verified.md)

2026-12-01，第十四轮 `0d8794b9` 的五个 GitHub 原生目标通过当前接入的验收和 1,000／100 耐久。八份原件经独立回放，每台通过 258–262 项，尚有 167–175 项必需合同待执行。本票继续为 `in_progress`。[第十四轮原件和回读](../validation-43-round14-verified.md)

2026-12-01，第二十轮 `c2c8543f` 的五个 GitHub 原生目标通过当前接入的验收与 1,000／100 耐久。独立回读核对八份原始归档和 Intel Mac 参数恢复。同提交 M0 Full 已通过，实测 64 KiB 来宾的 241 项均通过。五端每行仍有 136–143 个必需合同待执行，本票继续为 `in_progress`。[第二十轮原件和回读](../validation-43-round20-verified.md)

2026-12-01，Windows x64 和 Ubuntu WSL2 x64 在同一份 R20 本地封存 SDK 上通过并独立重放 `22-writable-budget`、`23-readable-budget` 及既有产品 CLI 的 `23-readable-default-limits`。Windows 与 Ubuntu 分别核对完整退役和标准流原件。另三个原生目标、Stream identity 和 Node Oracle 对照仍待接入。第 43 票继续为 `in_progress`。[本地原件与拒绝对照](../validation-43-stream-c.md)

2026-12-02，第二十四轮的五个 GitHub 原生目标均通过 1,000 次生命周期和 100 次混合资源验收。独立回读逐一复核八份原始 ZIP，每台新增 13 项通过，并保留八项 process 视图 C 的归档缺项。两台本地宿主已验证归档修复，五个平台仍待回读新原件。本票继续为 `in_progress`。[第二十四轮原件和回读](../validation-43-round24-verified.md)

2026-12-02，第二十轮封存供件的 util／console 在 Ubuntu WSL x64 和 Windows x64 各通过六项原生运行。文件归档独立回读每端确认五项必需目录结果，实际持有与分配拒绝按受控范围留证。其余原生平台待实跑，执行状态仍为 `in_progress`。[本地原件与回读](../validation-43-util-console-c.md)

2026-12-02，第二十八轮五个 GitHub 原生目标均通过已接入合同和 1,000／100 耐久。八份原件的独立回读确认每端新增 17 项通过，并恢复第 27 轮归档遗漏的 8 项 Process View 证据。本票继续为 `in_progress`。[第二十八轮原件和回读](../validation-43-round28-verified.md)

2026-12-02，第三十二轮五个 GitHub 原生目标各通过 346–351 项，并完成 1,000 次生命周期和 100 次混合资源验收。八份原始 ZIP 已独立回读。每个目标仍有 78–85 项必需合同待执行，第 43 票继续为 `in_progress`。[第三十二轮原件和回读](../validation-43-round32-verified.md)

2026-12-02，第三十五轮的五个 GitHub 原生目标均完成 1,000 次 Node 生命周期和 100 次混合资源验收。八份原始 ZIP 独立回读确认每端通过 356–366 项，尚有 64–71 项必需合同待运行。第 43 票继续为 `in_progress`。[第三十五轮原件和回读](../validation-43-round35-verified.md)

2026-12-02，第 38 轮五个 GitHub 原生目标均完成 1,000 次生命周期和 100 次混合资源。八份原始 ZIP 已独立回读，两种 macOS 各保留 `26-options` 与 `26-numeric-flags` 失败。修复后的新配方待五个目标实跑。第 43 票继续为 `in_progress`。[第 38 轮原件和回读](../validation-43-round38-verified.md)

2026-12-02，R41 补充验收在 Ubuntu WSL2 x64 的独立网络命名空间中使用 `240d7f0` 封存供件，实际仅有回环接口，进程有效 capability 为零。`43-same-supply-relocated` 和 `03-sdk-entry-boundary` 均通过。[网络隔离和执行原件](F:/qaplet-m3-build-work-20261201/r41-relocated-offline-verified/namespace-result.json)
2026-12-02，`21-exception-public-c` 接入五个 GitHub 原生目标。Ubuntu 在 SDK 包外编译并审计同一份公开 C Host。本地 Ubuntu WSL x64 和 Windows x64 使用 `93dc8bf` 密封 SDK 和同一 Host，各执行并回读十种场景。两端的 `held-close` 都保留 `first` 轨迹，关闭时观察到一项操作、两个数据字节和一个 worker，实际静止后计数均为零，worker 已取消且 Runtime 已销毁。离线回读拒绝重新计算摘要的轨迹、静止计数、取消状态和错误命令，也拒绝缺少原始观察或出现禁止事件文件。缺少用例时保留 `not_run`，即使收集摘要仍为通过。Linux ARM64 和两种 macOS 等待 GitHub 实跑，受控故障探针继续各自留证。第 43 票继续为 `in_progress`。[原始证据 ZIP](F:/qaplet-m3-build-work-20261201/m3-exception-public-c-proof/originals.zip) · [归档身份](F:/qaplet-m3-build-work-20261201/m3-exception-public-c-proof/archive-identity.json) · [供件及源码身份](F:/qaplet-m3-build-work-20261201/m3-exception-public-c-proof/source-and-payload-identity.json)

2026-12-02，第 50 轮 `f51280e0ef6db2e5b0b1474fa3ce5ff519d75296` 的五个 GitHub 原生目标均完成 1,000 次生命周期和 100 次混合周期。九份提供者 ZIP 已逐一复核，两种 ARM64 的监听器 GC 用例和 Intel Mac 的活跃期限用例各保留一项未通过。严格矩阵为 `incomplete`，第 43 票继续为 `in_progress`。[第 50 轮原件和回读](../validation-43-round50-verified.md)

2026-12-02，第 51 轮 `923caf0` 的五个原生目标均完成 1,000 次生命周期和 100 次混合资源。十五份原始归档已复核，两种 ARM64 各有一项 Path 堆预检失败，两种 macOS 的包与模块 Oracle 用例保留待运行。M0 的 64 KiB 来宾和 Full Core 独立回读通过，M0 总门槛保留 Windows 原生回收失败。第 43 票继续为 `in_progress`。[第 51 轮原件和回读](../validation-43-round51-verified.md)

2026-12-02，第 52 轮五个原生目标各完成 1,000 次生命周期及 100 次混合。16 份原 ZIP 已独立回读，两种 macOS 各有 132 项缺项，其他未通过项也保留各自结论。本票保持 `in_progress`。[第 52 轮原件和回读](../validation-43-round52-verified.md)

2026-12-02，第 53 轮的五个原生目标均完成 1,000 次生命周期和 100 次混合。16 份原始 ZIP 已核对并保存；两个 x64 目标和两种 macOS 的未通过合同仍有待解决。本票继续为 `in_progress`。[第 53 轮原件和回读](../validation-43-46-round53-verified.md)
