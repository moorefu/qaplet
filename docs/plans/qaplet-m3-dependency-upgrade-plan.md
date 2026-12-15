# M3 后的两次依赖升级

从 [PR #5](https://github.com/moorefu/qaplet/pull/5) 合入的 `998e8a41` 出发。每组按自己的提交、统一锁、配方、归档及报告回读。五目标消费同一份 Ubuntu 供应，Node v24.21.0、npm、应用夹具、公开 ABI、预算与生命周期不随组别调整。

2026-12-15，[U04](../reviews/qaplet-m31-full-validation.md) 与 [U08](../reviews/qaplet-m32-full-validation.md) 已完成。以下保留实施时的分包与风险约束。

| 包 | 工作与退出条件 |
| --- | --- |
| U01 | A 对照使用 Actions 41169443573 / 13031425078、QuickJS 28335104 和 15 个补丁。核对合入、原件和未关闭项，重测本地供应。 |
| U02 | B 固定 [5.1.0](https://github.com/jart/cosmopolitan/releases/tag/5.1.0) 的 tag commit、Release、asset、原始长度和摘要。重测 ZIP、权限、链接、编译器与独立加载器。 |
| U03 | 复用 5.0.0 适配，核对[新增 18 个提交](https://github.com/jart/cosmopolitan/compare/5.0.0...5.1.0)、实际 ZIP、辅助工具、SYSLIB 11、TLS、NTFS 和网络 ABI。Ubuntu x64 先跑受控 Hello、引擎、CLI、SDK、包外 C 和 Fast，再验证同字节 Windows。 |
| U04 | 候选执行适用的 M0–M3、五原生、真实 64 KiB、断网双构建、循环及 Linux/Windows 长测。严格回读，独立双轴复核后才允许晋级 B。 |
| U05 | 隔离审计 [76 个提交](https://github.com/bellard/quickjs/compare/2833510432045f72915919cef680ba59e5153b16...1cbb32a0b5d235b04cfffb55889958b4ea147fed) 及每项 overlay，不改 B 的引擎。 |
| U06 | B 通过后，在同一 5.1.0 上将 C 固定到 1cbb32a0，逐项移植，重新物化 pristine、patched、补丁清单、兼容身份和统一锁。 |
| U07 | 引擎原生 sanitizer 与 APE 分别留证。覆盖值布局、存储所有权、模块策略、终止、中断、Promise、OOM 和集合迭代。 |
| U08 | 重做 U04 全范围，比较 A/B/C，复核能力声明和 M4–M8 前置，审查通过后形成合入候选。 |

主要风险为双架构生成代码、64 KiB 装载、线程局部存储 ABI、Windows 进程与句柄、Mac 加载器，以及 QuickJS 所有权和终止传播。失败按原合同保存原件，先在同环境复现。回滚时检出上一个已验提交及其配方和锁，使用对应内容寻址缓存重新校验。禁止自动回退、重新标注旧成绩或共用不同引擎对象。

比较相同测试程序、宿主、页大小及负载下的冷缓存与热缓存构建、APE/SDK 大小、进程启动、RSS、空闲 CPU、JS 运算与分配、Map/Set、Buffer/TypedArray、异步延迟和周期资源。记录样本和不能控制的缓存条件。阶段内优先本地与定向回归，稳定候选才跑 Full。

预计 M3.1 为 30–72 人时，M3.2 为 48–96 人时，约 5–10 个有效推进日。M2 历史欠项、长期不可变镜像及 M8 的 24 小时长测独立跟踪。M4 网络、M5/M6 导入资源和 M7 映射保持研究范围。
