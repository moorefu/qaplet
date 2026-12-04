# 21 普通异常与拒绝事件本地验收

普通供应固定至 `0d41fb00877d459538702d40ada6078955edbb99`。Ubuntu 独立 checkout 在供应前后逐文件核对，使用既有 SDK 命令和主工作区缓存。Windows 消费相同字节，由既有 Job supervisor 以 CREATE_NO_WINDOW 和实际 regular-file stdin/stdout/stderr 启动。Ubuntu 使用原锁定 x86_64 APE loader。两宿主的产品、Oracle 与 C 测试进程均完成并回收。本文档提交只补充验收记录。

| 身份 | SHA-256 或完整 ID |
| --- | --- |
| v3 pinned input ID | `674ce83b3d77e2731b70e025edfbbe3e8a63f9dc5e943804dc59e1840213498d` |
| v3 pinned lock SHA-256 | `89e19eb8e8ddf91187f613aa67556f0e77182f4d390e5049171dd6de5361924c` |
| SDK recipe | `18e927669cfad9820e9f85d5dec9d3fab5513889345c9566000e7b27bc0dfe77` |
| SDK | `0f51bac2cc57133275f7e0cd9f35951a9288e14d8fead321182f1a26b7ad6163` |
| SDK ZIP | `09dcfc876fc052acc2414b00247be8830b7e791b0f0694ca1211e88f3487914d` |
| CLI APE | `5b189ebc37edbbce8ecca58c8048fd7ab53dfb3e923fc81684ef0c4866ec5c32` |
| 本票原始证据索引 | `4cd915f027d37714d0d7a12232299e8df546e847b5e1e0cba57a8aa7da56fbcb` |

工作树为 `.cache/worktrees/qaplet-m3-21`。证据索引位于该工作树 `out/qaplet-m3/21-validation-evidence-index.json`，对应普通供应 `out/qaplet-m3/21-sdk-ordinary-0d41fb0-fixed/`。报告记录每个命令、原始日志、输入、fixture 和清理观测。没有 npm 输入。

| 宿主 | 固定 Node 对照 | 产品负测 | 包外纯 C | 独立 link 故障 | 邻票回归 |
| --- | --- | --- | --- | --- | --- |
| Ubuntu WSL x86_64，4 KiB | 原件衍生 32/32，仓库独立 2/2 | 6/6 | 8/8 | 3/3 | 16 票 13/13，19 票 28/28，20 票 12/12 |
| Windows x86_64 | 原件衍生 32/32，仓库独立 2/2 | 6/6 | 8/8 | 3/3 | 16 票 13/13，19 票 28/28，20 票 12/12 |

旧普通供应 `38cbadd7acb32c042a8d748327e1e18a3e83cb69` 在两个宿主对仓库 `root-handled.cjs` 均退出 1，报告 `original-marker`，事件文件为空。固定 Node 同一 fixture 记录原始 TypeError 与 code、monitor 在 uncaught 前、最终 exit 0。两宿主在更改产品前取得该红线。Node v24.21.0 使用 `--require-module --no-addons --unhandled-rejections=throw`，四项可改变 Oracle 的环境变量清除。

32 个对照沿用原固定探索的每种格式 16 组和同宿主入口轨迹。原始探索文件、摘要和 Node stdout/OS 结果保持独立。对照先将日志 transport 改为双方支持的 `appendFileSync` 和实际隔离文件，再用 CJS require 或 ESM import 加载同一 `node:fs`，去掉仅记录 provider 身份的首行。每个对照的两个 provider 接收同一 fixture 字节，保留原始及改写后摘要。重跑固定 Node 首先重现旧 trace 和退出码，再用同一标准核对 Qaplet。另一仓库 fixture 验证真实不存在文件的 class、code、errno、syscall、path，分别走同步和回调异常，并以真实 `timers/promises` AbortError 核对返回 Promise、拒绝通道、cause 与 Promise 身份。

包外 C 直接从封存 SDK ZIP 校验并提取头文件及两架构静态库，构建独立 Host。验证零容量、短缓冲、UTF-8 边界、NUL、1023 字节截断、原始长度和 flags。以真实 Error getter 和 Proxy 验证安全诊断未运行用户代码。以单 job 驱动验证 late-handler 顺序及身份，以有限 dispatch 和公开 engine heap 约束核对首因。C 同时通过 ordinary exception、stop、close 各应用结果及重复 close、引擎零持有、quiesce 和 destroy 的测试。

独立 link 故障通过真实返回 NULL 的 engine malloc 和 SDK calloc 在 monitor 中变为 Core FAILED，将首次记录的核心原因保持为终止首因，并跳过后续监听器。独立时钟 probe 在 Promise 拒绝候选未交付时返回 EIO，验证 SDK 原生 errno 域、原值和不可被后续 stop 或 close 改写的首因。故障测试与真实 OS 文件错误分别留证。

在隔离工作树晋级时只改 v3 `lock_state`，保留原 selected 及 a554360 的三份旧组合元数据原件。独立引擎 probe 以同一 QuickJS header 和受控 SDK archive 覆盖 FIFO、切点、跨 context、实际 Promise 身份、迟加处理一次和引用退役。受控供应 `30e2e3d199605c889c226736bd9e29a936baeafb` 两宿主曾各 28/32，四个失败来自 facade 只查已物化 stack，错误替换了真正的 TypeError。最终 C 边界先查引擎 Error brand，随后仅直接检查 ordinary own stack shape，避免 Proxy trap。旧受控结果单独保留。

Ubuntu 通过生成物核对及 12 项 capability 合同。两宿主实际的 capability JSON 与同一 matrix 定义一致。Domain、capture callback 和四种其他 rejection 模式的负测只证明拒绝或缺失。能力保持 partial，声明沿用已支持的 EventEmitter 类型与公开 Qaplet ABI。macOS、FreeBSD、ARM64 实际运行、64 KiB guest 和长期 soak 待后续门禁。
