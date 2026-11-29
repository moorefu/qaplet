# M3 第 40 票合入验收

2026-11-29，集成基线 `6cf964ae733f6d76c9c4e6d05ed08c0a8cce8e82` 以 `ac1e40c26f2bba1ad757a598693acaa4b1481cdd` 无快进合入评审补证 `ac6dd30ad6dd4abdfb7a787b4ebac87375d842cd`。Ubuntu 固定源码 `23fe2889f6ee42b1617dca7f9ad7b879b5c41562` 已随 `1763e5f` 合入。此次合并只更新包外验证驱动、测试和文档，复核确认 1,198 项 SDK 配方输入均与固定源码一致。

- 原审查头 `8564f8f` 及 `8564f8f..ac6dd30` 补证的 Standards 与 Spec 材料均通过 `scripts/review_packet.py verify`，分别位于 `out/qaplet-m3/reviews/continuation-20261129/40-8564f8f/{standards,spec}` 和 `40-ac6dd30-delta/{standards,spec}`。重算 34 项原件及补证 SHA-256，五份 D 盘留存供应与 C 盘原件的大小和哈希均一致。完整身份与原件路径见[封存与补证记录](validation-40-commander.md)。
- 同一封存 CLI 运行原版 Commander 15.0.0，两端各通过 12 项固定 Node v24.21.0 对照。以封存 SDK 在 Ubuntu 包外编译的同一 C Host，两端各通过四项普通场景和两项受控堆预算场景。8 字节上限下，恰好 8 字节成功并写出 `ABCD123` 加换行。超过 8 字节的可读文件在实际 stderr 报 `ERR_QAPLET_LIMIT`，缺失文件报 `ENOENT` 和 `open`。读入获准后触发 stop 时目标仍缺失，受控堆超限保留 `QAPLET_MEMORY_LIMIT` 首因，关闭后核对资源退役。
- `fs/promises` 原始错误字段在 Linux 五项全匹配。Windows 五项均记录 Qaplet 无盘符的根路径与 Oracle 带盘符绝对路径的差异。嵌套于普通文件的读取还分别返回 `ENOTDIR/-4052` 与 `ENOENT/-4058`，两端 `errno` 均为数值，单路径操作均无 `dest`。应用诊断继续使用实际请求的操作数。
- `out/qaplet-m3/40-commander/name-accessor-23fe288-{posix,nt}/report.json` 复核了早期有关 `Error.captureStackTrace` 读取帧函数 `name` getter 的假设。固定 Node 与封存 Qaplet 在捕获及读取堆栈后均记录零次 getter 调用，原假设已撤回。双宿主 `capabilities-23fe288-v2-{posix,nt}/report.json` 中，CLI 与包外 C 静态查询指向同一封存能力矩阵，Node 与 legacy C 实例查询报告相同矩阵身份。封存类型调用点检查通过，完整 SDK 声明检查在开启库检查时保留既有 `QapletBuffer` TS2430。

第 40 票完成 Linux／Windows x86_64 声明本地验收，累计接收 01–37、40 共 38/48 票。第 38、41 票继续实施，第 39 票等待第 38 票，第 42 票等待第 39、41 票。其他原生平台、实际 64 KiB、耐久及正式 M3 门槛待后续票验证。
