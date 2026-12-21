# M4.1 网络架构与性能实验

**建议保留现有 Reactor 和 JS 协议栈。** 修复 WebSocket 生命周期，保留单次就绪快照优化。Windows 大等待集的有界等待是有延迟代价的过渡方案。不要按现有数据把 libuv、libevent、libev 或 c-ares 加入正式依赖。详见 [ADR 0016](../adr/0016-network-reactor.md)、[八条源码路径](m41-paths.md)和[复现命令](../../scripts/m41/README.md)。

基线 7887c000，Alpha.3 祖先 426ec0f2。工作树 codex/m41-reactor-lab，0.3.0-dev，SDK ABI 1。2026-12-19，Windows x64 与同机 Ubuntu 22.04 WSL2 x64，ARM64 是 QEMU TCG 来宾。以下路径相对主工作区 out/m41，包含历史失败。仅有本地开发证据，不是发行资格。

## R1 执行路径

```mermaid
flowchart TD
  API["HTTP / Fetch / SSE / WebSocket · JS"] --> JS["net / tls · JS"]
  JS --> Native["私有绑定 · 只在 owner 交付"]
  Native --> DNS["有界 DNS WorkPool"]
  DNS -->|完成或迟到结果| Wake["每实例唤醒端"]
  Native --> Stream["非阻塞 TCP / TLS WANT 状态机"]
  Stream -->|interest| Wait["drive 合并等待"]
  Wake --> Wait
  Clock["最早期限、取消、I/O"] --> Wait
  Wait -->|revents| Owner["单一 owner · pump 配额"]
  Owner -->|回调、微任务检查点| JS
  Owner -->|关闭、清账| Stream
```

- 每个 Runtime 一个 JS 执行所有者。DNS 的系统解析可能持续占用 worker 到物理返回。取消交付不能保证系统解析立即中止。其余连接没有每连接一个线程。线程数由进程启动、运行时初始化和暂存的任务共同决定。
- TLS 握手和记录处理、PEM 解析、压缩和 JS 解析占用 owner CPU。Windows 发送前另有单 fd 探测。没有为每条连接安排阻塞读写线程，也不能保证 owner 每步固定耗时。
- TCP 典型读、Buffer 写路径分别复制 1、3 次。审计的 AEAD 配置下 TLS 为 4、6 次。按源码计算用户空间复制，未计内核和所有密码套件。WebSocket 反复拼接残帧会放大搬运。
- 写队列 64 KiB 提示背压，1 MiB 硬限。Fetch 读队列有高低水位和硬限。HTTP Agent 按协议、地址及 CA 等分区。清理和错误路径参见源码审计。TLS 和证书带有 Runtime 归属，进程共享的 PSA 分配没有全部进入本实例账本。

## R2 库和后端

| 方案 | 实际后端 | Ubuntu / Windows x64 | Linux ARM64 来宾 | 静态库 x64 / ARM64 字节 | Fat APE 字节与增量 |
|---|---|---|---|---:|---:|
| 当前 M4 | owner poll | 双端开发构建 | 未做全应用 | 随 Runtime | 见 R4 |
| 原生 poll、ae 风格 | 同一 poll，后者显式收集 ready 索引 | 通过范围见 R3 | 64 项 | 无 | 控制组共用探针 |
| epoll LT | Linux syscall | Linux 通过，Windows 不适用 | 64 项 | 无 | 见 pinned.log |
| libevent_core 2.1.12 | POSIX poll | 通过 | 通过 | 302396 / 334500 | 872854，+124412 |
| libuv 1.51.0 uv_poll_t | POSIX poll | 通过 | 通过 | 353948 / 380492 | 1113390，+364948 |
| libuv uv_tcp_t | POSIX poll | 通过 | 通过 | 同上 | 1168936，+420494 |
| libev 4.33 | poll | 通过 | 4K 和 64K | 66024 / 72424 | 839267，+8528 |
| c-ares 1.34.6 | owner 驱动 DNS | 通过 | 4K 和 64K | 565402 / 608170 | 1066220，+235481 |

增量只在同一配方内对照原始 poll，含探针代码，静态库尺寸没有直接相加到 CLI。event 控制为 748442 B，另一组控制 830739 B，采用保留装载对齐的打包器。libevent 和 libuv 两次重建静态库与程序相同。各组构建入口及锁分别在 scripts/m41/event 与 others。当前没有 macOS Intel 或 ARM64 执行证据。

- libevent 主许可 BSD-3-Clause，libuv 主许可 MIT，保留上游附加声明。实验补丁收窄接口名称、IPv6 scope 和部分组播功能。libevent 只涉及 core。libuv Unix 子集还有进程级信号和异步管道，Linux 关闭循环后两项在 library shutdown 回收。测试初始化时 Windows 原始对照约 94 句柄，libuv 约 144，进程线程均由 6 至 7。libuv 需要额外系统 DLL。两种模式都没有在 Windows 自动使用 IOCP。
- 独立 Fat APE 在 Windows 经 Winsock 导入成功执行 Post/Get 和挂起 WSARecv 完成。该探针使用私有导入、单独管理 socket，没有证明完整的 IOCP 取消、迟到完成、混合 fd 与 TLS 集成。非 Windows 返回 77。见 pinned-iocp.log 和 event/results。
- libev 选择 BSD-2-Clause 路径，c-ares 为 MIT，均无上游源码补丁。c-ares 使用本地受控 DNS、单活动 fd 和禁用系统自动配置的夹具，不能替代完整系统解析。归档摘要固定，未声称签名校验。实验文件不得随产品一起分发。

## R3 测量

暖机后报告独立重复值。1、4、16、32、62、63、64、65、128、256、512、1024、2048、4096 在 C 层逐档运行，负载 64 B、1 KiB、16 KiB、64 KiB、1 MiB 在原生 TCP 与适用 JS 层覆盖。并非任意层任意组合均可运行。原始 CSV/JSON 提供分位数，少量样本的 P999 往往就是最大值。

1. Linux poll 与 ae 两种扫描的全部 28 档通过，epoll 的 14 档通过。首批 epoll-run2 和 linux-run2 的 4096 项末项预就绪中位数分别为 0.478、644.757 µs，全部就绪分别为 3623.845、3074.255 µs。该数值不含注册和连接建立。epoll-matrix 是原生 C 对照，不能与 Fat APE 混计。
2. Windows 双端同进程 256 项通过，512 项及以上在第 510 对时失败。拆出对端后 512 成功，1024 及以上实测接入 1021 个后报告 Too many open files。产品 64 个网络对象限额独立存在。新进程首次并发 65 的七层均成功 64 个、明确拒绝 1 个。连续批次在未等 close 时，基线即使 64 也会失败，Windows 713/1350，Linux 953/1350，不能视为成功样本或直接断言泄漏。
3. 固定上游 poll-nt.c 的第 321–348 行和实际链接的 sys_poll_nt 都有 63 项分段，后者含 33 ms 的间隔参数。不能据此推断真实挂起时长。Windows 63 项空闲等待 180 ms 时，进程 CPU 未跨计时刻度，64 项消耗 172–188 ms。有界实现回落到未跨刻度。实测末项延迟代价见 ADR。主循环还有唤醒 fd，所以 63 条连接就可能出现忙轮询。原始记录见 poll-obj.txt、idle-*.csv、win-split*。ARM64 就绪探针以 Ubuntu 构建时的 readiness.sha256 为准，见 rebound、rebind-negative.log 与 rebind-arm64.log。
4. 原生 TCP 每种长度五轮，以双向半关闭、内容一致和 TCP_NODELAY 为前提。默认 Nagle 配置曾超时。Windows Qaplet 约为直接 socket 吞吐的 79.2–84.8%，Linux 95.3–98.6%。见 native/results。单连接串行回显不代表多路服务器。
5. 初始 layers 目录 Windows 和 Linux 的 3120 个常规会话通过。另在 be32b773 两端以同一工具和 Node v24.21.0 比较，steady-layers-* 和 steady-bulk-* 共 4428 个常规会话，双方各 2214，均无失败。每组预热一次，重复三次。下表为 1 KiB、并发 16 的端到端结果。SSE 和 WS 每会话 4 条消息，定时器为递归 2 ms 调度的迟到量，包含夹具和调度影响。

| 层 | Windows 会话/s | Linux 会话/s | Windows / Linux Timer P95 ms |
|---|---:|---:|---:|
| TCP | 2633 | 3977 | 2.81 / 0.73 |
| TLS | 266 | 173 | 21.18 / 18.41 |
| HTTP | 528 | 726 | 23.89 / 16.21 |
| Fetch | 266 | 296 | 53.06 / 49.09 |
| SSE | 128 | 140 | 66.77 / 62.38 |
| WS | 166 | 177 | 31.87 / 31.28 |
| 文件 | 129 | 125 | 54.41 / 50.11 |

Windows 与 Linux 上，WS 中位会话分别为 86.59、81.68 ms，Node 为 7.97、4.64 ms。1 MiB 文件并发 4，含摘要和落盘，Qaplet 63.0、56.6 MiB/s，Node 118.7、105.7 MiB/s。优先分析复制、协议解析和同步计算。不能将差距全归因于 Reactor。

**启动**　base/startup.csv 对比 7887c000 和 Alpha.3。WSL 挂载盘、独立 Loader 缓存冷启动分别为 431.705、429.988 ms，复用后为 71.026、70.659 ms。Linux 本地文件系统首次启动分别为 73.339、71.196 ms。同字节 CLI 的路径与缓存足以解释主要差距。测量没有清空全局页缓存。

## R4 可靠性与资源

最终产品源码 eb8621175375cec7676fca5bb96b5a2c7990e32f。Ubuntu 构建，Windows 消费相同字节。运行数据以 reviewed、final 和 retire 为前缀。历史 ws-fixed 是首次修正，opt2 是单次快照，steady 是加入 Windows 有界等待的中间产物，不能当作最终供件。

- 修复 WebSocket 主动关闭的计时器申请失败，销毁一次并同步抛出。对端关闭失败由原 data 错误路径发出同一错误，终态为非干净关闭。清除 connect、secureConnect 和服务端待接入回调。定时器拒绝用工厂注入，真实 WS/WSS 另用外部夹具检查正文、错误握手证明、错误掩码与关闭。
- 两实例检测让第一个 Runtime 唯一 worker 和操作槽保持占用，第二个 Runtime 完成双记录解析、回调、清账与销毁，再让第一个正常返回。未由此推断并行 TLS 下所有进程共享资源均隔离。
- 拒绝过期、错误主机名、错误信任链和不适用的 ALPN。保留 TCP 半关闭、TLS WANT、取消、超时、写背压、HTTP Agent 复用、回环服务和关闭测试。DNS 的取消与迟到完成按双重取消和关机夹具检查。
- 64 条 TCP 在关闭账本基础上增加 13312 B，即 208 B/连接，TLS 约 42.3 kB/连接。都是空闲时增量，不是 RSS 或每连接预算上限。Windows 进程约 10 线程，Linux 4 线程。64 条一起取消至全部 close 的三轮中位数，在去掉采样器主动关闭时多余的 Error 构造后，Windows TCP 1.93 ms、TLS 1.85 ms，Linux 1.89、1.95 ms，见 timed-*.json。原始 final-* 含该构造，旧记录为 Windows 2.27、2.10 ms，Linux 1.83、1.86 ms。
- Windows 在修正前 62、63、64 条 TCP 的空闲 CPU 中位数约为单核 0%、97%、103%（短窗量化）。新版本对应三档中位数均低于计时刻度。Linux 相同方法均未见高占用。对照 res3-win、res2-linux 和 final。原始快照保留毫秒、线程、RSS、句柄及内存。
- 另以 1 次预热加 20 轮实测，每轮先建立 64 条，等待全部关闭再开始。21 次关闭快照 Windows 154 个句柄、539275 B 原生，Linux 10 个 fd、517210 B 原生。JS heap 两端各两次下降。未观察到原生账本阶梯增长。未给 QuickJS 新增公开 GC API，堆下降不能作为精确的 GC 次数、暂停时间或无泄漏证明。
- Linux 连接示例在 ws-fixed、opt2、steady 三个阶段每组各跟踪三次。零超时 ppoll 由 32/32/32 降为 6/5/5 和 6/6/5。traces 保存调用与成功输出。数量变化不外推为吞吐百分比。

## R5 应用和可试用产物

本地开发包 qaplet-0.3.0-dev-eb862117.zip，19122950 B，SHA-256 为 `aad1c249ba1441ad341d6f3d2cbb7e46368406dad49f7ad45ca837f85c8f43ed`。内部试用，非签名发行。App Host 7689951 B，独立 CLI 7701044 B，嵌入宿主的工具 10729288 B。未加入任何事件库依赖。

- apps-reviewed.json 核对 Commander、Install Bootstrap、Onedir Bootstrap、m4-download 和 connected-local 的五份 QJB 与五份 APE。双端同字节。ZIP 内附两个网络应用，五应用全集保存在 app-l-reviewed 和 app-w-reviewed。Onedir 只做文件及入口健康，未启动 Salt 服务。Linux 应用测试使用仅回环命名空间，Windows 测试使用本机回环，不宣称整机断网。
- 两端独立解包，复核 CONTENTS.sha256 的 65 项，重建下载应用、运行 HTTPS 流式获取与本地 JSON、SSE、WebSocket。应用与脚本路径以解压目录为当前目录。静态服务回读本机 Commander 15.0.0 的原始 npm 元数据与 52736 B tgz，核对完整字节、SHA-512 和 404。未访问公共 Registry。兼容范围仍是明确 CA、HTTP/1.1、受限的回环服务端和有限的 SSE/WS 语义。
- 补测 review-https-win 和 review-https-linux 使用最终开发工具和 Node，128 KiB、1 和 3 并发、每档预热 1 批再实测 3 批。每端 144 个成功会话，TLS、HTTPS、落盘、慢消费、复用与 HTTP 对照均无失败。另在中间构建上，correctLayers 记录 16 个故意篡改的读回样本均被排除，双请求复用用连接 ID 与服务器计数核查。correctDNS 以执行前后哈希验证 5 个 APE × 4 种环境，拒绝 40 个摘要变体和四份仅文件名日志。

## R6 结论与未覆盖范围

见 [ADR 0016](../adr/0016-network-reactor.md)。先保留现有边界，继续追踪高并发尾延迟、WS 残帧、每实例 PSA 归属及协议线程占用。未验证 macOS 两架构、物理 ARM64、生产级 IOCP 适配器、公开网络互操作、所有并发和载荷的笛卡尔积、精确 GC 事件及真正长期稳定性。上限拒绝、初次 WSL 空间故障、缺编译宏、错误夹具参数及首轮审查问题均保留在本地。没有自动长测或发布资格声明。
