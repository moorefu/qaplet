# 第 14 票 ESM/CJS 互操作独立复审

集成基线为 `a554360913b784d06e1c70dcae92535f1d30a945`，候选为 `9eb71a0e7d436a62cf53f525b9790a12564f924b`。两轴分别使用已核验的 packet，保存在 `out/qaplet-m3/reviews/14-continued-9eb71a0/`。本地普通验证的固定产品为 `f40f2e5ec879d1ec17b91c8765a84ba3e9975c81`。

## Standards

- SDK 嵌入并分发 `cjs-module-lexer`，应在根 `THIRD_PARTY_NOTICES.md` 记录版本、来源和许可。
- 开发预检仅在存在 scanner lock 时运行校验。lock 单独缺失时仍可保留已编译的头文件，应检出这种不完整的源码状态。
- `load_file` 的多个位置参数和路径注释掩盖借用及转移所有权。修正注释和调用契约。

## Spec

- B09 的 `require.cache` 可读项缺失。固定 Node 的同步 `require(ESM)` 发布 CJS 侧缓存条目，其 `exports` 与返回对象相同。候选未发布该条目。
- 需覆盖 preparse 成功、缺少 named export 导致 link 失败后的源码归属，并通过公开 C 触发模块数与实例源码总额的实际拒绝。
- manifest 已记录内嵌 NUL 导出名的边界，需以可执行用例证明该名称的 ESM slot 与 default 属性各自行为。

Windows x86_64 使用固定 Node v24.21.0 及 `f40f2e5` 的 Ubuntu 供应 APE 运行 `esm-require-cache.cjs`。两者均退出 0。Node 在第一次 require 后观察到条目，并验证 `exports` 同一性。Qaplet 两项均为 false。显式插入替换值、删除后恢复，以及 ESM namespace 观察均一致。fixture、进程退役与输出存于 `out/qaplet-m3/14-continued-observations/`。
