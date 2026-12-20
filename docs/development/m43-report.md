# M4.3 数据路径与应用可用性

2026-12-19，Windows x64 与 Ubuntu 22.04 x64 WSL2。仅本地开发，不构成独立物理主机、macOS、ARM64 或发行验收。

## 产品身份与改变

M4.2 集成 e1edc99e、受验源码 e73c25e3 的产品路径一致。历史开发 ZIP 的 SHA-256 为 `3bd3b9c795512723fe719e65e878948b64b5d2e7ae9c827882ba3e7d30c7411f`。本轮版本 0.3.0-dev，SDK ABI 1。Ubuntu 构建并供 Windows 消费。产品提交与后续的测试、文档合入提交分开记录。

- 6a7ee058 改变非 TLS 的持续读取粒度，移除 Fetch 两层 Promise 包装并复用完整 HTTP 片段。一次交付仍复制一次有效载荷。详见 [缓冲所有权](../adr/0018-network-buffer-lifetime.md)。
- fd30152d 再包含[显式 TLS 根集合](../adr/0019-application-tls-trust.md)，为本轮主要性能实验制品。CLI 和独立宿主比 M4.2 分别增加 3,419、1,557 字节。保持 QuickJS、Cosmopolitan、Mbed TLS 输入锁，未新增全局信任或关闭验证。
- 33e5d865 以 JS 内建提供 Request.clone 和 MessageEvent。7df3eb7a 进一步限制快照为物化请求体、限制回显服务端在写回执前接收的输入并修正实验矩阵。没有新增 C 接口。后续修复及其各自的受验身份见下文。

## 下载分层与可复查数据

[分层方法和 D0 至 D10 结果](m43-download.md)使用同字节原生探针、锁定 Node、M4.2 和 fd30152d。产物及原始日志位于主工作区 `out/m43` 下。代表性组合覆盖 1、16、64、256 MiB，服务端单次写入覆盖 4、8、16、32、64、128、256、1024 KiB，连接数 1、4、16、64。补充的 8、32、128 KiB 见 `chunks-{linux,win}`，仅测 1 MiB 单连接 D3、D6。大文件非全排列。D1 相对 D0 的 16 MiB 单次比值约 91.3% / 106.3%（Linux / Windows），其他批次也有超过 100% 的噪声，不能将单次比值当作达到持续目标的证据。原生传输实现未变。

同环境复跑 M4.1 四路 1 MiB 客户端，预热一次后计算三批总量除以总耗时。每次都校验完整文件，包含 SHA-256、独占创建、同步写、fsync 和关闭，回读在计时以外。WSL 使用 /mnt/d，与 Linux 原生文件系统的测量分开。数据见 `bulk/{base,kit}-{linux,win}`。

| 主机 | 层 | M4.2 | fd30152d | 同轮 Node | 与 Node 之比 |
|---|---|---:|---:|---:|---:|
| Windows | TCP | 171.54 | 232.98 | 536.97 | 43.4% |
| Windows | HTTP | 124.78 | 235.22 | 481.68 | 48.8% |
| Windows | Fetch | 89.57 | 131.37 | 274.05 | 47.9% |
| Windows | File | 70.54 | 78.73 | 140.08 | 56.2% |
| WSL | TCP | 216.10 | 285.46 | 725.52 | 39.3% |
| WSL | HTTP | 136.57 | 265.94 | 374.27 | 71.1% |
| WSL | Fetch | 91.15 | 149.53 | 351.60 | 42.5% |
| WSL | File | 26.72 | 48.34 | 58.46 | 82.7% |

独立诊断 `bulk/kit-Costs.log` 显示两端和 Node 都为每批 68 个块。Windows 逐批 SHA-256 中位数约 9.32 对 1.90 ms，写入约 1.98 对 1.82 ms，fsync 约 11.46 对 10.34 ms。WSL 写入约 23.0 对 26.4 ms。摘要、JS 调度和同步持久化都仍有影响，各层计时有重叠，不能直接相减分摊。16 MiB 单连接 D9 的候选达到 Node 的 97.4% / 94.2%（Windows / WSL）。256 MiB D6 两端旧版触发调度限额，新版在原限额内完成。Windows Node D10 的失败仍单列。

独立插桩对照 `base` 与 `post` 对应 e1edc99e 和 6a7ee058。用 scripts/m42/profile.py 构建，在两端用 scripts/m41/layers/run.py 各执行 `--layers tcp tls http fetch file --sizes 1048576 --counts 4 --repeats 3`。Linux 使用 `--scratch /var/tmp`。scripts/m43/counters.py 依次传入两份测试目录和两个插桩构建目录。数据见 `metrics-{base,post}-{linux,win}` 和 `confirmed-{linux,win}.csv`。全进程最后一个累计样本包括预热、启动和清理，不能与未插桩吞吐混用。

| File 16 个请求 | Windows 原 → 新 | Linux 原 → 新 |
|---|---:|---:|
| TCP recv | 1056 → 288 | 1072 → 288 |
| Socket 到 JS | 1104 → 336 | 1120 → 336 |
| Promise 分配 | 7550 → 1086 | 7662 → 1086 |
| 取出任务 | 7477 → 1013 | 7589 → 1013 |
| 接收复制字节 | 16778864 → 16778864 | 16778864 → 16778864 |
| GC 次数 | 20 → 20 | 20 → 20 |
| GC 累计毫秒 | 23.82 → 30.27 | 24.26 → 39.60 |

本批 GC 累计时间增长，不能宣称内存全面优化。TLS 保留记录粒度，D4 分块没有减少。HTTP 头部和 chunked 状态机、gzip 256 字节输入片段、微任务公平调度、SSE 行上限和 WebSocket 私有解掩码仍按原合同。没有引入按应用定制的 C 路径。

## 资源与容量

见 [真实 Runtime 配置对照](m43-capacity.md)。保持默认 64。256 可以作为独立配置继续验证，1024 以上需联合考虑监听器、原生句柄和注册预算。Windows 的 1021 是旧独立探针包含唤醒通道的观测，与 1024 扣除三个标准流的数量吻合，尚不足以断定 libc 或操作系统的硬上限。WSAPoll 解决等待成本，不能改变描述符分配。没有调整宿主限制。

每个 Runtime 独占连接、注册、事件监听器、JS 堆、写队列和批量读取区。HTTP Agent 池和 WebSocket 的排队上限在 JS 层，每个对象的排队字节不能再次加到原生总量。resourceUsage 的 TLS 数是 socket 子集，没有新增独立 HTTP/WS 全局计数。PSA 初始化和共享槽按进程单列。fd30152d 的 `audit-kit-{win,linux}` 覆盖 TCP/TLS 阶梯、取消和失败。配置 TLS 的原生计量为 37,311 / 37,310 字节，PSA 预热后 2,844 字节。不能用 RSS 除以连接数代替这些数字。


## 回归后的同条件测量

以下对照固定为修复关闭路径后的 29294538，开发 CLI 的 SHA-256 为 `41b38489f7935e95ac1229b5262011e92819b859a2914759a7a1eaa76be50c94`。最后的 MessageEvent getter 顺序修正另做功能验证。使用三次独立进程的中位数，16 MiB、服务端 64 KiB 写入、单连接。单位 MiB/s。两端各有 24 组 M4.2 和 24 组本轮 JS 结果通过。更早的单次与不同日期的数值不能并入中位数。原生 APE 对照仅执行 D0–D2。Node 只执行 D3–D10。系统差异和其他本地任务会影响短测。

| 层 | Win M4.2 | Win 29294538 | Win Node | Linux M4.2 | Linux 29294538 | Linux Node |
|---|---:|---:|---:|---:|---:|---:|
| D3 JS TCP | 308.38 | 716.43 | 525.70 | 540.39 | 1590.43 | 1382.89 |
| D4 JS TLS | 165.17 | 172.33 | 309.14 | 138.55 | 137.47 | 568.79 |
| D5 HTTP | 256.82 | 336.54 | 294.71 | 352.04 | 1516.51 | 748.52 |
| D6 Fetch | 220.81 | 252.10 | 373.31 | 286.65 | 1097.71 | 486.34 |
| D7 Fetch + SHA-256 | 146.51 | 267.54 | 329.00 | 176.06 | 331.05 | 383.26 |
| D8 Fetch + 文件 | 162.83 | 410.64 | 304.86 | 85.41 | 167.13 | 144.18 |
| D9 Fetch + SHA-256 + 文件 | 128.04 | 226.85 | 269.63 | 65.19 | 120.38 | 124.80 |
| D10 HTTPS + gzip + SHA-256 + 文件 | 185.29 | 187.41 | 3 次失败 | 73.06 | 72.82 | 86.81 |

D9 对照比值 Windows 84.1%，Linux 96.5%。四路小文件在同一修复版则为 100.62 / 185.27 和 70.42 / 97.52，即 54.3% 和 72.2%。没有普遍达到 70%。Windows D8 比 D6 更快也说明短测波动足以淹没部分层间差额。Windows Node 16 MiB D10 在 Parser.finish 断言失败，未计算比值。1 MiB 的探测成功不能替代这组结果。非匹配场景不推断加速。

| D9 观测 | Windows M4.2 → 29294538 | Linux M4.2 → 29294538 |
|---|---:|---:|
| 批次毫秒 | 124.96 → 70.53 | 245.42 → 132.91 |
| 进程 CPU 毫秒 | 234.38 → 171.88 | 242.62 → 172.50 |
| 驻留字节 | 19738624 → 19709952 | 12103680 → 12361728 |
| writeSync 调用 | 1024 → 257 | 1025 → 257 |
| Runtime 原生峰值字节 | 514079 → 575515 | 492785 → 554221 |
| 引擎峰值字节 | 8601668 → 8497963 | 8668036 → 8523139 |

原始目录 `download-tool-{linux,win}`，进程观测打开。另测 `native3-{linux,win}` D0/D1/D2，Windows 2513.91 / 2630.63 / 268.88，Linux 3780.86 / 3734.13 / 188.07。D1 相对 D0 为 104.6% / 98.8%，超过 100% 的观测不代表稳定胜过原生。当前默认 64 条的真实 CLI 稀疏回显 P50 为 0.289 / 0.119 ms，500 ms 空闲 CPU 均低于采样分辨率。参见 `capacity/tool-{win,linux}-64`。

M4.1 相同回环脚本、每轮四个连接、1 KiB、一次预热三次实测。M4.2 → 29294538 的 SSE、WS 和 HTTPS 复用吞吐分别为 Windows 0.60 → 0.60、0.62 → 0.65、0.42 → 0.44，Linux 0.67 → 0.64、0.74 → 0.71、0.13 → 0.14。各层包括建连。没有确定的普遍改善。原始记录 `protocol-{trial,tool}-{win,linux}` 中 trial 指 M4.2。复跑 scripts/m41/layers/run.py 使用 `--layers sse ws reuse --sizes 1024 --counts 4 --repeats 3`。

## 最终试用制品与短验收

本地分支 codex/m43-integration。产品为 `73fc0e7508e78662f0ff0d5f6d6a318db9223292`，计量脚本更新至 cb14bd62。集成了本地 m43-download、m43-capacity、m43-npm 和 m43-trust 各分支的工作。没有推送或合入 main。以下路径相对主工作区 out/m43。

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| qaplet-0.3.0-dev-73fc0e75.zip | 22266654 | `f989cd1d0aec7d5369a390a03e4b889be222dd5fd8a802e186750c1caf687deb` |
| trial/qaplet-one.com，包内 qaplet.com | 10746321 | `0d1859d1f9ffcdfdcccef6d545ebf3ede784ff3e0f6f6f1a2623514c1f675e25` |
| trial/qaplet.com，未内嵌宿主 | 7708839 | `289e013731bb850c9ec96c6a1cc26827f4887520e8dc9558d6a453f4dcb1d8f9` |
| trial/app-host.com | 7697558 | `321c2638bfbb08910bb43dd31423cf06b2d0f53ecd463e2028d0db34ec32b285` |

- Ubuntu 构建选项为 `--m4-provider --installer --check-builtins`。Windows 与 Linux 分别解包，核对清单覆盖的 70 个文件和 0.3.0-dev / ABI 1。在两个目录重建 local-service 和 m4-download，QJB 与独立 APE 均逐字节一致。TLS 1.3 回环下载 4,194,560 字节，QJB 与 APE 都校验了 SHA-256、SHA-512 和落盘原字节。见同名的 -win.log、-linux.log 和 v43_verify_bundle.py。开发制品不作再分发授权。
- 五个既有应用 Commander、connected-local、m4-download、Install Bootstrap、Onedir Bootstrap 均在两端完成源码、QJB 和独立 APE 运行。双端分别构建的十个文件相同，见 apps-trial.json 和 trial-parity 日志。Salt 3006.23 / 3008.6 只验证文件级安装、切换、回滚与健康状态。Windows 目录同步仍为 DIRECTORY_SYNC_ENOTSUP。Clack 向导在两端 QJB 和 APE 都验证了交互成功与 Esc 取消。静态服务、Clack 的四个文件也分别相同。
- [npm 兼容性](m43-npm.md)的最终记录在 npm/app73 及其两端输出。七组构建成功，三组运行通过。未通过的四组仍使整组返回 1。
- 两端运行套接字、TLS 信任和拒绝、Request 与 MessageEvent、WS/WSS 互操作、连续帧及关闭、并行 HTTPS 镜像与摘要异常。trial-pressure 两端各观察到 96 个 WS、96 个 SSE 消息，524288 字节以及八次拒绝。trial-bulk-pressure 在一个批量流和两个批量流并存时，原生增量均为 65536 字节。退役至只剩监听器时返回预热值，关闭后 socket 数为零。
- 最终制品也单独执行了一次 D9 三轮对照。两端同时测试，不能用来比较两台独立主机。16 MiB、64 KiB、单连接的 MiB/s 中位数，Windows M4.2 / 当前 / Node 为 128.13 / 225.69 / 266.97，Linux 为 64.62 / 106.15 / 113.56。相对 Node 是 **84.5% 和 93.5%**。见 trial-d9-{win,linux}/summary.json。默认 64 连接末端回显的 P50 为 0.2863 / 0.2811 ms，P95 为 0.4025 / 0.3723 ms。各约半秒空闲 CPU 低于计量分辨率。见 capacity/trial-{win,linux}-64。


## 手动复验

以下路径假定在本次集成检出根目录运行且工具已在 Ubuntu 构建。Windows 使用同一个 qaplet-one.com，命令中的 bash 换为直接调用，python3 换为 python。不允许复用已有输出目录。完整回环脚本需要 Python 3.10+、本地 OpenSSL 和已锁定的原件。

```bash
R=/mnt/d/Workspace/dairn/qaplet
L=$R/out/m43
K=$L/trial/qaplet-one.com
bash "$K" --version
bash "$K" run --compat=node examples/local-service/main.mjs
bash "$K" pack examples/local-service -o site.qjb
bash "$K" compile site.qjb -o site.com
bash site.com
bash site.com --serve
python3 -B scripts/m4_client_test.py "$K"
python3 -B scripts/m43_trust_test.py "$K"
python3 -B scripts/m43_echo.py "$K"
bash "$K" --timeout-ms 14000 run --compat=node scripts/m43/scratch.mjs
bash "$K" --timeout-ms 14000 run --compat=node scripts/m42/pressure.mjs
python3 -B scripts/m43/capacity/run.py "$K" 64 "$L/repeat-64"
python3 -B scripts/m43/download/bench.py --process-cost --cache "$R/.cache" \
  --native "$L/download/bin2/download.com" --tool "current=$K" \
  --tool "m42=$L/../m42/trial/qaplet-one.com" --case 16:64:1 --repeats 3 \
  --layers D3 D4 D5 D6 D7 D8 D9 D10 --out "$L/repeat-download"
```

静态示例只提供固定页面和 /api/status。默认启动四个本地客户端自检，--serve 输出监听地址后开放 30 秒。现有 examples/connected-local.mjs 提供 SSE 和 WS Echo。scripts/m42/apps/run.py 覆盖 HTTPS 并行镜像、错误摘要和本地目录服务。examples/m4-download 提供 HTTPS 下载和两种流式摘要。

计时分两类。elapsed 是传输批次 wall time，processMs 和 CPU 包括进程启动与结束。Windows 使用 GetProcessTimes 和 PeakWorkingSetSize，进程读写操作包括非文件 I/O。Linux 的 wait4 最大常驻集可能继承 Python 父进程在 exec 前的水位，保留原数但不用于比较。用每 5 ms 采样的 /proc 进程状态 VmHWM 近似程序峰值，错过的短进程记为空。WSL 读取已退出子进程的 io 计数曾被拒绝，不据此推算 syscall。writeSyncCalls 为应用调用次数，recv/send 和分配数据见独立插桩，未声称全进程精确系统调用数。Qaplet 的资源快照在计时后读取，峰值包含初始化，当前值不作为最终释放证明。


## 生命周期与审查记录

基于 Git 固定点建立隔离双轴审查包。Y1、Y2、Y3 分别覆盖截至 fef05d6d、417f2af0、928b5559 的全量差异，Y4 仅复查 928b5559 到 dc6d632d 的修复差异。Y4 两轴均无阻断，提出选项校验次序、计数范围和脚本身份三项修订。73fc0e75 和 cb14bd62 完成修订。Y5 对 dc6d632d 至 cb14bd62 的增量静态复审中，Standards 和 Spec 均为 PASS。结论仅覆盖所审差异，功能结果以独立运行记录为准。原始意见见 review-outcomes.json。

- 33e5d865：支持克隆物化 Request 后，审查发现已收到 EOF、随后取消的响应不可当作可安全复制的请求源。7df3eb7a 限制入站 BodyStream 快照。facecad1 补齐原始 ArrayBuffer 的 CA 快照。clone-event.mjs 同时验证 getter、EventTarget、独立偏移视图、重复消费和取消。
- 33e5d865：旧服务端十个连续大帧后连接被重置。7df3eb7a 在写回执之前暂停服务端读取，十帧通过，追加 2,049 个短帧则失败。facecad1 同时暂停当前块的解析，在回执后处理保留尾部。若末尾还有 Close，因传输层未恢复读取，无法在正常路径看到 EOF。29294538 修复并将 Close 与短消息放在同一次发送中，要求服务端正常关闭。失败日志为 dev-echo、final-burst、ready-echo 各自的两端文件。
- 初版 scratch 实验中本机回环发端也按 16 KiB 交付，未实际覆盖升级路径。改用暂停接收的慢客户端，确保观察到超过 16 KiB 的单次读取。共享 65,536 字节，仅在最后一条批量流退出后释放。测试按实际交付条件拒绝不足的批量样本。
- 下载与 npm 等待已接入的回环服务处理结束，等待 writer 关闭后才核对错误。对照校验按请求的层数、批次、预热、CLI 摘要和插桩处理回读。observed-profiles.json 绑定本次已观察到的两个本地构建记录，按提交分别列出 CLI 和 instrumented.json 的 SHA-256。这是本地回读记录，无法证明第三方构建来源。复编新制品应单独核定摘要。旧记录未被覆盖。
- 失败对照、未达标值和未运行项目不签发通过。仅按变更范围执行，未执行自动长测。

## v0.3.0-alpha.1 准备差距

1. 保持 Network + Installer 开发配置与普通 SDK 分离。冻结前确认目标平台、依赖声明、可信根部署说明、第三方材料及版本号，再做适用的资格和离线验证。无发布授权。
2. 普通 TCP 批量接收、Fetch Promise 和 WS 反压获得实测。尚未单独优化 HTTP 头逐字符扫描、chunked 状态机、keep-alive 池、SSE 行解析和 gzip 切片，未证明所有工作负载提速。小文件与 TLS 成本、GC 波动需进一步归因。
3. 独立 256 及以上配置仍为 M4.2 源码上的真实 CLI 实验。未将默认配置升至 256。尚无跨所有者同时争用时的 SDK 实测、低内存强制回退注入、强制 GC 或每个迟到完成路径的独立故障注入。不能将零 JS 队列深度当作全部线程或 OS 资源已退役。Windows 1021 附近的瓶颈归属保留为未定。
4. 七个 npm 项目按具体探针承诺，四个未通过的项目不列入支持范围。保留既有 Commander 和 Clack。Onedir 仅做文件级健康检查。未引入完整 Node 网络兼容、系统 CA 或 IOCP 产品后端。
