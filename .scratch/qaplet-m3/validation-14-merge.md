# M3 第 14 票合入验收

2026-11-28，`codex/qaplet-m3` 以 `90fb5968287d6497ea8a56602d42ec9b53b3e88e` 无快进合入第 14 票。第一父提交为 `3a89477c69f79623d056cdf85946da75e63838ac`，第二父提交为 `c090799d08fa9c5a9b75f3d39beb805b1b24de4e`，合并树为 `e54f201612bf5e56df72134881a805d2f6dd03c8`。产品、审查和实际运行固定于 `77b52bc30652b549462ada296d6c46699ddd92d4`，其中已包含接收的第 22 票产品合并 `5562c29268cde922ee14d194cac43b7046635d3f`。从固定产品到合并树的 5 个文件差异均为票据、索引或验证文档。

## 独立复审

根工作区重新验证了 `out/qaplet-m3/reviews/14-22-composed-77b52bc/` 的独立材料。两轴固定基线为 `5562c29268cde922ee14d194cac43b7046635d3f`，审查头为 `77b52bc30652b549462ada296d6c46699ddd92d4`。

| 材料 | `packet.json` SHA-256 |
| --- | --- |
| Standards | `921b71612c61bc14fda28c4d676e4774cee0b3663cd98703440a73aaec8c5433` |
| Spec | `592c92017db134d3e6937e55f1bb96403e3cf4ca84b8d641a8e463814f3d6ca4` |

Standards 未发现已有规范违规，保留合并重复数组计数辅助实现的维护建议。Spec 无阻塞项。首次 require 成功发布规范文件名缓存并保留 exports 身份，显式替换与删除后回填均有公开差分。根 notice 和 scanner 源码预检随修复补齐，路径借用与释放责任已明确。包外 C 实际触发单文件源码、实例源码总额和模块数拒绝，并核验 named export 链接失败后的 93 字节保留及缓存身份。原始发现、历史失败和修复供应见[独立复审](review-14-require-cache.md)和[修复验证](14-require-cache-validation.md)。

## 固定供应与运行

Ubuntu 22.04 WSL x86_64 完成冻结供应的 114 条 producer 命令。根工作区再次核对供应 Git 与冻结快照的 1,740 个文件，并将 1,064 项 recipe 的冻结文件、供应 Git、候选 Git、合并 Git、主工作区 index 和原始字节逐字核对。SDK ZIP 的 SHA-256、863 个唯一成员及 CRC 均通过。Git 空白检查只报告两个已锁定 QuickJS 补丁的 unified-diff 空白上下文和结尾。其余文件通过空白检查，补丁原字节通过冻结配方核验。

| 供应对象 | SHA-256 |
| --- | --- |
| Pinned input ID | `65a59a9abd8a951335f4b448c96ebfef56e5adcfb3dae5ffd75b9ad7c1bd9569` |
| SDK recipe | `9d1742f6195efacbeeff0cb912670eb7ec88dc37c8c11b274f8847351c7b2e18` |
| SDK aggregate | `8c993ef10627f0eaca7eb02b79d800fd3cd54ac8ecb39bf34f135cd34e0913c7` |
| SDK ZIP | `17c314e59f4562b2ad408e00f2c8f1a454b716dbb79694ec9ba4178652d6a06b` |
| CLI APE | `572d91e79a779782b54e32ea2a49ed2ffb1517064433b8905e6adae4a7f7701a` |
| 互操作包外 C APE | `01d761398a066073000e971ae4a436d78af36deb72f85e3c9508841a016b9f7f` |
| Writable 包外 C APE | `9e6f9e58b3e3e87c7fcc1d7e1b309942bb1d58cb2ae13dbc481db7c5f6fb8a65` |

Ubuntu x86_64 和原生 Windows x86_64 使用同字节 CLI 及各自固定 Node v24.21.0。每宿主通过普通 ESM/CJS 互操作 18/18、Stream default 与 named builtin 同步 1/1、CJS 5/5、JSON 9/9。Ubuntu 使用封存 SDK 的公开头文件和静态库编译包外 C consumer，两宿主各通过 4/4，退出前完成 Runtime close、quiesce 和 destroy。合并供应的两宿主 Writable 回归各 44/44，含同字节包外 C APE。本轮无 npm 应用输入。命令、报告、日志和执行清理观察见 `out/qaplet-m3/14-22-cache-validation-77b52bc/`。

两宿主重现了声明的 [NUL 导出名边界](../../tests/fixtures/node-oracle/interop-nul-boundary-suite.json)。双方都退出 0，CommonJS default 的完整属性值仍为 42，单独的前缀 named export 仍为 17。固定 Node 提供内嵌 NUL 的 ESM named slot，Qaplet 的 NUL 终止接口省略该 slot。早先固定供应上的两项独立 Windows 探索继续记录为 mismatch。Node 在 ESM 体执行期间公开 `loaded=false` 的缓存条目，Qaplet 在 require 成功后发布。删除缓存并将 typeless `.js` 改写为 CJS 后，Node 的 require 得到新值 9，Qaplet 保留旧 ESM 值 7，两者的 import 均得到 7。见[探索记录](14-require-cache-validation.md)。

## 合入工作区检查

Ubuntu 22.04 WSL x86_64 实测 4 KiB 页。合并提交通过执行上下文与预检、CJS lexer 和 Stream 嵌入核验、能力生成核验、3 项预检合同和 12 项能力合同。Git 换行设置仅在该验证进程中使用 `core.autocrlf=input`。

| `out/qaplet-m3/` 收据 | SHA-256 |
| --- | --- |
| `14-22-cache-root-verification-77b52bc.json` | `be49f4adf9aae0e29346f5c24c8ed0cf7497c965c2e30c92c8e655340bb04ffe` |
| `14-merge-77b52bc/merged.json` | `c50180584533180df1a05a7a6510d9428a6f8c17d9c76ca8f28d820f2cdc0276` |
| `14-merge-77b52bc/ubuntu/validation.json` | `cd71c8176225d8f9e230bbb7863546d578ceabf6eaadc64bdcf51bf1b2b545c1` |

本票的声明本地互操作范围 `local_complete=true`，Execution 为 `completed`，Status 为 `ready-for-agent`。其余原生宿主及实际 64 KiB guest 为 `not_run`。更广的 Node 兼容、正式 M3、耐久、严格证据、旧 M2 欠项和发布门禁仍待各自验证。 `formal_complete=false`，`release_ready=false`。
