# 0026 用同一套编译器组合启动模式与资源布局

状态为应用模式集成候选。依赖 [资源窗口](0024-large-resource-windows.md)、
[应用启动](0025-application-modes.md) 与 [内嵌标准库](0014-embedded-builtins.md)。
M7 与启动模式独立提交和验收。普通构建不启用模式选项。

## 决策

| 维度 | 选择时点 | 责任与合同 |
| --- | --- | --- |
| Runtime Profile | Ubuntu 生产供件时 | `--m4-provider --installer` 选择可用模块。可选 `--app-modes` 使编译器接受启动参数。锁定一份引擎、库、Loader 和 Host 模板。记录输入锁、编译选项、Host 和最终编译器摘要 |
| Resource Layout | 打包应用时 | 原有小资源继续进入 QJB v1。Installer 的 `pack --store` 产生 QJB 与相邻的 assets.qap，`compile --store` 追加 APE 内嵌 STORE，另给 `--external` 可同时绑定一个外包 |
| Application Mode | 最终编译时 | 默认 CLI。启用模式的编译器接受 `--mode cli\|gui\|service`。前台 service 的信号与退出由应用和监督器负责。GUI 仅改变受验宿主 PE 的 Subsystem。Linux 启动入口、ABI 1 和 QJB 内容不变 |
| Application Identity | 交付时 | 图标、版本、快捷方式和系统注册单独归属。浏览器拥有其窗口。此提案不支持在 STORE 定位后再插入 PE 资源。此类变换需要重新规划偏移、完整验证宿主和分发身份 |

`scripts/qjb_preview.py` 在同一个构建中先链接应用宿主，再用实际宿主生成
`qjb_template.h`。只有构建器调度资源命令。其内嵌 JS 工作程序委托同一个
编译器处理普通包、探测布局及最终主机。两次组装只填充模板和固定宽度索引，
不再次编译 Runtime 或 Loader。产物中不需要编译器或系统 Node.js。

资源命令固定参数顺序，例如
`compile app --store small --external large --entry main.mjs --mode gui -o app.com`。
外置路径使用 `pack app --store large -o app.qjb` 后再
`compile app.qjb --mode service -o app.com`。要求空的私有输出目录。
`verify app.qjb --assets` 核对外包，内嵌或混合布局使用
`verify app.com --assets`。inspect 只检查结构。检查宿主时只用 PE 字段
选择重建哪一份参考模板，随后逐字节比较完整前缀。未启用 GUI 的编译器
不能认证 GUI 模板。无效参数、被改写的宿主或缺失外包均报错。

## 构建组合和身份

构建命令可按应用所需模块组合。例如在 Ubuntu 运行
`python3 scripts/qjb_preview.py build --installer --m4-provider --large-archives --app-modes --check-builtins -o out/modes`。
移除 `--large-archives` 保持普通上限。此开关与模式选择相互独立。
即便启用较高构建上限，实例预算也须显式声明。CLI 默认以及前台 Service 保留控制台模板，
GUI 仅使用已验 PE 子系统字段。应用参数不增加 QJB v1 的字段。
示例的 `build.json` 在 QJB 外单独记录供件、图标、版本和编译后的程序摘要，
不修改现有公开 SDK 和发行清单。开发脚本 `node tests/fixtures/app-modes/closing.mjs`
通过可控浏览器和延迟排空回执，验证关闭开始时已取消窗口身份定时器。
实际浏览器显示与回收另验，终端用户无需 Node.js。

## 验证与退出

在 Linux 和 Windows 分别运行
`python scripts/app_resource_modes.py <qaplet-one.com>`（Linux 可用 python3）。
对三种 STORE 布局分别运行默认、CLI、service 和 GUI，验证 64 KiB 边界的真实
字节、PE 之外的字节一致性、无效选项与篡改拒绝。该测试没有打开浏览器，
桌面可见性和任务栏身份由 Orbit 与 Tide 的独立验收覆盖。
超过内嵌上限的资源使用外包。超大单文件、公开签名与系统服务注册均未承诺。

不接受为每种组合预编译和携带不同的 Runtime。出现回归时移除组合改动并
恢复原有 M7 构建流程，不改已有产品、资源格式或 SDK。
