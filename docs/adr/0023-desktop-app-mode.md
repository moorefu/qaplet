# 0023 Desktop App Mode

状态：Accepted for independent development

日期：2026-12-20

## 背景

Qaplet 需要提供接近桌面应用的使用体验，同时保持单文件 Runtime、离线应用交付和 Minimal Native Core。项目已有 HTTP Server、网络、文件、资源计量和进程启动能力。引入内嵌浏览器或新的 GUI Native Core 会扩大体积、平台适配和安全审查范围。

## 决策

Desktop 首版采用本地 HTTP Server 加系统浏览器 App Mode。应用通过 `qaplet:desktop` 使用浏览器探测、服务启动、会话打开和生命周期控制。实现优先使用 JavaScript Builtins，Native 层只复用现有平台原语。

首版支持 Desktop、Browser、Headless 和 CLI 四种运行模式。默认监听 `127.0.0.1` 的随机端口，每次启动生成一次性令牌，并对 Host、Origin、API 和 WebSocket 执行校验。浏览器启动失败时回退到普通浏览器，再失败时回退到输出本地地址，除非应用配置要求失败退出。

Windows x64 和 Linux x64 是首版支持目标。macOS、ARM64、无桌面环境和系统策略限制保留真实未验证状态。浏览器必须由用户环境提供，应用制品不包含浏览器。

不引入 Electron、Tauri、WebView2、WebKitGTK、内嵌 Chromium、远程调试端口、`--disable-web-security`、`--no-sandbox` 或新的专用窗口创建 C API。

## 约束与所有权

应用拥有 HTTP 路由、页面资源、状态管理和业务事务。Desktop 模块拥有浏览器进程描述、一次性会话状态、心跳、关闭宽限期和清理状态。HTTP Server 仍由现有网络 Runtime 拥有。异步完成必须回到同一 Runtime 事件循环，迟到完成不能重新访问已关闭的会话或临时资源。

临时 Profile、令牌和状态文件必须进入资源账本，并在正常关闭、浏览器启动失败、页面崩溃、Runtime 销毁和取消路径中释放。安装、升级和回滚事务的提交状态由事务状态机决定，窗口关闭只提供生命周期信号。

## 放弃的方案

嵌入浏览器内核会增加分发体积、平台依赖和更新责任。WebView2、WebKitGTK、Electron 和 Tauri 也会引入新的宿主接口和安全边界。系统原生窗口 API 无法同时满足 Windows、Linux 和单文件交付目标，因此暂不进入首版。

## 验收与回退

验收必须覆盖源码、QJB 和 APE，记录 Windows/Linux 双端实际启动结果。必须验证令牌、Host/Origin、非回环绑定、路径穿越、临时目录清理、页面刷新、窗口关闭、普通浏览器回退和 Headless 回退。

若 Desktop 实验发现现有 HTTP、进程、文件或资源计量原语不足，应先记录公共缺口和复现证据，再评估是否需要 Native 扩展。不得为单个示例增加专用 Native 快捷路径。

回退方式是使用现有 Browser、Headless 或 CLI 模式，或者保持 M4.5 的独立 Web Console，不改变历史发行制品和 SDK ABI 1。
