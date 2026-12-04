# 20 应用退出码与驱动原因复审修整

Classification: aggregate。此前 [e79d3fa](20-validation.md) 与 [1b4c0af](20-review-fix-validation.md) 的实际运行保持各自产品身份。本次合入已接收的 15，保留 `222700a8ea8e1ce18f33097ca422efd46b04430b` 产品与 `6794aa3268ba963122a5d984cabb120471b0ddc1` 接收文档。合成时保留双方矩阵 case、entry 及 SDK consumer／Host；重新生成能力与版本头。合入所携带 QuickJS 0009 patch 的空白上下文保持 15 已核对字节。

## 分离的运行证据

- 原始复审 Windows tagged fixture 及日志保留在 MAIN `out/qaplet-m3/reviews/20-finish-unsettled-rereview/tagged-exit-windows/`。同字节 pending fixture SHA-256 `9c96ad4fea61dd619fbe9e63889a67b3fefca870e89927b62544de43f8640716`。补充 settled fixture 摘要 `6da138c4261cc51d2894c47528c20cdd6237be3fb72f0bba11312c5d445d86d0`。两宿主旧 `1b4c0af` 在 pending 与 settled 都返回 1，固定 Node 返回 0，原件为 ownWT `out/20-settled-tagged-cli-red-1b4c0af-{linux,win}/`。
- `0a9da6c203ca0f368e8370398832a215ce9ea581` 中间普通供应位于 MAIN `20-sdk-0a9da6c/`。它的 paired CLI 只剩 settled tagged 为红，pending tagged 已绿，见 `20-core-0a9da6c/interim-cli-{linux,win}/`。各 13 项 Host CLI 复验通过。真实 broken／invalid stdout 产生 IO_ERROR 和实际退出 1，Node 先写入 exitCode=0 后耗尽调度预算仍报告 DISPATCH_LIMIT 并返回 1。
- Ubuntu 受控 linker `--wrap` 探针先调用真实 exit hook，通过公开 SDK 观察 FINISHED、UNSETTLED_ENTRY、root false、应用码 0 和尚无核心首因。然后启动真实外部线程发布 SDK stop 并 join，确认 STOP_REQUESTED 后才把控制交回真实 checkpoint。旧 `1b4c0af` 报 run/drive code 23 与 reason 3，`0a9da6c` 报同一 code 和 STOPPED reason 5。两端实际 close／quiesce／destroy 完成。控制接缝只用私有 QuickJS 头声明真实返回 ABI，观察字段通过公开 SDK。ownWT `out/20-stop-after-exit-red-1b4c0af/report.json` SHA-256 `573e274e662008916a98e3f36ac0819963de75dc283e7459ddb585f2f2c9006c`，green `out/20-stop-after-exit-green-0a9da6c/report.json` SHA-256 `72ffc8629ddf4c04c4970cc12dac1c58672e1ec45083d3dbec975f454ac03604`。记录范围为强制边界及实际 stop 线程，普通竞态调度保持独立。
- `0a9da6c` Linux 构建并实跑的封装外 C 两宿主各通过 natural 8 和 strong 26。Windows 实际消费同一批 APE。natural、strong、strong allocator probe 的 APE SHA-256 依次是 `e1bc3939d7be826c57a1c9892d56dfdd90f914ae2857b5217fb4c4936eaf1bc4`、`e011855eaa2dd62e69fe42e0c0a9591e281e5bcce34b91456f296a63892275e8`、`c4cb21fa4f47f63b6a7f175c137d92efbc597bf09c75a840b42d3145c5505850`。见 MAIN `20-core-0a9da6c/c-{linux,win}/`。

## 最终产品与 Host 退出

最终 `9a8afe3879c7a1bfc738b803e1c9ed0e76c7f37d` 从公开 FINISHED／OPEN／无核心首因快照选用应用码，类型化诊断保持原码。Host 输出、OS interrupt/control、清理与恢复分别保留失败出口。drive reason 由实际 finish／checkpoint 路径报告，较早提交的应用原因与核心 stop 可分别观察。

Ubuntu 从固定 Git 供应，MAIN `out/qaplet-m3/20-sdk-9a8afe3/` 通过并回收。核验 1,643 个 Git 文件、1,040 个 recipe 输入、823 个 SDK 组件、852 个分发文件及 851 个 ZIP 成员。

| 绑定对象 | SHA-256 |
| --- | --- |
| Recipe | `ba03676689a47ee9309f81d0fa00766abeaec81d041936a334bf7eec0e485fc0` |
| SDK | `e15d4e0008615fd846872b3d025afcf4401e7af63d959df432191b097ef94907` |
| ZIP | `87569e88dd2704a7890ff0eacf1c951d012bbff7154bca2c2623ad912c1862d6` |
| CLI | `9ae6ccee876783a9155b5e77621754ddb32b1e890b6be9c262ca2822ddcaa011` |
| Canonical input | `62964e93108a6c231a76eed71f42e00e778c32a846ad3e3c095542dabec82e39` |

MAIN `20-review-final-9a8afe3/cli-{linux,win}/` 各通过 natural 13、strong 28、checkpoint 13、Host 13、JSON 9、编译能力输出 1。两侧 tagged 实际 OS 退出均为 0，pending／settled hook 参数分别为 13／0，Qaplet stderr 保留 `code=6 UNSUPPORTED`，pending 另有 UNSETTLED_ENTRY。两项 15 mutation fixture 初次在父目录执行，Node 与 Qaplet 都读取不到相对路径。原始失败保留于 `adjacent/json/`。修正到各自独立复制的 fixture 根后，9 项实际通过，索引采用 `adjacent-cwd/`。Ubuntu 生成检查和 12 项 capability contract 通过，ownWT `out/20-review-static-9a8afe3/`。

两产品的 x86_64／ARM64 封装各逐字比较 35 个归档成员，只有 `capabilities.o` 变化。其余 34 个，包括 execution、loop、runtime、node_process、node_checkpoints 和 QuickJS 对象，两侧均逐字一致。矩阵只新增 settled-tagged case 与原有 exitCode entry 的 case 引用，公开 accessor 类型及其他 shape 保持。比较报告 SHA-256 `0dfc6c2f794f9d415f91865bccd8357f7bdec248c037fd9b277fd9694eb792d1`。实际 C 与受控执行仍绑定 `0a9da6c`。

当前索引为 MAIN `out/qaplet-m3/20-review-final-9a8afe3/evidence-index.json`，SHA-256 `f9b1067cb967f854629bb87892ef32f1c8928d496516096156b8ef9dea4b1219`。各原件保留实际命令和原始输出，所启动的执行已经退出并回收。运行范围为 Linux x86_64 与原生 Windows x86_64，ARM64 保留构建／链接及字节检查，正式跨平台／耐久／输出排空按原票范围。Execution 继续为 in_progress，交独立复审与根接收。
