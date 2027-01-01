# 从应用入口到 Runtime

[Qaplet Core 与应用](adr/0001-core-app-boundary.md)分别交付。以主包的 `pulse` 为例，源码、外置 QJB 和独立应用最终都由 Runtime 执行。术语见[词汇表](../GLOSSARY.md)。

## 应用如何加载

1. [CLI](../src/cli.c) 选择源码或包。包路径由 [`qjb_app_open`](../src/qjb_app.c) 打开、挂载并校验，`qjb_app_bind` 把模块和资源读取接到实例。`qaplet_run_entry` 启动入口。[模块解析](../src/modules.c)遵守[固定身份](adr/0006-m1-frozen-module-identity.md)和 [Node 缓存边界](adr/0009-node-module-cache-boundaries.md)。
2. Node 兼容模式[按实例启用](adr/0008-node-mode-and-host-process-boundary.md)，[一次启动一个应用](adr/0010-node-application-and-active-execution.md)。[能力矩阵](../compat/matrix.json)按[声明规则](adr/0012-node-capability-source-and-api-shape.md)区分注册与支持范围，实际执行看目标机回执。
3. 以 `node:crypto` 为例，[清单](../src/builtins.json)声明 JS 源、依赖和私有操作，[生成器](../scripts/embed_builtins.py)嵌入源码，[工厂](../src/builtin_factory.h)注入服务。[公开 JS](../src/node_crypto.js)组织参数和错误。应用拿不到私有绑定。权限、限额与销毁由原生层执行，闭包不提供沙箱。新增操作先按 [ADR 0014](adr/0014-embedded-builtins.md#新增原生操作评审模板)评审。

## 谁拥有资源

[Runtime](../src/runtime.c) 的创建线程拥有主 Context 和 QuickJS 值。[驱动循环](../src/loop.c)调用[就绪处理](../src/execution.c)，按预算推进任务、定时器和 I/O。工作线程交回完成消息，由所有者交付。遵守[协作期限](adr/0007-m1-cooperative-resource-failure.md)、[单所有者等待](adr/0017-network-owner-waits.md)和[缓冲借用期](adr/0018-network-buffer-lifetime.md)。

[宿主](../include/qaplet.h)投递事件成功只表示已接收。停止请求不可撤销。区分[应用退出](adr/0011-node-exit-and-managed-resources.md)、托管端点关闭、工作交付、执行者退出和原生资源回收。按[生命周期合同](adr/0005-m1-runtime-lifetime-boundary.md)由所有者关闭。销毁前确保句柄已关闭、生产者已撤下且没有在途调用。CLI 在成功清理实例后再释放包。

## 如何分发

[构建脚本](../scripts/qjb_preview.py)先链接匹配的应用宿主并生成模板。运行 `compile` 时组合模板和应用，默认单文件，更新宿主要重新编译应用。区分[资源布局](adr/0024-large-resource-windows.md)、[启动方式](adr/0025-application-modes.md)和[编译器配置](adr/0026-composable-application-compiler.md)。这些设计记录保留各自的候选范围。按[产品版本决策](adr/0027-product-version.md)分别核对 [VERSION](../VERSION)、[QJB v1](specifications/qjb-v1.md) 与 [Embed SDK ABI 1](../examples/SDK-README.md)。

## 按问题查 ADR

[全部决策](adr/)中有重号，引用时带标题或文件名。核对文首的状态和适用阶段。

- 验证深度看 [0015 验证范围](adr/0015-ci-verification-scope.md)，计划字段看 [0015 语义模型](adr/0015-semantic-verification-model.md)，执行器看 [0016 迁移](adr/0016-batch2-real-lane-runner.md)。[0020](adr/0020-arm64-page-variant.md) 区分页大小与原生平台。
- 网络从 [0016 Reactor](adr/0016-network-reactor.md) 查到 [TLS 信任根](adr/0019-application-tls-trust.md)、[Node 兼容](adr/0021-network-compatibility.md)和 [URL 预算](adr/0022-url-parse-resource-contract.md)。桌面应用另看[浏览器会话](adr/0023-desktop-app-mode.md)与[共享适配器](../examples/desktop-shared/README.md)。
- 构建与晋级看[固定输入](adr/0002-pinned-build-inputs.md)、[平台基线](adr/0004-v15-platform-baseline.md)和 [Cosmopolitan 候选](adr/0013-cosmocc-release-candidates.md)。
