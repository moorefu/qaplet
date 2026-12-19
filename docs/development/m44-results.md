# M4.4 生态兼容实测与未满足项

开发分支 codex/m44-node-compat。受验源码 `9da1fa480af4d55f38a9dcb76d2dfcf5219a7e7e`。继承 661db632，与 Connected Preview 隔离。版本 0.3.0-dev、SDK ABI 1。本轮所有原始记录相对主工作区 out/m44。测试均本地进行。

## 范围与实现

- E0 自动扫描见[复现方法与 M4.3 基线](m44-matrix.md)。选择固定的 Node 24.21.0 作为参照，遍历实际可探测的导出、依赖闭包、解析模式、条件导出、原生可选项和动态请求。相同属性类型不保证行为一致。用已缓存的锁定归档离线核对，未因本轮重复联网拉包。
- E1 在可选 Network 的内嵌 JS 工厂中增加部分可调用 assert、strict、querystring、console、util.deprecate、Buffer.compare。复用已有 events、timers/promises 等。尚缺 string_decoder 和 diagnostics_channel。同步 randomBytes 只接受 0 到 4096 字节，使用现有 PSA 熵源。
- E2/E3 沿用 Duplex、可写队列和既有 zlib。只保留一个可读需求闸门。逐次推进 gzip、zlib 与裸 DEFLATE，明确支持 Z_SYNC_FLUSH。取消时先退役底层资源，交付顺序由原内部检查点管理。见 [ADR 0020](../adr/0020-network-compatibility.md)。未引入新依赖。无完整 stream/web、Brotli、自动格式检测或 WebSocket 扩展协商。
- E4 HTTP 方法列表按当前实现公开。TCP、TLS 和 DNS 沿用既有 Network 语义及显式 CA。没有改动 Reactor、证书校验、默认连接上限和 SDK。尚无通用 Node HTTP 101 套接字交接或 HTTP/2。
- E6 [Hono 服务](../../examples/m44-service/README.md)采用应用内通用适配器。默认只监听 127.0.0.1，30 秒后停止接受新请求。静态页随包携带，POST 请求体上限 64 KiB。SSE 通过响应对象关联生产者，按背压写出，不声称支持任意用户创建的 Web Stream。控制请求只用于显式测试模式。
- E8 诊断保留原始错误、文件行、导入方式、候选缺口和排查提示。开发期继续将扫描器留在仓库。文件级推断将嵌套绑定、require 直接改写等保守记为 unknown。没有完整作用域、全局对象属性改写、别名流或运行时分派跟踪。当前 CLI 仍可能只报告 UNSUPPORTED。离线派生 field_results.py 按图给出最短导入线索，实际调用栈优先。

## E5 行为矩阵

九组均完成冻结输入的离线构建、inspect、verify 及独立 APE 生成。程序成功口径为下列选定行为，不代表整个包 API。七组主探针在 Linux 构建同一供件，Windows 消费，Commander 和 Clack 另验两端构建字节。Node 参照均成功。每个运行结果独立记录，未将首个异常之后的阶段推定为成功。

| 包 | 实测结果 | 距离可用还缺什么 |
|---|---|---|
| Hono 4.10.8 | 进程内路由通过，另增真实 HTTP 服务器 | 适配器限回环，测试含两帧 SSE 和请求排空 |
| Ky 1.10.0 | 关闭重试的 GET 通过 | 未覆盖全量重试、上传 |
| eventsource 3.0.7 | 收四条 SSE 后关闭 | 未承诺所有重连策略 |
| Commander 15.0.0 | 解析参数并把输入文件转大写 | 仅该文件转换场景 |
| @clack/prompts 1.8.1 | 确认写配置、Escape 取消 | 导入探针和真实终端分别计数 |
| ws 8.18.3 | 初始化越过 zlib 和随机数，HTTP Upgrade 失败 | 需要连接所有权移交、头后余帧和退役合同，现有全局 WebSocket 并非 ws |
| Express 5.1.0 | 越过 deprecate 和 METHODS，初始化失败 | depd/index.js 第 268 行依赖 V8 CallSite.getFileName 等，未开始服务 |
| Axios 1.13.2 | 加载失败 | zlib 可导入，http2 仍为静态导入线索，不能由无帧异常断言唯一根因 |
| Undici 7.16.0 | 越过 assert，初始化失败 | core/util.js 第 15 行读取 process.versions.node，保留真实运行时身份 |

完整样例计数仍为 5/9，较 M4.3 新增 0 个。Hono 过去只测进程内请求，本次验证 Windows 和 Linux 各三种运行方式，每种 14 个 HTTP 结果及关闭。详见 eco8-hono-{linux,win}/report.json。关闭顺序为停止监听、事件响应 finish、close，客户端另查两帧和 HTTP EOF。负例保留错误退出码及日志。eco8-matrix/compatibility.json 和同名 Markdown 是源码扫描，eco8-applications.json 是本轮双端试验的汇总。Blob 的潜在覆盖为 4 个项目，FormData、ReadableStream、net.isIP、Brotli 解码至少各有 3 个静态引用项目。受条件分支和已通过项目影响，这些数字不能相加或作为提升承诺。

## E7 Windows 小文件归因

同机脚本 scripts/m41/layers/run.py，四路 1 MiB，预热后 3 批。以下比较 M4.3 与冻结候选，不归因到 M4.4 新增代码。原始记录 perf-{baseline,candidate}、reuse-{baseline,candidate}、file-costs 下的 raw.jsonl 和 summary.json。

| 场景 | M4.3 MiB/s | Alpha 候选 MiB/s | 同轮 Node MiB/s |
|---|---:|---:|---:|
| HTTP 文件 | 102.153 | 100.686 | 188.252 |
| HTTPS 文件 | 65.617 | 66.690 | 152.167 |

候选分别约为 Node 的 53.5% 和 43.8%。另测 4 路 1 KiB，HTTPS 新连和复用分别为 0.238 和 0.434 MiB/s，Node 0.644 和 1.188。复用案例每条连接请求两次，不能将差值全部归于 TLS 握手。下载分解中两端均为 68 块。摘要、写入和同步中位开销 Qaplet 分别约 8.94、1.56、9.24 ms，Node 1.84、1.42、9.36 ms。优先继续分析摘要和传递成本。此前 M4.3 跟踪有 Promise 和 GC 样本，本次未为新工具重建插桩版，不能推出本次 GC 或调度收益。未自动恢复长测。

## 试用包、回归与复审

本地 qaplet-m44-9da1fa48.zip 共 17,170,913 字节，SHA-256 为 `849242b56d64a8367107ddb11f764fca6daa130e2a04453be4f003279b405186`。Windows 执行 `.\service.com`，Linux 用 `bash ./service.com`。根据打印的地址访问 /hello/world?lang=en、/events 和 /。用同目录的 qaplet.com 对 source 执行 pack，再 compile。两端从 ZIP 重建的外部包和独立应用分别相同。仅面向本地开发，无对外分发核定。

| 文件 | SHA-256 |
|---|---|
| qaplet.com | 1c99d06da2a2a51063c9d27a0eb0bae108a8905c56214356c248e186d8929fe1 |
| service.qjb | 647a67e8b58f6efd19b1e2d360438fd1be09945a499533ab44976c0557e55866 |
| service.com | 0fd9587c36e60053dd389eea4f3fd070cfdf0aa178f94ef79ad523bf5eda2e34 |

- 9 项扫描器回归通过。离线源码、包和应用对照见 eco8-npm-{linux,win}。两端主探针因 4 个失败项目如实退出 1。Commander、Clack 的原始文件分别从固定包提取，用 Node 和 Qaplet 执行源码，结果见 eco8-pair-{win,linux}.log。打包应用不依赖这些源文件。双端 Clack 均验证确认和 Escape。各应用归档及命令见 eco8-verified-*.json、apps-eco8.json。
- 内置客户端短测已登记两份压缩夹具。双端完成三种编码、同步刷新、超限和截断、120 万字节慢消费、空闲和阻塞取消、精确水位、跨写入让出、销毁与终结失败顺序。使用已有 Writable 驱动，两端各 32 项 CJS 与 ESM 结果逐项与固定 Node 对照相同。见 writable-{linux,win}。WebSocket 回归为十帧 65528 字节及 2049 个短帧和关闭。
- 历史失败包括精确水位未退役、连续小写入重置预算、取消早于成功交付。eco7-order-observed.log 保留了在第六次成功前交付 end 错误的结果。最终值为第六次成功、end 错误、错误事件、close。eco8-phase-*.log 的额外断言验证第六次回调时 errored 已设置，且 end 回调与错误事件为同一超限错误。未放宽断言。
- 独立 Standards 与 Spec 审查在 E50 对该增量均无阻断。复审记录保存在 reviews.json。保留单次同步失败下 error、close、end 的时序差异说明。固定 Node 的普通 Writable 同步失败也显示此顺序，直接给其 zlib 传零上限则在创建阶段被拒，不能当作等价 zlib 用例。Qaplet 的零值作为原生硬输出配额测试。错误事件细分诊断和测试标记去重可后续收口。
- 本地阶段可直接切回独立 661db632 工作树。未合入发行准备线。本地调试材料中的历史许可和开发归档不能代替新版发行前来源复核。CI v3 策略未改，发布前还须验证目标集成树、可选配置及支持平台。
