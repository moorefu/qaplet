# 19 Runtime 终止通道输入晋级

这只晋级已验证的引擎输入，不是最终普通 SDK、本票验收或未运行平台的成绩。
原 Bellard commit/tree、109 项 pristine inventory、VERSION、许可和前五项 overlay 不变。
原 source lock 原字节保存于 `third_party/quickjs/history/source-before-m3-runtime-termination.lock.json`。
共享旧缓存不变；新缓存由原已验 Git objects 离线重新 checkout、逐项比较 pristine、顺序应用六项 patches、再逐项比较 patched inventory 后发布。

- overlay `0006-runtime-termination.patch`：`51ddcf6ac6ec771942ccefa86444cadcb3eaad1715152719b26600dbb7f0dc4b`。
- patchset：`cdf772a0183c312956028dc048c3e1e42de8c122c71058d53b3c1371d4518b8b`。
- patched inventory：`879b6abe07632ebcab7852981e3c713554bf3ed8a251af20ed4dbe2a88ecff4c`。
- input_id：`806beec417cb4e5b1030304a38a029ce1b133a34eea55665c76fe534c0e5751b`。
- canonical 仅改 selected_pending_validation 为 pinned；候选 `toolchains/m3-19-termination-candidate.lock.json` 保留 selected 原值，input_id 不变。

引擎新增 owner-only、不可撤销、无分配的 application/core 终止通道，原因不寄存在普通异常值或 Promise rejection 中；native/class call 返回、调用入口、解释器展开和 job 边界检查通道。可选、禁止用户 JS 的 handler 把 SDK 既有核心首因发布到引擎。未开启 handler、未请求终止的旧模式保留原行为。没有 libc exit/_Exit、清除/恢复接口或公开 Qaplet ABI 布局修改；新增 application reason 使用枚举尾部值。

实际受控原件均在主工作区 `out/qaplet-m3/`：

- `19-input/` 保留旧 uncatchable 短续行红、18 项普通异常/uncatchable/强传播 probe、ASAN、core 首因不可替换、拒绝重入与第二 Runtime 存活、完整源码重建及普通 selected 输入拒绝。独立引擎 probe 不作为 SDK 验收。
- `19-controlled-sdk-e081081/`：源码 `e081081ba2425f7519a72c77d8fde54974f63bf5`，recipe `30eb49ba03967b272dcd51c25a17de12ca63a2051cd05daab817a28b2799d7ec`，SDK `df3d73c7cfe13918d07a2ba8ea270e02049c208e276b72324c427df890f63743`。CLI 21 中 20 通过，null 参数真实不符；C fixture 错用未支持的 Host require、2 MiB factory 配置不足。原失败保留，不改写。
- `19-controlled-sdk-41c7ef6/`：源码 `41c7ef644a1980cd8bf39ab400093df4e10e09ca`，recipe `2102dea88075006632d62fe0337fbfb47bc3e83c9644e3da316df2381e0d7bb6`，SDK `324a200f11ccf03337849291669e31cbfbc4ec5decfb48eff1ce201fe7cbcc86`。`19-controlled-cli-{linux,windows}-41c7ef6/` 各 24/24；`19-controlled-c-{linux,windows}-41c7ef6/` 各 15/15。C 首因、真实 malloc NULL、单独 heap 配置拒绝、stop、退出钩子、多 Runtime、实际 held executor 的 CLOSED/BUSY/释放后 quiescence 分开验证。
- 相同 archive、相同引擎结构/API 与相同 public C 断言的额外 link adapter 只把应用 JS_Terminate 改为单次 uncatchable；八条短 async/Promise/generator/module 路径在两个宿主均实际保留约 3 MiB 纯 JS 存储，公开堆阈值断言红。Host 只有退出前的 snapshot/同步 exit 钩子调用，退出后没有靠拒绝 Host mark 判定。Linux `weak-sensitivity.json` 与 Windows 原报告及 `weak-sensitivity-reader.json` 保留实际值；Windows C main 的原始非零码 256 未归一化为 CLI 码。首 reader 误期待 1 的原件不改。

Controlled supplier 只在外部适配器为既有 frozen dev supplier 命令追加 `--controlled-probe`；产品、fixture、断言和结果未由适配器修改。对象观察器保留实际 C source/header/archive → x86/ARM 编译对象 → 单次实际 link → repack → 执行的链；ARM 只有编译，未执行。最终普通供应另用未修改的主仓库 `scripts/dev.py --repo MAIN --source-ref FULL_SHA build-sdk`。

后续普通源增加的 signed SDK 结果、PENDING close、held 输入持续计费与环境 sentinel fixture 另行验证，不继承 41c7ef6 的 source grade。旧 M0/M1/M2 与当前文件模块定向回归、新普通供应、最终索引和 fresh 两轴审查仍是本票交付责任；43–48 的全平台/64K/耐久门禁不由这些记录关闭。父规格、设计与 ADR 原字节不变。

数值边界补测另保留 `19-large-code-oracle/` 与 `19-safe-integer-red/`：原版接受 safe integer 后作 Int32 读回，超出 safe integer 的数值/数值字符串为 RangeError/ERR_OUT_OF_RANGE。旧 41c7ef6 对同一新 fixture 为 product1/Oracle0；最终 facade 改用初始化时捕获的 Number.isSafeInteger。已冻结的普通 7599d70 供应不改写为该修正源码成绩；最终普通源另行固定。
