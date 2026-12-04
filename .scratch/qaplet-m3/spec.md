# 正式 M3：Node 兼容模式、模块系统与交互 CLI 实施规格

**Status:** ready-for-agent
**Confirmed:** 2026-11-07。Q1–Q53 已逐轮确认并达成整体共同理解；本次 `/to-spec` 将其整理为正式合同，不重新访谈。
**Execution state:** not_started。本规格发布不表示开始实现、原包已经全部核验、任何新增平台通过或正式 M3 完成。
**Design:** [Q1–Q53 已确认设计](design.md)、[领域术语](../../GLOSSARY.md)、[正式 M3 基线](../../docs/plans/qaplet-v1-implementation-plan-v1.5.md#m3--node-核心-api--esm-cjs--package-resolver--tty)。
**Baseline:** [M1 规格](../qaplet-m1/spec.md)、[M1 已完成证据](../qaplet-m1/final-review-validation.md)、[M2 规格](../qaplet-m2/spec.md)及[当前实施范围](../qaplet-m2/README.md)。M2 未完成的正式验收继续独立保留。
**Architecture:** [ADR 0005](../../docs/adr/0005-m1-runtime-lifetime-boundary.md)、[0006](../../docs/adr/0006-m1-frozen-module-identity.md)、[0007](../../docs/adr/0007-m1-cooperative-resource-failure.md)、[0008](../../docs/adr/0008-node-mode-and-host-process-boundary.md)、[0009](../../docs/adr/0009-node-module-cache-boundaries.md)、[0010](../../docs/adr/0010-node-application-and-active-execution.md)、[0011](../../docs/adr/0011-node-exit-and-managed-resources.md)、[0012](../../docs/adr/0012-node-capability-source-and-api-shape.md)。
**Testing boundary:** 沿用 Q5／Q47／Q53：公开 CLI＋包外纯 C Host，同一原始 fixture 的固定 Node Oracle 差分；真实 OS/终端验证资源行为，独立故障与引擎探针补充敏感事实。

## Problem Statement

应用作者需要运行真实的文件 CLI 和交互向导。现有 Qaplet 已有 Runtime、文件 ESM、Host Module 和通用原生异步能力，但这些能力不等于 Node 的模块解析、CJS 缓存、Buffer/Stream、process、调度、readline 或退出语义。仅让一个 npm 包能够导入，不能证明其参数错误、重定向、取消、Unicode 和清理路径可用。

嵌入宿主需要在同一进程中隔离不同 Runtime 的 env/cwd 和应用结束责任。应用的 process.exit 不能终止宿主；一次驱动返回、入口完成、应用结束、Context 释放和原生资源回收必须可区分。长时间等待用户输入不应耗尽执行额度，而无限微任务、无界缓冲和物理未退出的任务仍需有限约束。

维护者需要一份可查询且有证据的 Node 兼容子集。真实身份、平台差异、暂未支持的 API 和尚未运行的验收必须保持可见，不能由版本号、模块存在、旧阶段成绩或少数 happy path 推导为完整支持。

## Solution

增加创建后固定、显式启用的 Node 兼容模式，在既有单主 Context、固定 owner 的 Qaplet Runtime 上承载一次 Qaplet Application 启动。提供声明的 Node 内建模块、ESM/CJS/JSON 互操作、Package Resolver、实例 process 视图、Node 检查点及应用结果；继续复用通用 Loop、WorkPool、Process 和原生清理机制。

以文件 CLI 和包外纯 C Host 作为公开接缝，交付 Commander 文件转换 CLI 与 Clack 基础向导。使用固定原版 Node v24.21.0 对声明合同做同用例差分，采用有限活跃执行、内存、资源和队列预算；通过单一 Qaplet 能力矩阵同步运行时、SDK、CLI 与类型声明。

十二组验收覆盖每个声明方法、选项、生命周期及正负路径。Linux/Windows 可独立形成 Useful CLI 本地完成记录；正式 M3 仍要求五原生目标、实际 ARM64 64K、约定循环/长测、严格证据和独立审查。

## User Stories

### 模式、SDK 与所有权

1. 作为 CLI 用户，我希望显式选择 Node 兼容模式，以便运行声明支持的 Node 文件应用。
2. 作为既有用户，我希望旧 run/eval 保持原合同，以便升级后不会重新解释旧应用。
3. 作为 SDK 集成者，我希望独立创建 Node 模式 Runtime，以便清楚选择新增语义。
4. 作为 SDK 集成者，我希望旧结构、枚举及 ABI 保持兼容，以便既有 C Host 继续消费 SDK。
5. 作为宿主开发者，我希望创建后模式固定，以便全局环境和解析规则不会运行中切换。
6. 作为宿主开发者，我希望单 Runtime 只启动一次 Node 应用，以便应用状态具有明确归属。
7. 作为宿主开发者，我希望多次驱动推进同一应用，以便接入自己的事件循环。
8. 作为宿主开发者，我希望暂时空闲与最终完成可区分，以便不会提前丢弃交互应用。
9. 作为 SDK 使用者，我希望 Node eval 明确拒绝，以便不会依赖未定义的源码上下文。
10. 作为 SDK 使用者，我希望线程和重入规则保持稳定，以便拒绝路径不会执行 JS。
11. 作为宿主开发者，我希望显式配置每条标准流，以便 Runtime 不意外接管宿主输入输出。
12. 作为宿主开发者，我希望创建输入被安全复制、借用资源保留期明确，以便不会留下悬空引用。
13. 作为 SDK 使用者，我希望查询有效限额、兼容目标和应用结果，以便判断实例实际能力。
14. 作为 SDK 使用者，我希望应用结束后仍显式 close/quiesce/destroy，以便掌握最终释放时机。

### 模块格式、解析与缓存

15. 作为应用作者，我希望 .mjs/.cjs/package type 按声明规则选择格式，以便模块不会被错误执行。
16. 作为应用作者，我希望无标记 .js 使用固定 Oracle 的语法判定，以便 ESM/CJS 行为可预测。
17. 作为应用作者，我希望运行时异常不会触发另一格式重跑，以便副作用不会重复。
18. 作为应用作者，我希望 require 与 ESM 使用各自的文件搜索规则，以便错误路径符合声明合同。
19. 作为包作者，我希望 exports/imports/main、自引用及 node_modules 可用，以便原发布包无需改写。
20. 作为包作者，我希望解析条件和符号链接 profile 固定，以便不同消费端选择一致入口。
21. 作为应用作者，我希望完整 file URL 区分 query/fragment，以便模块身份符合 Node 模式约定。
22. 作为 CJS 作者，我希望循环加载先缓存部分导出，以便循环图可正确工作。
23. 作为 CJS 作者，我希望普通执行失败后可重试当前模块，以便不会被旧 ESM 失败策略永久阻断。
24. 作为 CJS 作者，我希望读取、注入、替换和删除 require.cache，以便使用声明的缓存控制。
25. 作为应用作者，我希望配置缓存与执行缓存各有边界，以便重载不会意外重解析固定元数据。
26. 作为应用作者，我希望同步图 require(ESM) 可用而 TLA 图明确拒绝，以便互操作没有隐藏等待。
27. 作为包作者，我希望 CJS namespace、静态 named 和特殊导出按清单验收，以便不会收到伪造 live exports。
28. 作为应用作者，我希望 JSON、createRequire、require.resolve 和内建导出同步可用，以便完成真实包加载闭环。

### process、实例视图与真实身份

29. 作为嵌入宿主，我希望 env 修改限于当前实例，以便多个应用不会互相污染。
30. 作为嵌入宿主，我希望 cwd 修改不改变宿主进程，以便宿主其他线程继续安全工作。
31. 作为 Windows 应用作者，我希望盘符相对路径、UNC 和根相对路径经过真实验证，以便不会套用 POSIX 假设。
32. 作为应用作者，我希望 FS、path 和子进程读取当前实例视图，以便修改 env/cwd 后行为一致。
33. 作为应用作者，我希望已接受操作保存提交时视图，以便后续修改不会改变在途工作。
34. 作为模块作者，我希望相对导入仍相对调用模块，以便 chdir 不改变模块依赖。
35. 作为既有用户，我希望 qaplet:* 的初始快照及显式路径合同保持，以便混用时边界明确。
36. 作为 CLI 用户，我希望 argv 指向真实启动器与规范文件入口，以便参数和重启身份可诊断。
37. 作为 SDK 集成者，我希望显式提供应用 argv 并区分宿主与 JS launcher，以便不会误启动任意宿主。
38. 作为应用作者，我希望看到真实 Qaplet/QuickJS 版本，以便正确识别运行环境。
39. 作为维护者，我希望 Oracle 兼容目标单独查询，以便版本身份不会掩盖部分支持。
40. 作为应用作者，我希望 os.homedir/tmpdir 使用当前环境覆盖及 OS 回退，以便配置目录可预测。
41. 作为应用作者，我希望 process、Buffer、performance 与内建导出共享正确身份，以便跨导入状态一致。
42. 作为宿主开发者，我希望 process.exit 仅结束应用，以便嵌入进程继续服务其他 Runtime。

### 调度、预算与应用结束

43. 作为应用作者，我希望 nextTick 与 Promise 在 CJS/ESM/回调中保持声明顺序，以便异步逻辑稳定。
44. 作为应用作者，我希望配额暂停不改变检查点或 I/O 阶段，以便短驱动与连续驱动语义一致。
45. 作为应用作者，我希望 timer/immediate/I/O 按因果偏序验收，以便合理竞争不会被误判。
46. 作为交互应用作者，我希望纯输入等待不消耗活跃期限，以便用户可以停留超过三十秒。
47. 作为 SDK 使用者，我希望交还宿主的停留不消耗活跃期限，以便宿主调度不会误杀应用。
48. 作为宿主开发者，我希望 JS、GC 与同步 native 计入活跃账本，以便同步工作不能绕过预算。
49. 作为宿主开发者，我希望无限 nextTick/jobs 链受累计额度约束，以便不会无限占用 owner。
50. 作为宿主开发者，我希望可另设应用总 deadline，以便需要时限制总体等待。
51. 作为应用作者，我希望 beforeExit 可建立新工作并再次触发，以便自然结束前完成合法收尾。
52. 作为应用作者，我希望最终 exit 只同步执行一次，以便不会被异步工作再次复活。
53. 作为宿主开发者，我希望 process.exit 穿过 async/Promise 包装后仍阻止续行，以便强退出合同真实有效。
54. 作为应用作者，我希望普通异常和拒绝事件按默认 throw 策略工作，以便监听器行为可预测。
55. 作为 SDK 使用者，我希望 exitCode、应用原因、核心首因及原生清理分别报告，以便识别失败来源。
56. 作为维护者，我希望未结算 TLA 即使最终码为零也不被记成入口成功，以便结果不会失真。

### Buffer、Events 与有限资源

57. 作为应用作者，我希望声明的 Buffer 构造与静态方法可用，以便操作真实二进制内容。
58. 作为应用作者，我希望文本编码及非法/截断输入按 Oracle 处理，以便跨端数据一致。
59. 作为应用作者，我希望整数、BigInt 和浮点读写验证边界，以便不会产生静默越界。
60. 作为应用作者，我希望 Buffer 共享视图与复制有明确语义，以便修改与内存持有可预测。
61. 作为宿主开发者，我希望 allocUnsafe 也清零并公开这一差异，以便不暴露未初始化存储。
62. 作为宿主开发者，我希望单 Buffer 和 backing 总量受限，以便别名不会绕过实际持有计费。
63. 作为应用作者，我希望 EventEmitter 按同步注册顺序及正确 this 派发，以便已有事件代码可用。
64. 作为应用作者，我希望 once、重复监听和派发中增删保持合同，以便重入时不会重复或遗漏。
65. 作为应用作者，我希望监听查询、prepend 和删除通知可用，以便管理监听生命周期。
66. 作为应用作者，我希望无人监听的 error 正确抛错，以便错误不会被静默吞掉。
67. 作为宿主开发者，我希望警告阈值与监听硬限分开，以便 setMaxListeners 不解除资源上限。
68. 作为应用作者，我希望 EventTarget 与 EventEmitter 各遵循自身合同，以便 Abort 等 API 正常协作。
69. 作为 SDK 使用者，我希望预检超限仅拒绝当前操作，以便仍可处理错误并退出。
70. 作为 SDK 使用者，我希望实际分配或核心失败保留不可恢复首因，以便捕获异常不能掩盖损坏状态。

### Stream 与背压

71. 作为应用作者，我希望五种声明 Stream 类型及继承关系可用，以便组合真实数据管线。
72. 作为 Stream 作者，我希望核心 hooks、字节和对象模式可用，以便实现自定义流。
73. 作为应用作者，我希望 read/push/pause/resume/pipe/unpipe 按合同工作，以便控制消费速度。
74. 作为应用作者，我希望 write(false) 仍代表已接受数据，以便不会错误重试造成重复。
75. 作为应用作者，我希望 HWM 与硬队列限额区分，以便正确处理背压和容量拒绝。
76. 作为宿主开发者，我希望双侧及实例队列在接受前受限，以便大量流不能无限累积。
77. 作为应用作者，我希望跨块解码保留字符边界，以便 Unicode 不会因分块损坏。
78. 作为应用作者，我希望 end、drain、半关闭和 destroy 有不同结果，以便选择正确结束方式。
79. 作为应用作者，我希望 async iterator 和 pipeline 可用，以便逐步消费数据并传播错误。
80. 作为应用作者，我希望 callback 与 Promise pipeline/finished 保留各自通道，以便错误不会同步偷换。
81. 作为应用作者，我希望 pipeline Abort 销毁管线而 finished Abort 仅停止等待，以便取消责任明确。
82. 作为应用作者，我希望 finished 默认保留监听及显式 cleanup 可验证，以便不依赖错误的自动清理假设。
83. 作为应用作者，我希望正常输出排空包含 owner 回调交接，以便最后一段输出不会提前丢失。
84. 作为宿主开发者，我希望内部原生分块不凭空增加 JS 回调，以便 Stream 语义不受实现块大小影响。

### 文件、路径与逻辑 fd

85. 作为应用作者，我希望声明的高层 FS 有 callback/Promise/Sync 形式，以便选择合适调用方式。
86. 作为应用作者，我希望 Stats/Dirent、编码、flag、mode 和目录选项可用，以便处理真实文件。
87. 作为宿主开发者，我希望异步 FS 不在 worker 执行 JS，以便保持 owner 边界。
88. 作为应用作者，我希望 Sync FS 明确阻塞 owner，以便判断活跃预算及响应性。
89. 作为应用作者，我希望 open/read/write/close 保留短读写及游标，以便正确处理部分完成。
90. 作为应用作者，我希望 FileHandle 提供声明操作及在途关闭等待，以便不会提前释放文件资源。
91. 作为宿主开发者，我希望仅接受实例管理或明确映射的逻辑 fd，以便宿主 OS fd 不被误用。
92. 作为宿主开发者，我希望失效逻辑 fd 不命中新资源，以便关闭后复用没有别名风险。
93. 作为应用作者，我希望文件流与 autoClose/emitClose 责任清晰，以便选择由谁关闭文件。
94. 作为应用作者，我希望高层 API 不代关传入 fd，以便保留调用方所有权。
95. 作为宿主开发者，我希望整文件、目录、递归和打开文件数都有限，以便资源消耗可控。
96. 作为应用作者，我希望中途失败或 Abort 不假装回滚文件副作用，以便正确安排补偿。
97. 作为应用作者，我希望严格 UTF-8 字符串与 file URL 路径正确处理，以便字符和 URL 边界可诊断。
98. 作为应用作者，我希望 path 两种平台风格及 WHATWG URL 辅助可用，以便进行可移植路径操作。

### Timers、stdio 与终端

99. 作为应用作者，我希望 timers、句柄 ref/unref/refresh 与参数转换可用，以便控制存活和定时工作。
100. 作为应用作者，我希望 Promise timers 与 AbortSignal 基础能力可用，以便组合超时和取消。
101. 作为应用作者，我希望 performance.now 包含等待并明确实例起点，以便测量真实经过时间。
102. 作为 SDK 使用者，我希望 ignore 标准流形成 EOF/丢弃端点，以便对象身份完整且无隐藏接管。
103. 作为宿主开发者，我希望不安全或缺失的标准流映射在创建时拒绝，以便不会留下半接管状态。
104. 作为宿主开发者，我希望借用流关闭后保留宿主句柄及原 flags，以便宿主继续使用资源。
105. 作为 CLI 用户，我希望文件、管道和终端重定向都真实验证，以便输出行为可依赖。
106. 作为 CLI 用户，我希望二进制 NUL、Unicode、短写和断管正确报告，以便内容与错误不丢失。
107. 作为 CLI 用户，我希望慢消费者和大尾输出形成有限背压，以便不会无界缓冲。
108. 作为应用作者，我希望统一异步 stdio 差异可查询，以便理解显式 exit 的输出限制。
109. 作为宿主开发者，我希望自然排空与显式 exit/stop 取消分开，以便不会误报输出已发送。
110. 作为终端用户，我希望正常、异常、stop、失败和 close 都恢复模式，以便退出后终端可用。
111. 作为终端用户，我希望 resize、分块 UTF-8 和 emoji 经过真实终端验证，以便交互不会损坏输入。
112. 作为宿主开发者，我希望五秒原生清理未完成明确失败，以便不会用 unsafe destroy 掩盖后台占用。

### 子进程、readline 与信号

113. 作为应用作者，我希望 spawn/execFile 使用当前实例 PATH/env/cwd，以便子进程与应用配置一致。
114. 作为应用作者，我希望 argv、Unicode、空格和 pipe/inherit/ignore 经真实验证，以便命令不被错误转义。
115. 作为宿主开发者，我希望只继承授权的实例标准流，以便内部句柄不会泄漏或延迟 EOF。
116. 作为应用作者，我希望区分进程退出、输出 EOF、owner 交接和最终 reap，以便读完输出并正确回收。
117. 作为宿主开发者，我希望 unref 子进程仍受 Runtime 托管，以便应用结束时不留下孤立责任。
118. 作为应用作者，我希望 kill 只提供真实验证的信号，以便不会把温和信号静默变成强制取消。
119. 作为应用作者，我希望 execFile 超时、Abort 和 maxBuffer 保留部分输出并只结算一次，以便竞争结果可靠。
120. 作为应用作者，我希望 readline 行拆分、尾行和 EOF 区分取消，以便非交互输入也可用。
121. 作为 Clack 用户，我希望 prompt、write、光标、keypress 和 Promise question 可用，以便完整运行基础向导。
122. 作为终端用户，我希望编辑、粘贴及 escape 超限不会静默截断，以便输入结果可信。
123. 作为应用作者，我希望 raw Ctrl+C 走输入路径，以便与 OS 信号处理明确区分。
124. 作为 CLI 用户，我希望 SIGINT/SIGTERM 经安全入口交给 owner，以便满业务队列时仍可处理控制请求。
125. 作为宿主开发者，我希望 SDK 仅接收显式路由信号，以便不会安装影响进程的全局 handlers。
126. 作为 Windows 用户，我希望 Console SIGINT 与宿主注入 SIGTERM 分开声明，以便不会收到虚假的平台承诺。

### 真实应用、能力与证据

127. 作为应用作者，我希望固定原版 Commander 完成参数与文件转换，以便证明真实 npm CLI 可用。
128. 作为 Clack 用户，我希望 text/confirm/select、校验重试和 spinner 可用，以便完成交互配置。
129. 作为 Clack 用户，我希望取消、Ctrl+C 或 EOF 不写最终配置，以便失败不会留下伪成功结果。
130. 作为维护者，我希望锁定原发布包及完整传递依赖，以便离线复验无需安装脚本或上游改写。
131. 作为维护者，我希望 builtinModules/isBuiltin 表示实际注册身份，以便不把模块存在当成完整 API。
132. 作为应用作者，我希望未实现的方法和导出保持缺失，以便自然能力探测及错误形状正确。
133. 作为 SDK 使用者，我希望错误类型、字段、通道和原生错误域明确，以便诊断并采取正确恢复动作。
134. 作为维护者，我希望 CLI、SDK、类型和能力矩阵同源，以便支持声明不会漂移。
135. 作为维护者，我希望同一 fixture 在固定 Node Oracle 与 Qaplet 实跑，以便兼容结论可复验。
136. 作为维护者，我希望已知差异按 API/选项/平台/case 记录，以便不会整模块屏蔽回归。
137. 作为消费者，我希望搬迁后的 CLI/SDK 在离线且无运行时 Node/npm 时可用，以便独立分发。
138. 作为维护者，我希望本地完成、正式完成和 release-ready 分开，以便不掩盖缺失平台或后续门禁。
139. 作为维护者，我希望五原生及实际 64K 有循环与混合资源成绩，以便验证长期资源责任。
140. 作为维护者，我希望原件、强退出探针、长测和两轴审查严格绑定输入，以便缺失或矛盾证据不能签发通过。

## Implementation Decisions

### B01 — 显式模式与兼容基线

- Node 兼容模式由独立 M3 创建配置启用，创建后固定；继续使用通用 Runtime/Loop、一个存活主 Context 和创建线程固定 owner。SDK 不暴露裸 Context/引擎值，不启动隐藏 JS 线程。
- Node 模式每 Runtime 只接受一次应用文件启动；多次 pump/run_once/run 推进该应用。最终完成后重新启动需要新 Runtime，暂时空闲和有限驱动返回不构成最终完成。
- 旧 M1/M2 创建行为、结构布局、枚举数值、保留位校验和既有文件 ESM/重复求值合同保留。新增配置、限额、结果和快照使用独立版本化结构；不得在旧嵌套结构中段插入字段。
- ADR 0005 的 owner/单 Context/关闭责任继续有效；ADR 0006 的旧冻结 ESM 与 Node CJS 例外按格式隔离；ADR 0007 的旧含等待期限与 Node 活跃期限按模式隔离。M3 不提升 M2 未完成证据。

### B02 — 公开 CLI 与 C SDK 接口合同

CLI 文件入口为 `qaplet run --compat=node <file> [-- args]`。旧 run/eval 的默认模式保持。Node eval 首线不支持，CLI 以模式/参数错误码 2 拒绝；SDK Node eval 在正常参数/ABI、线程、重入和生命周期检查后明确拒绝，在应用启动前后都不开放。

以下是必须公开的操作与数据合同；新增 C 符号拼写和编码由实现落实，不能改变本表的行为、旧 ABI 或返回含义。

| 接口族 | 输入与接受责任 | 输出与拒绝责任 | 线程/生存期 |
| --- | --- | --- | --- |
| 独立 M3 创建 | 模式、有限限额、实例初始 env/cwd、应用 argv、真实宿主/可用 launcher 描述、三路 stdio 的 attach/ignore | 成功给 Runtime；缺失/不安全映射、非法配置及 ABI 拒绝不留下半初始化资源 | 创建线程成为 owner；配置字符串/数组接受时复制，借用句柄不转移所有权 |
| 文件启动 | 一个文件入口及声明执行选项；只接受一次应用启动 | 入口执行阶段/诊断与应用结果分开；失败不触发另一格式重跑或隐式新应用 | owner；不得在驱动/用户回调中嵌套启动 |
| pump/run_once/run | 使用既有公开驱动，有限等待/配额语义可查询 | 返回原因、是否推进、执行阶段、应用状态分别报告；有限返回不产生 exit | owner；整个调用范围禁止驱动重入，包括原生等待 |
| 执行结果与应用结果查询 | 查询最近执行或该应用终态 | 不把最近回调结果当作应用 exitCode；应用原因、有符号码、根入口是否结算独立保存 | 按既有 owner 结果读取及调用方缓冲合同；快照不暴露 JS 引用 |
| M3 POD 快照/能力查询 | 调用方初始化 size/ABI 和输出缓冲 | 有效限额、真实身份/Oracle 目标、静态与实例能力、状态/首因/native 阶段及资源量 | 纯 POD 快照可跨线程；不运行 JS、不返回借用 JS 指针 |
| 业务 post/stop/wake | 复制事件、不可撤销 stop、可合并唤醒提示 | 接受与交付分开；满队列立即拒绝普通投递，stop 不依赖业务空槽 | 沿用跨线程控制合同；普通 thread-safe 不表示 signal-safe |
| close/quiesce/destroy | owner 显式两阶段关闭及最终释放 | CLOSED 不代表 native quiescent；未退役 destroy 返回 BUSY | close 无活跃驱动/JS/宿主回调；quiesce 仅 CLOSED；destroy 前宿主撤下并 join 外部调用者 |

- 所有结构保留 size/ABI、未知 flags/reserved 拒绝及兼容尾部规则；非法输入、线程/重入、生命周期、句柄及容量检查延续公开约定，拒绝路径不执行 JS。
- 输入和诊断使用有界复制。调用方拥有输出缓冲，短/零缓冲行为和所需长度按既有 SDK 合同；不返回依赖临时引擎对象的地址。
- 旧同步 Host binding 至少存活到引擎析构结束和 close 返回；异步处理器、通知和 userdata 按实际内部使用保留，直到对应物理退出/原生清理屏障。HostNotify 不调用 SDK、不运行 JS、不阻塞。
- SDK 显式提供应用 argv；真实宿主 executable 与能重新启动 JS 的 launcher 是不同信息，不能默认任意嵌入宿主可作为 JS 启动器。首线不提供 fork/IPC 自启动能力。

### B03 — 状态轴与可接受操作

Runtime 生命周期沿用 OPEN / STOP_REQUESTED / STOPPED / FAILED / CLOSED；执行阶段沿用 IDLE / RUNNING / PENDING / DONE。新增应用状态至少区分未启动、运行中、最终完成，另有完成原因和有符号 exitCode；native 阶段独立表示运行/清理中/清理完成。它们不是同一枚举的替代值。

| 可观察边界 | JS/应用行为 | 后续操作及资源责任 |
| --- | --- | --- |
| Node 模式尚未启动 | 可配置既有允许的 Host 声明；只接受一次文件启动，eval 拒绝 | 可显式关闭；创建成功不表示取得所有平台能力 |
| 应用运行，入口 PENDING/DONE 或有限驱动返回 | 继续同一应用；真实存活判断前完成声明检查点 | 保留合法 ref 工作；空闲返回不替代 beforeExit/最终完成 |
| 真正无保活工作 | 进入自然完成判断，可发 beforeExit 并被新工作复活 | 未结算根入口/TLA 不得伪报成功；Promise 本身不保活 |
| 应用最终完成 | 不再接受新顶层入口或普通业务投递；不再运行续行 JS | 普通 exit(7) 不使 core FAILED，也不自动 CLOSED；启动托管清理并仍需 close |
| STOP_REQUESTED | 立即拒收普通新工作；请求方只发布与唤醒 | 已领取执行协作退出；owner 确认前不能冒称已停止 |
| owner 确认 STOPPED / 观察 FAILED | 不再领取用户 JS、jobs、事件或退出钩子 | 立即取消未领取调度及原生工作、终止/reap 托管子进程，无需等 close |
| CLOSED | Context/引擎和对外 JS 引用已释放，无剩余 jobs/finally | 控制句柄及仍被 native 使用的数据保留；quiesce 可检查/有限重试 |
| CLOSED 且 native quiescent | 所有必要执行者退出、记录回收、操作资源释放 | 宿主撤下生产者并 join 在途调用后才 destroy；控制句柄可仍非零计量 |
| destroy 成功 | 所有 Runtime 别名失效 | 不允许用释放后的旧指针或 token 再查询存活 |

普通应用异常无人处理是应用失败，不能和不可恢复的核心 FAILED 混同。普通 app 非零退出、终止首因、native 清理错误和最终 OS 退出均分开保存；后台回收不得让 CLOSED 回到 FAILED。

### B04 — 队列、停止与两阶段关闭

- 业务事件继续完整复制、按接受顺序 FIFO。NO_HANDLER、载荷超限、QUEUE_FULL 均立即拒绝新事件，不等待、不覆盖、不自动重试；未接受输入无业务副作用。接受不保证在之后终止前已交付。
- stop 独立于业务队列，不可撤销。事件接受/领取与 stop 通过既有统一顺序决定；已领取工作协作退出，未领取的不再执行。首次终止原因保留，后续清理或 wake 故障不得替换。
- 已接受原生操作在提交前预留完成记录和数据容量，不能因业务饱和丢失完成、取消或回收。发布后 wake 故障不能改成假拒绝；接受仍成立，另报控制失败，防止调用方重复提交。
- 检查为空与进入系统等待之间不得丢唤醒；wake 可合并，不作为业务计数。控制信号、取消和原生完成也不依赖业务空槽。
- close 仅在 owner 没有活跃驱动/JS/宿主回调时执行，可关闭 PENDING，幂等释放 Context/引擎而不运行剩余 jobs、finally 或用户退出钩子。不等待任意不可中断任务。
- 逻辑取消/交付/close 不提前释放执行者仍使用的内存、输出、userdata、waker 或记录。迟到完成按 Runtime 身份和 generation 隔离，不访问关闭的 Context、不误命中复用资源。
- quiesce 仅 CLOSED：0 只检查，有限累计等待到期返回仍待清理，可再次调用；不运行 JS、不因未完成改为 FAILED。native 未退役时 destroy 为 BUSY；不能安全退出的 native 必须保留，不强杀任意线程。
- 内部清理完成不证明未来外部调用已停止。宿主在 destroy 前撤下外部生产者、等待在途调用并满足通知钩子保留期。

### B05 — 自然结束、beforeExit 与结果

- ref 资源、已接受工作和宿主保活令牌按声明保活；Promise 本身不保活。任务默认 ref 保留到 owner 结果/Promise 交接和必要检查点，而非 worker 仅发布完成。
- 真正自然无保活工作时发 beforeExit；监听器建立工作可复活，之后再次自然空闲可再次发。有限 pump/run_once 返回及暂时无 ready 工作不单独触发。
- 最终 exit 只同步执行一次，不能以异步工作重新保活。自然完成须等待已接受输出与其 owner 回调交接，取消/关闭不能记为 drain。
- 未结算入口/TLA 不能成为成功。exitCode 的参数转换、Int32 读回、钩子修改及未结算 TLA 的有效 13 按固定 Oracle/实际 OS 探针验收；即使钩子将最终码改为 0，未结算原因仍保留且根入口不记成功。
- CLI 保存应用结果后映射实际 OS 退出；有符号应用码不预先限制为 0–255。核心失败、stop、用法错误与 native 清理失败分别诊断，清理未完成不能被应用码 0 掩盖。

### B06 — process.exit 强合同与异常策略

- 正常 process.exit 同步执行 exit、跳过 beforeExit，然后结束当前应用。同步/嵌套、async/IIFE、Promise executor/then/catch/finally 包装不得吞掉终止并继续外层纯 JS；不得终止嵌入宿主。
- exit 钩子抛错、嵌套 exit 的精确顺序和最终码由固定 Oracle 场景锁定。实现必须提供专门终止传播并完成敏感探针；当前 stop、单次 uncatchable 标记或 Host 调用被拒绝都不是此合同的证明。
- SDK stop、核心 FAILED 和 close 不执行用户清理钩子；它们通过原生取消/恢复/回收完成责任，不依赖用户 JS。
- Node 模式采用默认 unhandled-rejection throw 策略，提供 uncaughtExceptionMonitor、uncaughtException、unhandledRejection、rejectionHandled。已声明监听器可按 Oracle 改变普通异常/拒绝的默认行为；ESM 入口等上下文分别验收。
- 核心 OOM、执行预算、不可恢复控制故障通过独立终止首因保持 FAILED，不能被普通监听器、catch 或拒绝处理恢复。其他 rejection 模式、domain/capture callback 不在首线。

### B07 — 活跃执行账本与调度

- Node 模式默认每执行账本累计 30 秒活跃时间、100,000 次 nextTick/jobs/交付。根入口未结算期间共用账本；根入口结算后，每次回调及其完整检查点为独立执行账本；跨驱动/配额暂停不重置。
- owner 执行 JS、同步 native 和 GC 计入；纯原生等待及返回宿主的停留不计入。不是精确 CPU 计费，不承诺 native/GC 硬抢占。可另设有限应用总 deadline，默认不设置；它覆盖整个应用经过时间。
- 旧 M1/M2 入口的 30 秒仍是含等待的绝对单调期限，不因 Node 模式改写。performance.now 也不使用活跃账本，它持续包含等待。
- Node 使用独立 nextTick 队列，按 CJS 顶层、ESM 顶层、普通回调和错误/拒绝检查点分别验证与 Promise/queueMicrotask 的顺序。无限链受累计额度约束。
- 每次推进合计最多 256 个 nextTick/jobs、32 个交付、256 KiB I/O。配额暂停必须续接同一逻辑检查点/阶段，不插入伪 I/O、公平轮转或新一轮以改变可观察顺序。
- 承诺固定 Oracle 的偏序：同批 immediate FIFO、其中新建 immediate 下一轮、I/O 回调内同时建立的 immediate 先于 timeout。顶层 timer/immediate 与独立 I/O 竞争按允许结果集/因果关系比较，不制造唯一 trace。
- 混用 host:/qaplet:* 时保留各自输入/资源合同；外部 ready 回调进入声明 I/O-ready 类别并执行 Node 检查点。64 KiB 原生分块不凭空增加 JS 回调；旧模式调度不改变。

### B08 — 文件格式、主模块与解析 profile

- Node 文件支持 .mjs ESM、.cjs CJS、最近 package type 和无标记 .js 的固定 Oracle 默认语法判定；仅格式判定决定编译模式，运行时异常不做另一格式重跑。动态 import/TLA 及主模块元数据按各格式、入口与依赖身份验收。
- require 提供 Node 文件/扩展/目录搜索；ESM 相对/绝对文件请求 exact 解析。裸包 legacy main 的专门回退不得扩张为所有 ESM 请求的目录补全。
- 支持 node_modules、exports/imports、main、自引用及声明的 require.resolve/createRequire。条件包括 node、对应 import/require、module-sync，default 按条件对象规则兜底；node-addons 禁用，Oracle 对应 flags 固定并记录差异。
- 模块身份默认 realpath；Node ESM 以规范化完整 file URL（含 query/fragment）区分实例，分别求值和占模块额。首线无 preserve-symlinks、preserve-symlinks-main、自定义 conditions、网络安装、.node 或 loader hooks。
- 源码/JSON 文件解码按 Node 模式单独验收；旧 M1 源码与 URL 限制保持。文件路径的严格 UTF-8 输入限制不能被误用于替代源码内容解码规则。

### B09 — 分格式缓存、互操作与 JSON

- CJS 执行前进入缓存以支持循环；普通执行失败只移除当前执行项，不回滚已成功依赖或副作用。成功缓存项可显式删除后重新读取/执行；核心终止不能通过重载恢复。
- require.cache 支持普通项读取/插入/替换/删除，以及 Oracle 的 bare builtin 覆盖和 node: 绕过规则。覆盖 CJS builtin 缓存不同时替换全局对象或已绑定 ESM；显式 syncBuiltinESMExports 按其声明合同处理同步。
- CJS 执行缓存与 package 元数据、resolver 缓存和 ESM job 独立。首次成功/缺失 package 配置按 Oracle 固定；删除 CJS 条目不清配置。普通缺文件、无效配置和已建 ESM job 失败必须分别分类探测，不能全部永久负缓存。
- 仅可淘汰允许重算的 resolver 项，不改变已选模块身份或固定元数据。重载后释放不再持有的 SDK/source 数据，逃逸 JS 对象和物理未退役记录继续计费；无 ESM 图重置、卸载或热更新。
- require(ESM) 首线支持同步整图；任一静态依赖含 TLA 都以 ERR_REQUIRE_ASYNC_MODULE 拒绝。CJS 导入的 default/namespace、静态 named/reexports 与 ESM 特殊 `'module.exports'` 导出，按固定 Oracle 的明确语法/组合清单验收；不从执行后对象枚举伪造 live named bindings。
- CJS JSON 和带 `with {type:'json'}` 的 ESM JSON 均支持；ESM 只有 default，单 JSON 1 MiB。无 query/hash 的 file URL 按 Oracle 桥接 CJS 缓存，带后缀 URL 保持独立，分别验证加载次序及错误。
- node:module 提供 createRequire、isBuiltin、builtinModules、syncBuiltinESMExports；require.resolve 提供声明核心选项。缓存失败分类、静态识别清单及解析分支必须成为可执行验收 manifest，不用模糊“Node 兼容”替代。

### B10 — process、env/cwd 与启动身份

- process 提供声明的 env、cwd/chdir、argv/execPath、pid/platform/arch、version/versions/release、stdin/stdout/stderr、nextTick、exit/exitCode 及事件能力；默认/命名/namespace 导出和全局对象的实例身份按 Oracle 验收。
- env/cwd 修改只影响该 Runtime，不调用会改变宿主全局视图的行为。env 字符串化、delete 及 Windows 大小写规则按同平台 Oracle；Windows 保留实例每盘 cwd，drive-relative/UNC/root-relative 真实验证。
- Node FS 相对路径、path.resolve 缺省基准、child_process 缺省 cwd/env 和 PATH 搜索读取当前实例视图；操作接受时保存所需快照。模块相对导入仍相对 importer；qaplet:runtime/process 的初始快照/显式路径规则保留。
- CLI argv[0] 为真实 Qaplet 启动器，argv[1] 为规范绝对入口，其后为应用参数；SDK 显式供给应用 argv。execPath 及宿主/launcher 查询不能虚构 Node 可执行文件或把任意宿主当作 JS 启动器。
- pid/platform/arch 反映实际执行环境；version/release 使用真实 Qaplet 身份，versions 仅提供真实 Qaplet/QuickJS 信息，不伪造 Node、V8 或 addon ABI。Oracle 目标另查能力信息；真实包若因诚实身份受阻，保留 blocked 结果，不改版本绕过。
- os.homedir/tmpdir 使用当前实例 env 覆盖及 OS 回退。实例视图不提供 OS 权限隔离或安全沙箱。

### B11 — Buffer 合同

| 范围 | 必需接口/行为 |
| --- | --- |
| 构造及静态 | alloc、from、allocUnsafe、byteLength、isBuffer、isEncoding、concat |
| 实例 | toString、write、fill、copy、equals、compare、subarray、slice |
| 编码 | UTF-8、UTF-16LE/UCS-2、ASCII、latin1/binary、hex、base64、base64url 及相应别名 |
| 数值读写 | Int/UInt8/16/32、1–6 字节 LE/BE、BigInt/BigUInt64 64 位、Float/Double LE/BE；包含相应读/写及大小端边界 |

- 合法、非法、截断输入、offset/length、数值范围和返回值按 Oracle；共享 backing 的视图与复制严格区分，全局 Buffer 与内建导出身份一致。
- allocUnsafe 仍清零，作为 Qaplet 安全选择单列差异；不得将其标为已证明的未初始化 Node 内存行为。
- 单 Buffer 8 MiB、受管理 backing 合计 16 MiB，包含在引擎堆 64 MiB。共享实际 backing 计一次，但任一存活别名都保留其实际存储责任；超过可预检额度仅拒绝操作。

### B12 — EventEmitter 与 EventTarget

- EventEmitter 提供 on/addListener/once/off/removeListener/removeAllListeners/emit、prependListener/prependOnceListener、listeners/rawListeners/listenerCount/eventNames、setMaxListeners/getMaxListeners。
- 同步注册顺序、this、重复监听、派发中增删、once 递归、新增/移除监听通知和无人监听 error 的同步抛错均按 Oracle；监听查询及 wrapper 身份按公开行为验收。
- Event/EventTarget、AbortSignal 监听遵循其自身合同，不以 EventEmitter 替代。每 EventEmitter/EventTarget 256 项、实例监听合计 4,096 项为资源硬限。
- Node 警告阈值与硬限分开；setMaxListeners 及 Node 合法的 0/Infinity 不解除 Qaplet 硬上限。captureRejections、EventEmitterAsyncResource 和 events.on 异步迭代不在首线。

### B13 — Stream、背压与终结

| 范围 | 必需接口/选项 |
| --- | --- |
| 类与模式 | Readable、Writable、Duplex、Transform、PassThrough；字节/object 模式及自定义核心 hooks |
| 读写 | read/push/pause/resume/pipe/unpipe/setEncoding、write/end/destroy、async iterator |
| 组合 | callback 与 Promise pipeline/finished，正常、错误、Abort 与清理 |
| 选项 | 两侧 objectMode/HWM、encoding/decodeStrings/defaultEncoding、autoDestroy/emitClose/signal、allowHalfOpen 及已选核心 hooks |

- 通用字节 HWM 为 Windows 16 KiB、其他平台 64 KiB；object HWM 为 16。fs.ReadStream 覆盖为 64 KiB，tty.ReadStream 覆盖为 0。HWM 是背压阈值，不是内存硬限，也不能将一次同步排空的 write 强制改成固定返回值。
- write(false) 表示数据已接受，调用方等待 drain；硬队列超限在接受和修改队列之前，以同步 RangeError / ERR_QAPLET_LIMIT 拒绝。不能将拒绝伪装成正常 false 或重复入队。
- Stream 数、每侧字节/对象硬限与实例字节/对象合计同时检查；公开长度属性按 Node 单位验收，不能用其数值替代实际字节计费。
- 跨块文本解码、可读/可写双侧错误、回调、半关闭、end/drain/destroy 顺序按 Oracle。destroy 是销毁/取消，不承诺 end 排空。
- pipeline Abort 销毁相应管线并传播结果；finished Abort 仅停止等待，不自动销毁底层流。finished 保留默认 cleanup=false，显式 cleanup 及残留监听行为分别验收。
- Node 队列可以桥接既有有界原生 I/O；底层每方向一个操作及 64 KiB 块不直接成为 Node API 的 BUSY/回调合同，不可绕过总资源预算。

### B14 — FS、FileHandle 与逻辑 fd

| 范围 | 必需接口/选项 |
| --- | --- |
| 高层 FS | readFile/writeFile/appendFile/stat/lstat/readdir/mkdir/rename/unlink/rm/access/realpath 的 callback、Promise、Sync 形式；existsSync |
| 文件对象与选项 | 基本 Stats/Dirent、encoding、flag、mode、recursive、force、withFileTypes |
| 低层文件 | open/read/write/close 的 callback 与 Sync；Promise open 返回 FileHandle，提供 fd/read/write/close/stat |
| 文件流 | 路径与 FileHandle 的已选读写流工厂、声明的现有 fd/handle 重载 |

- 首线路径为严格 UTF-8 字符串和 file URL；不接受 Buffer 原始字节路径。路径输入、URL/编码失败与操作 OS 错误按来源分类，不能静默替换字符。
- async FS 使用共享有界原生工作，不在 worker 进入 JS；Sync 阻塞 owner 并计入活跃账本，不承诺硬抢占。Abort 不保证回滚已经发生的 OS 副作用。
- 只接受实例打开或明确映射的 Qaplet 逻辑 fd，不承诺数值等于宿主 OS fd；跨实例和失效 fd 不得命中后来资源。底层复用通过身份/generation 及保留记录隔离。
- read/write 返回实际短计数，position/当前游标与编码/Buffer 重载按 Oracle。FileHandle.close 等待在途操作责任；逻辑关闭不提前免除物理占用。
- 文件流默认 autoClose=true、emitClose=true；autoClose=false 由调用方关闭。高层整文件 API 的已声明 fd/handle 重载不代关调用方文件。
- FD 上限包含高层临时打开，并受 native 句柄总量限制；整文件、目录名称/条目、递归深度/遍历条目同时有限。中途超限稳定报错，不承诺撤销已完成操作。
- readv/writev、sync/datasync、watch、WebStream、自定义 fs 和 windowsHandle 不在首线。

### B15 — Timers、Abort 与经过时间

- 全局与 node:timers 提供 timeout/interval/immediate 及 clear，按 Oracle 参数转换与各句柄适用的 ref/unref/hasRef，适用 timer 提供 refresh；Promise 首线为 setTimeout/setImmediate，不含 interval 异步迭代。
- AbortController/AbortSignal 基础接口及 timeout/any 可用；监听、reason、已经取消与取消竞争按其公开合同验收，至多一次结算，不假装物理退出或副作用回滚。
- performance.now 从实例创建起连续计算，包含等待和宿主停留；与 Node 的进程起点差异明确登记。node:perf_hooks.performance 与全局为同一对象，额外 perf_hooks API 不因对象存在自动支持。
- timer/immediate 活跃及尚未安全回收记录共同受有限额度约束；unref 仅解除保活，不取消资源或转让回收责任。

### B16 — child_process 与托管结束

- 首线 spawn/execFile、shell=false、直接子进程、pipe/inherit/ignore。Node 缺省 cwd/env、路径搜索使用当前实例视图并在接受时快照；不能用旧 qaplet:process 的显式路径/no-PATH 合同替代。
- 只继承明确授权资源；inherit 使用实例 stdio 映射，Host 流无法安全继承时拒绝，不回退到全局宿主标准流。Unicode/空格/特殊字符 argv 与路径搜索按实际 OS 验证，不隐式调用 shell。
- stdout/stderr 分别保序并发消费，进程 exit、各路 EOF、owner 完成交接和最终 reap 是不同事实。短写、EPIPE、部分输出与 close/error/exit 的可观察顺序单列验收。
- 所有创建的直接子进程保持 Runtime 托管，unref 仅改变保活；应用终止仍取消并 reap，不能静默留下 detached 责任。detached/fork/IPC/整树管理/shell=true 不在首线。
- ChildProcess.kill 首线仅 SIGTERM/SIGKILL，按平台证明真实效果，其他信号明确 unsupported；任意 PID 的 process.kill 不提供。最终强制取消/回收不能冒称收到温和信号。
- execFile 默认 stdout/stderr 各 1 MiB maxBuffer；溢出、Abort、timeout 保留已取得部分输出、只结算一次，按 Oracle 验证回调及事件顺序。timeout/取消接受不等于物理退出，未退出继续占容量。

### B17 — 标准流、借用与输出清理

- SDK Node 创建时三路 stdin/stdout/stderr 分别显式 attach 或 ignore；缺失映射或不安全接入在创建时拒绝并清理初始化资源。ignore 形成真实 EOF 输入或丢弃输出的 Stream 对象，CLI 默认接入。
- 实际识别文件、pipe、TTY/Console、无效句柄；不能由私有终端探针推断真实 stdin 类型。借用关闭不关闭宿主句柄，不遗留共享 flags 或终端原状态修改；无法保证时拒绝支持。
- 标准流采用统一异步输出队列，明确登记与 Node 平台同步矩阵的差异；仍有有限背压、写回调和错误通道。自然完成等待已接受写入及 owner 回调，显式 exit 的同步 exit 钩子之后不保证排空。
- 显式 exit、stop/FAILED/close 后原生取消或关闭不能被记为 drain；不能为排空继续执行已禁止的用户 JS。已接受但未物理退役的数据仍计费。
- CLI 以累计 5 秒主动原生等待预算执行安全清理/TTY 恢复；它不是整个 syscall、析构或退出的硬期限。到期保留未清理状态与诊断并报告失败，不 unsafe destroy、不以应用码 0 掩盖。

### B18 — Readline、TTY 与信号

- readline 首线提供 createInterface、prompt、write、line/cursor/terminal、close、keypress/emitKeypressEvents、moveCursor/clearLine，以及 readline/promises.question 基础。必须满足 Clack 实际调用与 process/Stream/tty.ReadStream 身份关系。
- 非 TTY 按 CR/LF/CRLF 拆行，保留 EOF 前末尾残行；EOF、普通结束、取消与资源超限分开。cursor 按 JS 字符串索引，不承诺完整 grapheme 编辑。
- 默认 escapeCodeTimeout 500 ms、tabSize 8、crlfDelay 100 ms、history 30；遵守 Clack 显式 escape 50 ms/tab 2 等配置。行、粘贴、历史及未完成 escape 硬限不得静默截断伪成功。
- TTY raw 支持 boolean/'raw'，首线无 'io'。模式采用独占租约，正常、错误、stop、FAILED、close 都幂等恢复；resize 允许按后端合并，不由合并次数推导业务计数。
- 中文、组合字符、emoji、分块 UTF-8/按键、粘贴和恢复是新增真实 Linux PTY/Windows Console 门槛；按固定终端 profile 验证显示，不承诺任意字体和任意终端。
- CLI 经 signal-safe 入口保留 SIGINT/SIGTERM 身份，由 owner 派发；SDK 不安装全局 handlers，只接宿主显式路由。普通线程安全 SDK 调用不得直接在不适用的 signal handler 执行。
- 信号监听不保活，安装后替换默认应用终止；无 listener 时按已验平台默认路径结束，不冒发 beforeExit/exit。raw Ctrl+C 是输入字节/keypress。Windows 实际 Console SIGINT、SIGTERM 订阅/宿主注入及 OS 实投分别声明。
- 控制信号不依赖业务空槽，可按 OS 语义合并，不保证精确次数。Node 信号路径与旧 CLI 将中断转协作 stop 的旧模式合同分别验收。

### B19 — 辅助 API 与内建闭包

| 模块/全局 | 必需子集 |
| --- | --- |
| path | basename/dirname/extname/format/parse/isAbsolute/join/normalize/relative/resolve/toNamespacedPath；posix/win32、sep/delimiter |
| URL | WHATWG URL/URLSearchParams 构造、访问器、标准查询迭代；fileURLToPath/pathToFileURL，包含 windows 选择 |
| util | styleText/stripVTControlCharacters/format/inspect/inherits/promisify/callbackify |
| os | platform/arch/type/release/endianness/EOL/homedir/tmpdir |
| 全局 | console 的 log/info/debug/warn/error、queueMicrotask、Event/EventTarget、TextEncoder、UTF-8/UTF-16LE TextDecoder，以及已选 process/Buffer/timers/Abort/performance |

Node 默认/命名/namespace 导出按 Oracle；全局与对应内建共享正确身份和状态。Clack 静态导入的所有已选名称必须真实存在，即使基础向导未调用 path prompt。URL legacy/Blob URL 及未列入矩阵的额外 API 不自动纳入；单次格式化/inspect/console 文本有硬限，console 仍受流队列限制。

### B20 — 错误类型、通道与首因

| 来源 | JS/SDK 行为 | Runtime 后果 |
| --- | --- | --- |
| 新增定量资源预检 | JS RangeError，code=ERR_QAPLET_LIMIT；保留 API 的同步/回调/Promise 通道，Stream write 硬限按 B13 同步拒绝 | 仅拒绝操作，不接受新数据，不变 core FAILED |
| 已识别未支持模块/选项/模式 | ERR_QAPLET_UNSUPPORTED；CLI Node eval 为用法错误 2，SDK 按其拒绝通道 | 不伪成功、不隐式降级 |
| 自然缺导出/方法 | 保留 missing export 的 SyntaxError、缺方法调用的 TypeError 等自然 JS 形状 | 不强塞统一 unsupported code |
| 声明内 Node/OS 错误 | 仅比较实际存在的 class/code/errno/syscall/path/dest，保留 throw/回调/Promise 通道 | 普通操作错误不变 core FAILED；应用是否结束由异常策略决定 |
| 真正引擎/SDK 分配拒绝、执行耗尽或核心控制失败 | 独立 latch 保留首次核心终止；即使 JS 捕获也不可恢复 | FAILED，owner 开始取消与原生清理 |
| stop/关闭后的清理错误 | 独立清理诊断，不替换原首因，不让 CLOSED 复活 | 保留仍未退役资源，允许可行清理继续 |

- Promise API 的声明异步错误不能偷换为同步 throw；callback 同理，参数校验等按对应 Oracle 通道验收。普通 JS 错误不要求拥有 OS 字段。
- JS Node errno 与 SDK 原生错误域/原值分别保存：同平台 Oracle 的归一化值不等于原始 Win32/POSIX 值。缺字段不补造，消息不要求全文一致。
- 诊断安全有界复制，不调用用户 getter、Proxy 或 toString；零/短缓冲、截断标志、所需大小延续 SDK 合同。首因按真实记录顺序决定，不靠异常文字/墙钟排序。

### B21 — 能力发现与单一事实源

- builtinModules/isBuiltin 反映 Qaplet 已注册提供的 Node 内建身份，包含 partial，遵循 bare/node: 别名和仅前缀名称规则。它不保证初始化成功、所有 API 或选项可用，也不是 Oracle 完整内建名单。
- resolver 对已知但未提供的 Node 模块明确拒绝，不偷偷用同名 npm 包替代。未实现导出/方法保持缺失，不提供占位函数或万能 Proxy 改变 typeof/枚举/导出探测。
- 单一能力矩阵记录模块、导出、方法、选项、profile、platform 的 verified/partial/experimental/unsupported，附 Oracle 版本/flags、测试来源、已知差异及证据。
- `qaplet capabilities --json`、SDK 查询及类型从同源生成或验证。CLI 静态供应能力与 SDK 实例映射/后端动态能力分开，未实现 API 不进入可调用类型，未实测不标 verified。
- 逻辑 fd、托管 child、真实身份、异步 stdio、performance 起点、有限预算和其他已确认差异均有具体 case 与查询信息。unsupported 负测通过只证明拒绝正确，不晋级支持。

### B22 — 完整默认预算与归属

下表为已确认工程默认值，非性能测量或 Node 硬上限。所有资源硬限创建时确定，配置 0 选择有限默认，不在运行中扩容；非法、溢出及无法一致满足的组合在接受前拒绝。Node 方法自身合法的 0/Infinity 不解除这些硬限。应用总 deadline 的“未设置”是独立选项，不能推导为内存或调度无限。

| 基础项目 | 默认值 | 归属与边界 |
| --- | --- | --- |
| 引擎堆 / 引擎栈 | 64 MiB / 1 MiB | 包含受管理 JS backing/队列；不等于 OS 线程栈或 RSS |
| SDK 原生存储 | 16 MiB | 包含实例元数据、环境、注册、队列/任务记录及原生操作数据；源码缓存独立计量 |
| 单源码 / 模块源码缓存 / 模块数 | 4 MiB / 32 MiB / 256 | 沿用声明内建/Host/失败身份计量；Node URL 新身份分别占额 |
| 业务事件 / 单事件载荷 | 256 槽 / 1 KiB | 可靠原生完成与控制不竞争此空槽 |
| 桥接单值 / 同步 Host 参数数 | 1 MiB / 32 | 输入复制及结果有界 |
| Node 执行账本 | 活跃 30 秒 / nextTick+jobs+交付累计 100,000 | 根入口未结算共享，之后每回调及完整检查点；跨驱动不重置 |
| 旧 M1/M2 执行账本 | 含等待绝对期限 30 秒 / jobs+交付累计 100,000 | 不被 Node 新模式覆盖，不是 Runtime 寿命 |
| Node 应用总 deadline | 默认未设置；可显式配置有限值 | 独立于活跃账本，计应用经过时间 |
| Worker / 平台辅助线程上限 | 2 / 4 | 每 Runtime；worker 按需启动 |
| Worker / 辅助线程请求栈 | 各 1 MiB | OS 管理并单独报告，不藏入引擎栈/SDK 堆 |
| work 处理器 / 每处理器默认并发 | 64 / 1 | 显式并发不超过池容量 |
| timer+immediate 合计 | 1,024 | 活跃或尚未安全回收记录都计入 |
| Reactor 注册 / SDK 持有 native 句柄 | 各 256 | 注册和实际 fd/HANDLE 分别计，包含平台内部资源 |
| 托管直接子进程 / 宿主保活令牌 | 32 / 64 | unref 不归还物理资源额度 |
| work/I/O 在途或保留结果 | 合计 128 | 含排队、运行、待交付、保留结果及物理未退役 |
| 原生操作输入/输出/I/O 数据 | 合计 8 MiB | 16 MiB 原生总额的子额，不额外增加 8 MiB |
| 单 work 输入 / 输出 | 各 1 MiB | 接受前复制/预留，仍受 8 MiB 子额及 16 MiB 总额 |
| 单 native I/O 块 | 64 KiB，且不大于桥接单值限制 | 不等于一次 Node JS 回调块或 Stream HWM |
| child argv 项数 / argv+env+path 总字节 | 256 / 1 MiB | 编码后校验复制，环境快照同时计 native 存储 |
| 每次推进 nextTick+jobs / 交付 / I/O | 256 / 32 / 256 KiB | 续接同一检查点，不能借 quota 重置执行账本 |
| CLI native 主动清理等待 | 累计 5 秒 | 不是硬抢占/析构时限；未完成必须保留并报告 |

| Node 新增硬限 | 默认值 | 归属与边界 |
| --- | --- | --- |
| 单 Buffer / 受管理 backing 合计 | 8 MiB / 16 MiB | 在引擎堆 64 MiB 内，共享实际 backing 一次计量，别名持有不提前免账 |
| Stream 对象数 | 128 | 每实例 |
| Stream 每侧硬队列 | 字节模式 1 MiB / object 模式 256 项 | 独立于 HWM，双侧分别检查 |
| Stream 实例队列合计 | 8 MiB / 4,096 项 | JS 堆内；与 backing 重叠不重复增加可用总额 |
| 管理文件 FD | 64 | 含高层临时打开，是 native 句柄 256 子限额，共享 work/I/O 128 |
| 整文件 / 单 JSON | 8 MiB / 1 MiB | 各操作数据同时遵守堆/native 实际归属及总预算 |
| 目录列表 | 4,096 项且名称合计 1 MiB | 条目和编码后名称字节同时限制 |
| 递归 FS | 深度 64、每操作遍历 4,096 项 | 途中超限不保证回滚 |
| 单 package.json | 256 KiB | metadata 存储在 native 总额内 |
| package 元数据缓存 | 256 作用域 / 2 MiB | 与模块数 256 不混淆，固定语义不能因淘汰改变 |
| resolver 缓存 | 1,024 项 / 1 MiB | native 总额内，只淘汰可重算项 |
| 实例 env | 1,024 对 / 1 MiB | 编码后字节；child 合计 1 MiB 仍另行检查 |
| 单路径 | UTF-8 32 KiB | 真实 OS 更低限制仍可报错，不承诺 OS 一定接受 |
| 每 EventEmitter/EventTarget / 实例监听合计 | 256 / 4,096 项 | 与 Node warning/setMaxListeners 分开 |
| readline 单行 / 单次粘贴 | UTF-8 64 KiB / 256 KiB | 引擎堆内，无静默截断 |
| readline history | 30 项 / UTF-8 256 KiB | 项数和实际保留字节同时限制 |
| 未完成 escape 序列 | 4 KiB | 与超时、EOF、取消区分 |
| 单次 format/inspect/console 文本 | UTF-8 1 MiB | 引擎堆内，console 另受 Stream 硬限 |
| execFile maxBuffer | stdout/stderr 各 1 MiB | 每路独立；保留部分输出仍计实际总预算 |

| Node 行为默认值 | 默认值 | 不可混淆的边界 |
| --- | --- | --- |
| 通用 byte HWM | Windows 16 KiB，其他 64 KiB | 背压阈值，不是硬队列上限 |
| object HWM / fs.ReadStream HWM / tty.ReadStream HWM | 16 项 / 64 KiB / 0 | 类别覆盖，合法 0 不解除资源硬限 |
| 文件流 autoClose / emitClose | true / true | false 的所有权责任按 B14 |
| finished cleanup | false | 与 pipeline Abort 销毁区别见 B13 |
| readline escapeCodeTimeout / tabSize / crlfDelay / history | 500 ms / 8 / 100 ms / 30 项 | 尊重已声明选项，Clack 50 ms/2 列单独验证 |

- 所有接受先同时检查 count、字节、元数据和所属总额。每个上限不是可同时达到所有最大值的承诺；有效限额和当前/峰值可查询。
- JS backing/队列、原生子额、单操作结果不能相加宣称新增总内存。源码缓存、线程请求栈、内核缓冲和宿主自行分配的存储各按真实归属报告；SDK 堆限制不是 RSS 硬上限。
- 逻辑取消、JS 交付或 C release 不免除仍被物理执行/存活别名持有的容量；保留结果继续占额。完成退役回到固定基线，控制句柄无需在 destroy 前伪装零量。
- 小公开限额用于确定性负测；预检拒绝与实际分配拒绝分别验证，后者永久核心失败。不能为通过测试提前释放后台仍使用的存储。

### B23 — 固定真实 npm 应用输入

| 原发布包 | 固定版本 | 运行依赖选择 |
| --- | --- | --- |
| commander | 15.0.0 | 无 npm 运行依赖；其真实内建导入仍需满足 |
| @clack/prompts | 1.8.1 | core 1.5.1、sisteransi 1.0.5、fast-wrap-ansi 0.2.0、fast-string-width 3.0.2 |
| @clack/core | 1.5.1 | sisteransi 1.0.5、fast-wrap-ansi 0.2.0 |
| sisteransi | 1.0.5 | 无 |
| fast-wrap-ansi | 0.2.0 | fast-string-width 3.0.2 |
| fast-string-width | 3.0.2 | fast-string-truncated-width 3.0.2 |
| fast-string-truncated-width | 3.0.2 | 无 |

- 这些版本是明确选择，不代表 npm 默认解析。实施时取得并核验每个原 tarball 的 registry SRI、独立 SHA、许可证、manifest、静态/动态依赖及离线闭包；未取得或未核验不能填成功。
- 不执行安装脚本，不改写上游 import、不换假包、不用 bundle 绕过真实文件 resolver。基础 Clack 不启用 path prompt，但静态导入的 FS/readline/TTY/util/process 名称必须真实满足。
- Commander 交付参数驱动的真实文件转换；Clack 交付 text/confirm/select、校验重试、写配置和 spinner，并覆盖取消符号/Ctrl+C/EOF。取消不写最终配置。

### B24 — 可搬迁供应与实施完成边界

- Ubuntu 构建 CLI/静态 SDK/纯 C 示例；其他宿主消费供应制品，复用仓库根缓存。SDK/CLI 供应包自带所需 Node 内建实现、能力/类型信息和 Node 模式包外纯 C 例子。
- 在搬迁目录、离线且无运行时 Node/npm 依赖的环境验证；不能转调系统 Node 执行应用。Node Oracle 仅为测试工具，其执行与产品运行分开留证。
- M3 第三方应用继续使用文件源码/node_modules 交付，不提前要求 QJB/应用 APE。Useful CLI local_complete、正式 M3、release-ready 分开判定；正式验收和输入/审查义务见 Testing Decisions。

## Testing Decisions

### T01 — 沿用已确认公开接缝

- Q5／Q47／Q53 已确认接缝，本次直接采用：公开文件 CLI、包外纯 C Host、同一原始 JS fixture 在固定 Node Oracle 和 Qaplet 差分。不得增加一轮测试访谈或改为只测内部模块。
- 好测试观察返回值、应用结果、错误类型/实际字段、stdout/stderr、事件偏序、文件副作用、终端状态和资源退休；不绑定私有结构、精确分配次数、内部调用次数或全文错误消息。
- 被测范围是模式/SDK、模块系统、全部声明 Node API、应用调度/终止及其通用原生支撑。优先复用已有 [CLI 合同](../../tests/native/sdk_cli.c)、[包外组合 Host](../../tests/native/sdk_aggregate.c)、[M2 兼容验证](../../tests/native/sdk_m1_compat.c)、[混合资源验证](../../tests/native/sdk_mixed.c)、[SDK 分发合同](../../tests/contracts/test_sdk_m2_package.py)及真实 I/O/TTY/64K 探针的方式；旧成绩不替代新增用例。
- JS 行为以同 fixture 和明确 profile 运行，C Host 验证宿主存活、双实例隔离、线程/重入、显式映射、查询和关闭。真实包、真实 OS/TTY/重定向验证应用闭环。
- 已确认的受控故障、底层引擎敏感 probe 与公开产品测试分别绑定输入/日志。控制实验用于制造可重复时序/故障，不能冒充实际终端、信号或生产包通过。

### T02 — 十二组必需功能验收

以下沿用 AC-M3-01–12。每组包含多项 case；实现须为每个声明方法、选项和生命周期分支登记实际正向、适用负向/边界 case，标明 profile/platform/Oracle 预期或精确已知差异。只运行十二个示例不足以完成 M3。

#### AC-M3-01 — 入口与格式

- [ ] CLI 显式 Node 文件入口及包外 C 文件启动成功；旧 run/eval 和 M1/M2 创建/重复求值行为保持，Node eval 在启动前后均拒绝。
- [ ] .mjs/.cjs、type=module/commonjs、最近 package scope 和无标记 .js 的 Oracle 语法判定；区分静态语法、动态 import 及运行时异常，异常不重跑副作用。
- [ ] CJS/ESM 主模块与依赖元数据、文件规范身份、动态 import、同步/TLA 入口的成功和失败分别对照。
- [ ] 第二次顶层启动、最终完成后启动/业务投递拒绝；短驱动/空闲返回后仍能继续同一交互应用，不能把它当新应用。

#### AC-M3-02 — 解析、缓存与互操作

- [ ] require 的扩展/目录搜索与 ESM exact 请求分别验证；exports/imports/main、自引用、node_modules、条件对象分支及 bare legacy-main 回退覆盖成功/缺失/无效目标。
- [ ] module-sync 开、node-addons 关及固定 Oracle flags；默认 realpath、真实 symlink 成功/失败、query/fragment 完整 URL 的独立执行与模块额度。
- [ ] CJS 循环、当前模块普通失败后修复/重试、依赖/副作用不回滚；成功项删除重读；cache 普通项注入/替换及 bare builtin/node: 绕过，验证全局/ESM 不被暗中替换。
- [ ] package 成功/缺失缓存、无效配置、普通缺文件、已建 ESM job 失败分别实测；CJS 删除不清固定配置；可回收项释放而逃逸对象仍计费。
- [ ] 同步图 require(ESM) 与直接/间接 TLA 的 ERR_REQUIRE_ASYNC_MODULE；namespace/default、静态 named/reexports、特殊 `'module.exports'` 及循环按显式清单对照，不能枚举伪造。
- [ ] CJS/ESM JSON 的属性/default、解码、非法/超大输入及先后加载；无后缀缓存桥接与带后缀独立；createRequire/resolve/isBuiltin/builtinModules/syncBuiltinESMExports 的声明行为。
- [ ] 已知未提供内建、.node、自定义 loader/conditions/symlink 选项、网络安装等负测；拒绝不静默回退其他格式、同名包或系统 Node。

#### AC-M3-03 — Buffer

- [ ] 每个声明构造/静态/实例方法有正常结果与参数边界；全部编码及别名覆盖合法、非法、截断和跨边界输入，按 Oracle 验证返回字节/文本。
- [ ] 每类固定/可变长整数、BigInt 和浮点的读写、大小端、offset/length、越界及数值范围；错误通道/字段按声明。
- [ ] from 的共享/复制情形、slice/subarray 别名写入与生命周期，allocUnsafe 清零作为明确差异。
- [ ] 单对象、backing 总额、存活别名和释放后容量；低公开额度拒绝不 core FAILED，真实分配故障另走 GX-04。

#### AC-M3-04 — Events

- [ ] 同步顺序、this、重复监听、prepend、once 递归、派发中增删、newListener/removeListener 及查询 wrapper 行为。
- [ ] 无人监听 error 的同步抛错和正常监听；移除/清理监听后不重复派发。
- [ ] 默认/命名/namespace 身份、EventTarget 与 EventEmitter 的区别；Abort 等实际消费者使用其正确监听合同。
- [ ] Node warning 与每对象/实例硬限分开，setMaxListeners 不能免除硬限；缺失 API 保持自然形状。

#### AC-M3-05 — Stream

- [ ] 五种类型、字节/object、双侧选项、核心 hooks、同步及异步生产/消费；每个声明读写/pipe/unpipe/iterator 方法正负路径。
- [ ] 各平台及类的 HWM、write true/false、drain；false 已接受且不重试，硬限同步拒绝且队列无新增；两侧/实例限额和 object 计数同时验证。
- [ ] 分块文本解码、编码选项、慢消费者、错误传播、end、半关闭、destroy、autoDestroy/emitClose 和回调顺序。
- [ ] callback/Promise pipeline/finished 的成功、错误、Abort、默认 cleanup=false 与显式 cleanup；pipeline 销毁链、finished 仅停止等待。
- [ ] 内部小块/配额续接不改变 JS 交付数量或已声明事件偏序；native 未退役与 JS 队列持有各按真实屏障计费。

#### AC-M3-06 — 文件与路径

- [ ] 高层 FS 每个声明方法及 callback/Promise/Sync 变体、Stats/Dirent 和各选项；正确文件结果、权限/缺失/错误类型及原生字段。
- [ ] open/read/write/close、FileHandle、短计数、position/游标、Buffer/编码及文件流；在途 close、autoClose/emitClose、传入 fd 不代关。
- [ ] 逻辑 fd 跨实例/关闭/资源复用拒绝，不误用真实宿主 fd；高层临时 fd 计量及句柄总额正确。
- [ ] 整文件/JSON、目录条目/名称、递归深度/遍历限额及途中错误/Abort 的实际副作用；无虚假回滚。
- [ ] UTF-8、file URL、百分号/分隔符/字符边界、path.posix/win32、相对路径与当前 cwd；Windows 实际盘符相对/UNC/根相对、symlink/junction/realpath 按适用矩阵。
- [ ] 异步 FS worker 不运行 JS、Sync 阻塞计账；Buffer 路径、watch 及其他未支持面正确拒绝/缺失。

#### AC-M3-07 — process 与辅助 API

- [ ] 双 Runtime 的 env/cwd/每盘视图隔离；env 转换/delete/大小写、已接受操作快照、模块相对导入和旧 qaplet:* 初始快照分别验证。
- [ ] CLI/SDK argv、真实宿主与 launcher、pid/platform/arch、Qaplet/QuickJS 身份与独立 Oracle 目标；没有虚假 Node/V8/addon 身份。
- [ ] process/Buffer/performance、全局与内建导出、Stream/TTY 类型关系及 default/named/namespace 身份。
- [ ] os 平台事实及 homedir/tmpdir 的当前 env 覆盖/回退；path/URL 的声明全部辅助与非法输入。
- [ ] util 颜色/VT、格式化/inspect/继承/Promise-回调桥、console 五方法、Event/EventTarget、TextEncoder/TextDecoder 的声明行为与文本硬限。
- [ ] performance 起点差异、跨等待的连续时间；仅支持子集及缺失 API 的自然探测形状。

#### AC-M3-08 — 调度与应用结束

- [ ] CJS/ESM 顶层、普通/混合 host:/qaplet:* 回调中 nextTick/Promise/queueMicrotask 的相对顺序；小 quota 跨调用续接不插入假检查点/I/O。
- [ ] timer 参数转换、句柄 ref/unref/hasRef/refresh、Promise timers/Abort；immediate FIFO/下一轮、I/O 内 immediate-before-timeout 及允许竞争结果集。
- [ ] 真正自然空闲、beforeExit 复活/再次空闲、最终同步 exit 一次、未结算入口/TLA；有限返回不是完成。
- [ ] process.exit、exitCode 转换/Int32/钩子修改/TLA13、普通非零码与应用/核心/native 分离；强退出敏感面必须同时通过 GX-06。
- [ ] 默认 throw 的未处理拒绝、迟加处理的 rejectionHandled、monitor/uncaught/unhandled 监听与无监听结果；不能恢复核心失败。
- [ ] 活跃/总 deadline、无限链、累计交付及跨驱动账本通过 GX-07；有限等待耗尽为驱动返回，执行耗尽为核心失败。

#### AC-M3-09 — 子进程

- [ ] spawn/execFile 的搜索、当前 env/cwd/提交快照、argv/Unicode/空格、pipe/inherit/ignore；不能继承的 Host 流拒绝，无隐藏 shell/宿主 stdio 回退。
- [ ] 双输出并发、短写/EPIPE、部分输出、exit/error/close、EOF 与 reap/owner 交接独立；内部句柄不泄漏或延迟 EOF。
- [ ] 实际 SIGTERM/SIGKILL 行为与不支持信号负测；Windows 不虚构 POSIX 语义；任意 PID process.kill 不可用。
- [ ] 每路 maxBuffer 的边界/溢出、Abort/timeout/完成竞争保留部分输出并至多一次结算；物理未退出仍占额。
- [ ] ref/unref、应用自然/显式/stop/FAILED/close 结束时托管取消与 reap；unref 不变 detached，不宣称整树回收。

#### AC-M3-10 — stdio

- [ ] SDK 每路 attach/ignore、缺失/不安全映射创建拒绝；EOF/丢弃端点有效对象；真实文件、pipe、TTY/Console 和无效句柄分开。
- [ ] 二进制 NUL/任意字节、Unicode、短读写、慢读、断管、大尾输出及错误回调；队列有界，无伪 EOF 或静默替换。
- [ ] 自然结束等待写入与 owner 回调；显式 exit/exit 钩子输出无排空保证的明确差异；取消/关闭不记 drain。
- [ ] 借用句柄仍可由宿主使用，共享 flags/TTY 原模式完整恢复；不支持接入方式明确拒绝。
- [ ] CLI 清理实际超过等待预算的保留/失败结果，应用码与清理错误独立；外部强杀不能记为成功关闭。

#### AC-M3-11 — Readline 与 TTY

- [ ] 非 TTY CR/LF/CRLF、跨块分隔、末尾残行/EOF；close、取消、资源错误语义分开。
- [ ] Clack 实际 createInterface（含无 output 的用法）、prompt/write、line/cursor/terminal、keypress/helpers 和 Promise question 的声明行为。
- [ ] 默认及 Clack 显式 escape/tab/crlf/history 配置；单行/粘贴/历史/未完成 escape 超限不截断伪成功，cursor 按字符串索引验收。
- [ ] Linux 真 PTY 与 Windows 真 Console 的中文/组合字符/emoji、分块 UTF-8/按键、粘贴、尺寸/resize；固定终端 profile 和原始记录可复验。
- [ ] raw boolean/'raw'、租约冲突、raw Ctrl+C 与 OS 信号区别；'io' 负测；SIGINT/声明 SIGTERM、监听替换默认、无 ref、满业务队列及 signal-safe 路由。
- [ ] 正常、应用异常、显式 exit、SDK stop、核心 FAILED、close 后完整读回原模式和宿主共享状态；Win Console 实投与宿主注入分开留证。

#### AC-M3-12 — 真实应用

- [ ] 原版 Commander 15.0.0 完成正确文件转换/参数；未知/缺参、help/version、权限/路径错误、stderr/退出与实际重定向均观察内容和副作用。
- [ ] 原版 Clack 六节点固定完整图运行 text/confirm/select、校验重试、写配置、spinner；成功写入正确配置，取消符号/Ctrl+C/EOF 不写最终配置。
- [ ] Unicode/resize/恢复通过真实终端；输入等待超过 30 秒仍合法，不以快速模拟输入代替活跃计时验收。
- [ ] 原 tarball/manifest/依赖/SRI/SHA/许可证齐全，未改写上游 import、不运行安装脚本、不使用假包或 bundle 替代 resolver。
- [ ] 同场景在固定 Oracle 与 Qaplet 实跑；身份探测受阻记录 blocked/差异及未完成合同，不能改版本或删分支伪造成功。

### T03 — 横切接口、生命周期与工程门禁

以下 GX 是上述十二组的共同检查责任，不增加第十三个功能组，也不能用汇总通过替代每个 API 的 case。

| ID | 必需验收 |
| --- | --- |
| GX-01 · SDK/ABI/所有权 | 旧 ABI/旧调用兼容、新 M3 size/ABI/未知位/非法组合、输入复制/短缓冲、owner/WRONG_THREAD、全驱动范围 BUSY、回调重入拒绝；创建中失败清理和宿主仍存活 |
| GX-02 · 饱和与控制 | 完整复制/FIFO/NO_HANDLER/超大/QUEUE_FULL、接受不等于交付；业务满时 stop/信号/可靠完成可进展，无丢唤醒；接受后 wake 故障不假拒绝；stop 与领取/发布的两种先后顺序 |
| GX-03 · 物理退休 | PENDING/终止/最终完成 close 幂等；CLOSED 不运行 JS，0/有限 quiesce 可重试，未 quiescent destroy BUSY；至少一个执行者仍运行的负向例，实际退出后才释放 userdata/容量；迟到完成/句柄复用隔离、外部生产者撤下/join |
| GX-04 · 错误与首因 | 同步/回调/Promise 通道、实际 Node 字段与 SDK 原生域/值、安全诊断；预检后仍可运行，真实分配拒绝即使被捕获仍 FAILED；stop/预算/分配/控制的两种记录顺序及清理不覆盖首因、CLOSED 不复活 |
| GX-05 · 完整预算 | B22 每个 count/byte 子限额、所属总额及相互约束都有低公开限额正负例；0 默认、合法 Node 0/Infinity 不逃限；共享 backing、保留结果、取消未退役持续计费；实际屏障后恢复基线，不混淆 RSS/内核存储 |
| GX-06 · 强退出 | 同步/嵌套、async/IIFE、Promise executor/then、catch/finally、抛错 exit 钩子/嵌套 exit、宿主重入限制；证明纯 JS 续行未执行，不能仅断言 Host mark 被拒；当前 stop/uncatchable 源码调查不能签发通过 |
| GX-07 · 活跃账本 | 实际顶层等待超过 30 秒、交还宿主停留、跨驱动/小 quota/检查点、不复位累计量、同步 native/GC、无限 nextTick/jobs、可选总 deadline；旧模式含等待期限保持，时钟/控制故障维持核心首因 |
| GX-08 · 能力形状 | builtin 身份/bare/node:/prefix-only、partial 与初始化失败区别、已知未提供模块拒绝；缺导出/方法自然形状；矩阵/CLI/SDK/类型一致、静态与实例能力区别、无未验 verified 或 unsupported 负测晋级 |
| GX-09 · 固定差分输入 | 原 Node v24.21.0 与全部 npm 输入身份、flags、OS/arch/页大小、同 fixture、精确规范化/允许集合/逐 case 差异；任一端未运行保留 not_run |
| GX-10 · 平台与耐久 | T05 的五原生/实际 64K、生命周期/混合/小时记录及真实 backend 适用性完整；本地成功不替代正式欠项，外部 timeout/强杀不变清理成功 |
| GX-11 · 分发与证据 | 搬迁/离线/无运行时 Node/npm 的供应 CLI/SDK 与包外 C；产品/消费者/Oracle/npm/SDK/APE/loader/provider ZIP 各身份、raw 日志和严格 reader 负测齐全 |
| GX-12 · 新输入与审查 | 必要 QuickJS 补丁/recipe 显式版本化，不静默升级/删回归；新输入重取适用 M0/M1/M2；正式结案前独立 Standards/Spec packet 先生成并验证，再以各轴材料审查并处理发现 |

### T04 — Node Oracle 差分规则

- Oracle 固定原版 Node v24.21.0。取得对应原包后记录 archive/SHA、签名取得与实际验证状态、OS/arch/页大小/flags；产品构建/源码/fixture 输入独立锁定。设计中的发布页/metadata 调查不是取得或运行证据。
- 优先同 OS/arch 比较，同一原始 fixture 两端实际执行。module-sync/node-addons 等 profile flags 明示；不能将不同 profile 的预期混成默认 Node 行为。
- 对比结果、错误类型/存在字段、事件偏序、退出/文件等副作用及资源行为，不仅 stdout。计时/独立竞争用范围、允许结果集和因果，不用脆弱的唯一 trace。
- 仅在明确字段规范化路径根、PID、时间等环境值；记录规则，不能删掉待证明的路径/字符/状态。已知差异逐 API/选项/profile/platform/case 登记，不整模块屏蔽。
- Qaplet 特有有限预算、逻辑 fd/托管责任等独立产品验收并登记差异；不要求 Oracle 具备相同硬限。unsupported 负测通过不证明支持。
- 缺任一端实跑保留 not_run。实际 64K 产品验证与 Oracle 自身页大小分别报告，不要求把 4K Oracle 报告伪装成 64K 产品成绩。

### T05 — 平台、循环与长测

| 验收层 | 必需目标/行为 | 数值与完成判定 |
| --- | --- | --- |
| Useful CLI 本地完成 | Linux/Windows 消费 Ubuntu 供应字节，公开正负场景及真实终端/重定向 | 可单独记录 local_complete；不能签发正式 M3 或填补 M2 欠项 |
| 正式原生目标 | Linux x64、Windows x64、macOS x64、macOS ARM64、Linux ARM64 | 每目标覆盖适用新合同，至少 1,000 次 Node 应用创建/关闭/销毁＋100 次混合资源场景 |
| 实际 ARM64 64K | 原生优先，固定完整系统 QEMU 可补；实际 64K kernel/页信息 | 同样至少 1,000 生命周期＋100 混合；qemu-user 不计该覆盖 |
| Linux/Windows Full | 两端各有 Node 混合生命周期及持续 OPEN 单应用 idle/load/cancel | 各额外 10,000 次混合生命周期＋1 小时长测；合法保活，最终结束，不复用 FINISHED 应用 |

- TTY/Console、信号、路径/权限等按真实 backend 和预先明确的适用矩阵执行；未支持面有明确负测，不把必需平台缺失或失败执行改成“不适用”。Linux PTY/Windows Console 新 Unicode 门槛不能沿用旧 M2 成绩。
- 循环固定 warmup/资源基线，保存实际次数、时长、原始日志及最终回收事实；资源无累积泄漏。zero/释放断言对应 managed closed、owner handoff、physical completion/join 或 native quiescence 的实际屏障。
- CPU/RSS/延迟作为带环境/来源的测量，不编造统一性能阈值；小时测试不是 M8 的 24h 发布 soak。
- CI 分层遵循现有风险定向规则，新输入/核心 ABI/终止/调度敏感改动取得适用 Cross/Full；保留执行方式、缺失原生目标和正式欠项。本规格不触发 CI 或修改既有调度授权。

### T06 — 分发、原件与严格结案

- Ubuntu 供应构建和 SDK；其他平台验证同一供应字节。复用 [本地执行入口](../../docs/development.md)，不因本规格改编译器、缓存布局或既有 CI。
- 验证搬迁目录和离线消费，SDK 包含公开头/库、必要内建、声明/能力及包外纯 C Node 模式示例；运行产品应用时不依赖 Node/npm。Oracle runner 的测试依赖与产品依赖分开。
- 记录产品 source/recipe、消费者 source、Oracle archive/flags、npm 原包/依赖图、SDK、APE、loader/provider ZIP 及原始命令/stdout/stderr/退出/OS/kernel/CPU/页大小/时间/次数；不能把旧原件改写为新头成绩。
- 按 [证据合同](../../docs/development/evidence.md)使严格 reader 对错源、坏摘要、缺日志、重复矛盾和必需 skip/fail/not_run/timeout 失败关闭；必需项缺失不签发通过，外部 supervisor timeout/强杀不能变成产品清理成功。
- QuickJS 必要补丁有独立版本与 recipe/输入身份，不静默换上游或删旧回归；新字节取得适用 M0/M1/M2 新证据，旧成果只保留旧范围。
- 正式结案按 [独立审查材料约定](../../docs/agents/review.md)固定 base/head，分别生成、验证 Standards/Spec packet 后进行独立审查；修订后更新相应材料及验证，不能拿未生成 packet 的事实调查当正式审查。

### T07 — 完成标准

M3 正式完成须同时满足：全部声明方法/选项与生命周期映射到 AC-M3-01–12 并实际通过；GX-01–12 横切义务齐全；固定输入、五原生及实际 64K、循环长测、供应包消费、严格原件读取及正式独立审查均完成。未运行仍为未运行，局部成功不关闭父规格。

本规格发布只代表 ready-for-agent，Execution state 仍为 not_started。正式 M3 完成也不自动完成 M2 欠项、M4/M5/M6、M8 或长期镜像等独立 release-ready 门禁。

## Out of Scope

- 完整 Node API/全 npm 兼容；未声明方法/选项不能由模块存在推导为支持。pi-tui、Terminal-Kit 是后续兼容增量，不是首线最低门槛；Ink/WASM 不属本阶段。
- Node eval、一次 Runtime 多次应用启动、可恢复 stop/interrupt、独立 Context 句柄、安全沙箱或 OS 权限隔离。
- 网络安装/远程模块、.node 原生 addon、自定义 loader hooks/conditions、preserve-symlinks 系列选项、ESM 图重置/卸载/热更新。
- 未选 rejection 模式、domain/capture callback、captureRejections、EventEmitterAsyncResource、events.on 异步迭代、Promise interval 迭代。
- FS watch/readv/writev/sync/datasync、WebStream、自定义 fs/windowsHandle、Buffer 原始字节路径、legacy URL/Blob URL；额外 util/os/perf_hooks/全局方法不自动加入。
- shell=true、detached/fork/IPC、任意 PID process.kill、未验证 child 信号、整进程树管理；Clack path prompt 首场景、完整 grapheme 编辑、raw 'io' 和任意终端字体显示承诺。
- 任意 native/syscall/GC/析构硬抢占或固定硬退出时限、强杀 worker、回滚 OS 副作用、释放后旧 Runtime 指针安全检测。
- M4 网络、M5 QJB/VFS、M6 应用 APE 编译器和 M8 24h/发布门禁；本规格不取消已暂缓的原 ZIP 长期镜像要求。

## Further Notes

### 决策到合同与验收的追踪

Q1–Q53 全部为已确认输入。下表用于后续拆票/验收覆盖，不将任何源码调查升级为实跑成绩。

| 问题 | 主题 | 合同 | 验收责任 |
| --- | --- | --- | --- |
| Q1 | 正式 M3 范围及 M2 连续性 | B01、B24 | T05–T07 |
| Q2 | 十二组与真实应用最低线 | B23 | AC-M3-01–12 |
| Q3 | 显式固定 Node 模式 | B01–B02 | AC-M3-01、GX-01 |
| Q4 | process 实例边界 | B03、B06、B10 | AC-M3-07–08、GX-06 |
| Q5 | 公开验收接缝 | T01 | T01、GX-09、GX-11 |
| Q6 | 一次应用及有限返回 | B01、B03、B05 | AC-M3-01、AC-M3-08 |
| Q7 | 格式判定 | B08 | AC-M3-01 |
| Q8 | 文件/包解析 | B08–B09 | AC-M3-02 |
| Q9 | CJS 缓存/失败 | B09 | AC-M3-02 |
| Q10 | 完整 URL 身份 | B08 | AC-M3-02、GX-05 |
| Q11 | 双向互操作 | B09 | AC-M3-02 |
| Q12 | nextTick 与检查点 | B07 | AC-M3-08、GX-07 |
| Q13 | 当前实例视图/快照 | B10、B14、B16 | AC-M3-06–07、AC-M3-09 |
| Q14 | argv/真实启动身份 | B02、B10 | AC-M3-07 |
| Q15 | 内建/全局身份 | B10–B19 | AC-M3-03–05、AC-M3-07、AC-M3-11 |
| Q16 | 活跃执行模型 | B07 | AC-M3-08、GX-07 |
| Q17 | beforeExit/自然完成 | B05 | AC-M3-08、AC-M3-10 |
| Q18 | 强 exit/不跑 SDK 清理 JS | B04、B06 | AC-M3-08、GX-03、GX-06 |
| Q19 | 异常/拒绝默认 throw | B06 | AC-M3-08、GX-04 |
| Q20 | 活跃账本/基础默认 | B07、B22 | AC-M3-08、GX-05、GX-07 |
| Q21 | Buffer 子集 | B11 | AC-M3-03 |
| Q22 | EventEmitter 子集 | B12 | AC-M3-04 |
| Q23 | Stream 子集 | B13 | AC-M3-05 |
| Q24 | FS 子集/异步边界 | B14 | AC-M3-06 |
| Q25 | Timers/Abort/时钟 | B15 | AC-M3-07–08 |
| Q26 | SDK stdio 映射 | B02、B17 | AC-M3-10–11、GX-01 |
| Q27 | 直接 child 托管 | B16 | AC-M3-09、GX-03 |
| Q28 | 精确真实 npm 输入 | B23 | AC-M3-12、GX-09 |
| Q29 | 新增完整预算 | B22 | GX-05 |
| Q30 | Stream 选项/取消/硬限 | B13、B22 | AC-M3-05 |
| Q31 | 逻辑 fd/FileHandle/流 | B14 | AC-M3-06、GX-03 |
| Q32 | Readline/TTY/Unicode | B18、B22 | AC-M3-11 |
| Q33 | cache/配置/失败分类 | B09 | AC-M3-02 |
| Q34 | JSON/module/解码 | B08–B09 | AC-M3-01–02 |
| Q35 | 条件/symlink profile | B08 | AC-M3-02、GX-09 |
| Q36 | Path/URL/辅助闭包 | B19 | AC-M3-06–07 |
| Q37 | 真实身份/env/cwd | B10 | AC-M3-07、GX-08 |
| Q38 | 调度偏序/混用 | B07、B13 | AC-M3-05、AC-M3-08 |
| Q39 | 信号/raw 输入 | B18 | AC-M3-11、GX-02 |
| Q40 | child 信号/超时/缓冲 | B16、B22 | AC-M3-09 |
| Q41 | 异步输出/排空/清理 | B05、B17 | AC-M3-10、GX-03 |
| Q42 | 应用码/核心/native 分轴 | B03、B05 | AC-M3-08、GX-04 |
| Q43 | CLI/独立 SDK/无 eval | B01–B02 | AC-M3-01、GX-01 |
| Q44 | 错误字段/通道/安全诊断 | B20 | GX-04 |
| Q45 | 内建身份/缺失 API 形状 | B21 | AC-M3-02、GX-08 |
| Q46 | 矩阵/查询/类型同源 | B21 | GX-08 |
| Q47 | 差分/精确差异 | T01、T04 | GX-09 |
| Q48 | 十二组/真实应用正负场景 | B23、T02 | AC-M3-01–12 |
| Q49 | 本地/五原生/实际 64K | B24、T05 | GX-10 |
| Q50 | 循环/小时长测 | T05 | GX-10 |
| Q51 | 强退出/活跃敏感 probe/新输入 | B06–B07、T03、T06 | GX-03、GX-06–07、GX-12 |
| Q52 | 搬迁/供应/严格证据/审查 | B24、T06 | GX-11–12 |
| Q53 | 共同理解/固定测试边界 | T01、T07 | 全规格完成标准 |

### 当前事实与后续实施责任

- 设计记录保留此前固定 Node 文档/源码、QuickJS 传播路径及原 npm metadata 的调查来源。当前产品只有既有文件 ESM、host:/qaplet:* 及 M2 原生能力；这些不证明本规格的 Node/CJS/resolver、强退出或 Node 阶段已经实现。
- Node v24.21.0 的原包/签名与本地摘要、Commander 原包、Clack 全部叶子依赖核验和完整离线锁仍须实施取得。已有局部 tarball/摘要不能替代完整输入身份。
- 单一能力事实源采用已确认的 `compat/matrix.json`，查询命令为 `qaplet capabilities --json`；后续实施需建立其可验证 schema/生成或一致性校验以及逐 API/选项/profile/platform 的实际 case 清单。
- 精确 C 函数拼写/新增编码、缓存失败分类、静态导出识别清单、退出钩子竞争及真实 OS 退出码由实现和固定 Oracle/probe 落实。本规格已固定其公开行为、所有权、默认值与验收责任，不能借这些工程选择减少确认范围；无法满足时保留阻塞/未完成。
- 本次仅发布规格并同步文档入口，不创建实施票、不领取工作、不改产品代码/测试/输入锁、不运行产品构建或平台验收、不提交 Git。后续拆票应按可独立验收的纵向行为及真实阻塞依赖组织。

## Comments

2026-11-07：用户调用 `/to-spec`，要求整理正式接口合同、生命周期、完整预算和验收，明确沿用 Q5／Q47／Q53 测试边界。依据全部已确认决策发布为 ready-for-agent；包含 140 条用户故事、24 节实施合同、12 组功能验收及横切接口/资源/证据门槛。M3 实现和任何新增验收尚未开始，既有 M1/M2 与独立发布门禁保持原范围。
