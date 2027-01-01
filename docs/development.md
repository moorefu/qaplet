# 开发与验证入口

## 新功能从这里开始

在 **Ubuntu** 仓库根目录构建制品和 SDK。其他平台核对并消费同一供件。先确认 [环境与权限](development/environment.md) 和[锁定输入](development/input-lock.md)，普通构建不传候选授权。合同测试需要 PATH 上的 Node，可用[固定 Node Oracle](development/node-oracle.md)。

```sh
python3 scripts/dev.py context --report out/context.json
python3 scripts/dev.py build-ape
make test-engine
python3 scripts/dev.py check
```

第二行构建 Hello/eval 探针。第三行按改动替换。提交前的 `check` 先预检，再运行 `make check`（CI 合同、普通回归和真实系统 C bootstrap）。`--plan` 只列命令。完整 Core 结论另需[证据回读](development/evidence.md#boot-09--完整-core-evidence-consumer)。

| 改动 | 先跑哪项 |
| --- | --- |
| 引擎、事件循环、工作线程 | `make test-engine`、`make test-loop`、`make test-work` |
| 进程或终端 | `make test-process` 或 `make test-tty` |
| CI 选择、打包、发行 | `make check-planner`、`make check-package`、`make check-release` |
| 单个合同文件 | `python3 -m unittest discover -s tests/contracts -p 'test_ci_docs.py'`，替换文件名即可 |

先复用已有测试族、执行器和回读。提供夹具、预期输出或副作用，以及能让错误实现失败的断言。纯 JS 语义集中在 Linux x64。系统调用、路径、信号、终端按 OS 加断言，独立验证启动、退出和清理。指令集、ABI 用受影响的原生目标，页大小另加 [Guest](adr/0020-arm64-page-variant.md)。真实应用与冻结发行物分别验收，后者还要验证来源、完整性和拒绝错误输入。

只有新增独立验证职责才扩展[合同目录](../scripts/catalog/contracts.json)及适用的[策略](../scripts/catalog/policies.json)，同时检查选中和未选中计划。普通功能沿用 [CI](development/ci.md)，不扩展历史调度。提交前按影响补验，按[双轴审查要求](agents/review.md)准备材料。

## 当前构建与缓存约定

`context` 记录宿主、检出与 Git 主工作区。可复用输入与构建缓存放主工作区物理 `.cache/`，linked worktree 由开发入口传参。报告和制品进 `out/`，`toolchains/evidence/` 保持忽略。临时目录与缓存分开。

| 任务 | 从仓库根目录执行 |
| --- | --- |
| 预检或快速反馈 | `python3 scripts/dev.py preflight --report out/preflight.json` 或 `make check-fast` |
| 固定提交构建 [SDK](development/sdk.md) | `python3 scripts/dev.py build-sdk --source-ref FULL_SHA --output-dir out/sdk-NAME` |
| DrvFS 权限问题 | `python3 scripts/dev.py check --native-fs --temp-root /tmp --output-dir out/check-NAME`，仅开发快照 |
| 断网双构建 | `sudo python3 scripts/dev.py offline`，先核验权限与命名空间 |
| 严格证据回归 | `python3 scripts/check_evidence.py --config FILE --report out/evidence.json`，提供全部所需原件 |

<a id="env-01-环境验收与目录"></a>
<a id="boot-09--完整-core-evidence-consumer"></a>

[ENV-01](development/environment.md#env-01-环境验收与目录) · [启动与 I/O 探针](development/probes.md) · [BOOT-09](development/evidence.md#boot-09--完整-core-evidence-consumer) · [证据保存与迁移](development/evidence.md#证据保存与路径派生)

## 内嵌标准库开发

从[架构](architecture.md)和[原生边界](../AGENTS.md)确认复用方案。生成、加载与行为变更分开提交。验证真实 QuickJS、脱离源码的单文件和包外 SDK。分别查询默认及可选配置的能力，保持 ABI 1。

维护文档时只在权威来源更新规则，其他入口链接到具体章节。保留历史结论的日期、提交和适用范围。改标题前查入链，改示例同步双语指南并跑对应合同。
