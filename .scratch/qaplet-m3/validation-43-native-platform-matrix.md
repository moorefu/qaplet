# M3 #43 五原生矩阵实施进展

2026-11-29，#43 保持 `in_progress`。本地 Linux x64 WSL2 与 Windows x64 消费 Ubuntu 固定供应。未取得 macOS x64、macOS ARM64、Linux ARM64 原生宿主。#45 的实际 64 KiB 完整系统及 #46 的长测有独立门槛。

| 选择 | 身份 |
| --- | --- |
| 产品源 | `e559ef433e78275b27721786c6f25191239d3f6b` |
| SDK 配方 | `54658bc72ced0b44a0125c9a69a3614170cfbbf697ce86ebe89f661a57219746` |
| SDK 身份 | `381194f2e381d16c7720afbca6817451fb175e2ede94948562ba08c57b35bbbd` |
| [#42 handoff](../../out/qaplet-m3/42-relocated-c-e559ef4/handoff.json) | SHA-256 `3508f82a089dc674586a5b30084b1f53035b0c229d11a80ea37e20c3399afc5c` |
| [同一 Ubuntu Host 供应](../../out/qaplet-m3/46-endurance-dev-build-2/report.json) | Host APE `a45b8b10e650f99880e9380eceea0a3d5bf11797db98117f41548afd2f22b061` |
| [固定 Node 签名取得](../../out/qaplet-m3/01-node-oracle-retained/acquire-pinned-signature.json) | v24.21.0、`--require-module --no-addons --unhandled-rejections=throw`、目标宿主独立读取 |
| [本地严格重放](../../out/qaplet-m3/43-local-cycles-e559/evaluation-current.json) | `incomplete`，SHA-256 `eeb5fed002b6a130b5b8ad04e19e0c222d1473222b64466553f33e2d6af9ce72` |

## 生命周期与混合资源

| 实际目标 | 生命周期 | 混合 | 证据 |
| --- | ---: | ---: | --- |
| Linux x64，WSL2 kernel 6.6.87.2，4 KiB | 1,000 / 111.684 秒 | 100 / 11.543 秒 | [生命周期](../../out/qaplet-m3/43-local-cycles-e559/linux-x64-lifecycle/report.json)、[混合](../../out/qaplet-m3/43-local-cycles-e559/linux-x64-mixed/report.json) |
| Windows x64，kernel 10.0.22000，4 KiB | 1,000 / 204.578 秒 | 100 / 26.685 秒 | [生命周期](../../out/qaplet-m3/43-local-cycles-e559/nt-x64-lifecycle/report.json)、[混合](../../out/qaplet-m3/43-local-cycles-e559/nt-x64-mixed/report.json) |
| macOS x64 | not_run | not_run | 无对应原生宿主与原件 |
| macOS ARM64 | not_run | not_run | 无对应原生宿主与原件 |
| Linux ARM64 | not_run | not_run | 无对应原生宿主与原件 |

四个进程使用同一包外 C Host 和 JS fixture。每个进程执行三次独立预热，冻结 Linux FD 及线程或 Windows HANDLE 及线程基线。实测循环另行计数。每组 100 次混合用例含 34 次 load、33 次 cancel、33 次 error，计数要求真实创建、Node 入口、结束、close、quiescence、destroy 和 Host 正常退出。每份 `verified.json` 对照进度、公开屏障、资源、进程采样、原始标准流和输出文件。固定 observer 来自 `67740cf:scripts/sdk_node_endurance.py`，保留文件的 Git blob 为 `1be0925ab071fcfc77db4b8e3d34f1298c831948`。Windows 初始 sandbox 进程未产生完整可重放原件。表内采用实际产生四套完整原件的运行。

## 当前公开合同

| 目标 | 已重放通过 | 已重放差异 | 必需且未计分 |
| --- | ---: | ---: | ---: |
| Linux x64 | 84 | 3 | 346 |
| Windows x64 | 83 | 3 | 348 |
| macOS x64 | 0 | 0 | 425 |
| macOS ARM64 | 0 | 0 | 425 |
| Linux ARM64 | 0 | 0 | 428 |

这些计数是已映射的 case ID。包含全部子 case 的聚合路由使用原始 catalog。输入中未建立 reader 的专用路由仍保留缺项。已声明 unsupported 的负向验收保持其声明范围。

| Case | 实际观察 |
| --- | --- |
| `07-warning-removal` | 两端产品在固定 Node 保持 stderr 为空时都输出一条警告。独立因果 fixture 显示超额监听入队前移除默认 printer 时两端无 stderr。入队后、事件派发前移除时，两端仍各交付一次警告，只有 Qaplet 写入 stderr。源码中的第一笔警告写入在 `queue_text` 预提交，`qaplet_pump_ready` 可在默认 printer 获准前驱动 I/O。保留为待修产品差异。[Linux 原件](../../out/qaplet-m3/43-local-cycles-e559/warning-removal-order-linux-x64.json)、[Windows 原件](../../out/qaplet-m3/43-local-cycles-e559/warning-removal-order-win-x64.json) |
| `29-guest-promise-constructor-and-file-close` | Linux 的 `result.json` 与固定 Node 不同。差异已登记，保留为 mismatch。[登记](29-promise-hooks-evidence.json)、[重放原件](../../out/qaplet-m3/43-local-cycles-e559/oracle-linux-x64-absolute/node-oracle-fs-stream-promise-hooks-suite.json) |
| `31-console-pipe-pressure` | Windows 固定 Node 在慢输出管道内因 `Console callback ordering` 退出 1。保留既有差异。[历史记录](validation-31-36-merge.md)、[重放原件](../../out/qaplet-m3/43-local-cycles-e559/oracle-win-x64-absolute/node-oracle-util-console-suite.json) |
| `14-cjs-nul-boundary` | 两端保留既有 `observation.json` 差异。Oracle 有完整的带 NUL 属性，Qaplet 无该属性。报告同时保留 default 与独立 prefix 观察。[Linux 原件](../../out/qaplet-m3/43-local-cycles-e559/oracle-linux-x64-absolute/node-oracle-interop-nul-boundary-suite.json)、[Windows 原件](../../out/qaplet-m3/43-local-cycles-e559/oracle-win-x64-absolute/node-oracle-interop-nul-boundary-suite.json) |
| `07-identity`、`07-argv` | 原 07 identity fixture 保留并继续报告旧断言差异。当前 fixture 验证后来声明的 exit 和标准流及 process/OS/版本身份，两端通过。带空格、引号、尾反斜杠和 Unicode 的 argv 在两端以显式 `--` 分隔产品选项后通过。 |

专用公开路由另有 28 个 Linux 与 25 个 Windows spawn/execFile 场景通过。报告由既有 `node_child_process_acceptance.py` 保留固定供应、实际子程序、原始场景和 Oracle。Linux 的真实借用 pipe 额外记录 flags 读回。原件在本票证据目录内的 `{linux-x64,win-x64}-child-*`。尚未实现这些专用报告的矩阵适配器。

Linux 真实 PTY 各自通过产品 raw、resize、Unicode、stream-close 和 readline 检查，固定 Node 的 Unicode、stream-close 和 readline fixture 保留差异。Linux 的九个真实 POSIX signal 场景两边通过。Windows 直接 ConPTY 启动未为两程序提供适用的标准 Console 句柄。重新使用 #32 的已验 `launch-v3.com` 后，Windows 产品通过 raw、resize、逐字节 Unicode，读回 input/output/error mode 和两种代码页。stream-close 正常退出并完整恢复，原始屏幕的 marker 被 OSC 展示序列拆开。readline 两边退出 1。独立 Windows 私有 Console 的八条实际信号产品路径通过，Oracle 的 `default-raw` 保留失败。原件在 `tty-linux-x64`、`tty-win-x64`、`tty-win-x64-console-handles` 及 `signals-win-x64`。这些专用观察尚未接入严格矩阵评分。

原 #42 已有同供件的外部 C 应用、Commander、Clack 和 Buffer 独立消费记录。其精确范围以 [#42 handoff](../../out/qaplet-m3/42-relocated-c-e559ef4/handoff.json) 和 [应用原件索引](../../out/qaplet-m3/42-relocated-apps-e559ef4/independent-index.json) 为准。

## 重放

```powershell
$env:PYTHONPATH=(Resolve-Path '.cache/worktrees/qaplet-m3-46/scripts').Path
$evidence=(Resolve-Path 'out/qaplet-m3/43-local-cycles-e559').Path
python scripts/m3_native_matrix.py catalog --report "$evidence/catalog-replay.json"
python scripts/m3_native_matrix.py evaluate --selection "$evidence/selection-current.json" --report "$evidence/evaluation-replay.json" --endurance-driver "$evidence/sdk_node_endurance.py" --path-map /mnt/c=C:/ --path-map /mnt/d=D:/
```

命令从集成根目录执行。报告使用新名称，原件不被覆盖。当前严格重放退出 1，保留三原生缺项及两本地必需合同差异。原件选择引用 #43 工作树采集时实际使用的脚本和 fixture 文件。未来迁移需要以相同摘要的文件显式映射。现有 Oracle 监督器依赖 Linux `/proc` 做 POSIX 进程组退休观察，Darwin 的原生识别、监督与资源采样仍需专用路由。
