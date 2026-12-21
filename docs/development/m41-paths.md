# M4.1 R1 网络路径审计

基线 `7887c000e35a6b630325eba4bad9842437b975c9`，范围为可选 M4 网络构建。以下是静态结论，调用次数按执行分支推导，未测吞吐、延迟或平台系统调用次数。无目录的文件在 `src/`，`@` 后为行号。上游路径相对锁定的 Mbed TLS 4.1.2 源包。

**R6 应先区分等待、探测和业务进度。** DNS 会占用共享工作线程。TCP、TLS、解压和全部 JS 协议处理都在所属 Runtime 的线程上。一次网络交付能触发多个同步回调，也可能没传输任何字节。仅看 `wait_calls` 或明文字节都会漏掉成本。

## 入口、就绪与交付

- `scripts/qjb_preview.py@220-221,252-255,281-288` 和 `runtime_internal.h@9-12` 限定构建。按 `builtins.json@32-36`，`network_init` 为每个 Runtime 注入四组工厂并安装全局对象（`network.c@108-165`）。公开 HTTPS 走 Socket 和 JS parser。单独的 `qaplet_tls_run`、`qaplet_tls_step` 和 `qaplet_http_body` 属于原生探针链（`tests/native/tls_client.c@40-70`、`tls_client.c@111-141,193-218`、`loop.c@565-575,718-732`）。
- **采样**　`qaplet_pump_ready` 先让普通 I/O 使用本轮预算，再调用 `qaplet_net_probe`。有关注项就对整组 socket 做一次 `poll(..., 0)`，包括手动 pump 和已有缓存事件的轮次。暂停且无写需求的流移出集合，避免 HUP 反复唤醒。watch 与 observe 之间不能改变链表，按链表顺序用按位或合并 revents（`execution.c@522-535,583-595,609-613`、`net_socket.c@301-365`）。
- **等待**　连续 `drive` 在没有待执行作业等条件下，持锁排空唤醒字节并复查状态。可运行的流阻止睡眠，否则取各截止时间的最小值，合并唤醒端、普通 I/O 和网络，解锁后 `poll`。返回后保存网络事件，下一轮仍可再探测。空闲到收到数据可经历探测、等待、再探测。手动 pump 不进 drive 等待。三者中仅 drive 等待计入 `wait_calls`，该计数还包含 WarningHost 的写等待。唤醒通道是每 Runtime 的回环 TCP 对，创建时另有两处最长 2 秒的就绪检查，发布用合并的单字节 send（`loop.c@139-142,187-225,233-247,485,531-534,559-562,578-599,626-656,678-706`、`io.c@1167-1193,1198-1204`）。
- **交付**　默认每轮 I/O 共享 256 KiB，M2 总交付上限 32，网络至多 8 步且预算须非零。Work、进程、普通 I/O、网络按游标轮转。每步找首个可运行流，清事件后至多选一次读或写等操作，读写同时就绪时交替偏好。连接完成可同一步握手。仍存活的流移到尾部后才调用 JS。即使 BUSY 或 WANT 也消耗步数并标记 progressed。Node 交付打开 checkpoint，依次处理 nextTick、Promise 作业、拒绝通知，未完成可跨轮阻挡下一次交付。I/O 阶段后还有 CHECK 和定时器（`execution.c@622-645,675-735`、`net_socket.c@384-419,486-556`、`node_checkpoints.c@103-105,135-199`、`loop.c@369-377`）。

## 八条路径

| 路径 | 所有权、交付与流控 | 源码 |
|---|---|---|
| DNS | `request` 将回调或 Promise 适配到相同的 lookup。即使数字 IP 也提交 WorkPool，worker 只处理原生请求，阻塞于 getaddrinfo，去重最多 64 项并 freeaddrinfo。owner 的 `dns_result` 构造完整 JS 数组，再由 JS 选首项或全部。成功直接调用回调，Promise 反应走作业队列。超时或 abort 先摘除回调，再微任务报错，交付时复查截止时间。 | `network_dns.js@5-6,35-70,85-116`、`dns_work.c@8-24,35-66,79-89,99-128`、`dns_lookup.h@7-20`、`dns_lookup.c@44-113` |
| TCP | `Socket.start` 延后查询，优先单个 IPv4，否则首项，无逐地址重试。用剩余期限打开非阻塞 socket，connect 即时成功也等 POLLOUT 和 SO_ERROR。默认建连 30 秒，成功转空闲期限。recv/send 部分完成按实推进，EAGAIN、EINTR 等让出。Cosmo Windows 每次走到发送前还解锁做单 fd 零超时 poll，重锁复核。EOF 发 end，默认自动结束写侧，显式 end 等队列清空再 SHUT_WR。 | `network_socket.js@4-10,49-129,163-181`、`net_socket.c@77-145,367-380,455-481`、`tcp_transport.c@58-60,111-155,203-253,258-327` |
| TLS | `socket_open` 在 connect 前同步解析 CA。客户端要求主机名、证书验证和 HTTP/1.1 ALPN，TLS 1.2–1.3。owner 在锁外驱动 mbedTLS，BIO 在锁内调用 TCP。握手、写、通知按 WANT 方向重试，写重试固定原包和范围。普通读 WANT_READ 允许独立写，读重试遇 pause 会停。预算耗尽或库内仍有数据可自行再调度。正常结束发送 close_notify，裸 EOF 报错，destroy 直接关闭。 | `tls_client.c@10-106`、`net_socket.c@117-136,233-244,339-350,421-466` |
| HTTP(S) 客户端 | `ClientRequest._send` 按 32 KiB 视图排队，最多 32768 项。阻塞、累计 64 KiB 或 2048 项提示背压。连接后 `_flush` 写到 false，drain 续发，回执齐才 finish。parser 在头完成时发 response，再按定长、chunked 或 EOF 发 data。暂停保留当前读尾部。超时和信号进入停止清理，拒绝待写回调。显式 Agent 按主机、端口、TLS 身份、CA 和超时隔离，启用 keepAlive 后默认缓存 2 个、最多 8 个，租期 1 秒。 | `network_http.js@5-11,87-116,132-166,209-260,285-338,361-378,401-415,427-475,483-570,573-640` |
| fetch | `requestBytes` 先读完整个上传体，重定向共用期限。最终头部触发 `receive` 并兑现 Response，后续错误交给 body。BodyStream 优先兑现等待读取的 Promise，最多 64 个。缓存达 64 KiB 或 4096 块暂停，低于 32 KiB 且少于 2048 块恢复，硬限 1 MiB 和 8192 块。取消销毁源，提前退出迭代也会取消未完成的流。gzip 每次喂最多 256 B，当前同步调用可继续产出。 | `network_http.js@813-883,901-912,916-959,995-1048,1051-1135`、`install_codec.js@39-74` |
| 回环服务端 | `Server.listen` 只允许 127.0.0.1 端口 0，listen backlog 参数为 1。ready 回调尝试一次 accept4，资源不足暂停 50 ms。peer 独立计账，空闲 30 秒。HTTP `serve` 在头完成时发 request，响应分块单次至多 64 KiB，转发 drain。请求读完且响应回执完成才能复用，第 100 次要求关闭。close 停接，HTTP 退空闲连接并标记活动响应，等 peer 退完。无 HTTPS 监听。 | `network_socket.js@214-287`、`tcp_transport.c@158-174`、`net_socket.c@163-214,391-394`、`network_http.js@653-713,723-808` |
| SSE | `EventSource.#consume` 复用 fetch，拒绝重定向，单会话上限 256 MiB。逐字节攒行，16 KiB 行缓冲，完整行才解 UTF-8，data 含换行最多 65536 个 JS 码元。空行同步派发事件，监听器返回的 Promise 不参与背压。close 中止控制器，意外 EOF 发 error，无自动重连。 | `network_http.js@5-6,1138-1221` |
| WebSocket | ws/wss 直接走 net/tls，自行 Upgrade。服务端复用回环 net。私有原语提供随机数和握手证明。握手限 5 秒，关闭等待 2 秒，异常销毁。JS 同步解帧派发，帧至多 65535 B，消息至多 256 KiB、128 片。send 不等待 drain，以写回执扣减 bufferedAmount，应用待写限 256 KiB 和 1024 次，另限 64 个 pong。 | `network.c@81-105`、`network_ws.js@6-18,72-144,146-215,217-252` |

## 取消、分配与多 Runtime

- **线程与退出**　`qaplet_owner` 校验线程和驱动重入。每个 Runtime 有独立模块槽、流链表、单调 socket ID、工作池和唤醒端。句柄按所属 Runtime 查找，ID 可跨实例重号。监听、连接及待回收流共享 64 个位置，存活 fd 各占一个句柄和一个注册，默认两种限额各 256。低编号 fd 搬迁另占临时句柄。retire 先失效再尝试一次 close，失败计入不确定句柄。JS destroy 置关闭标志、取消 DNS、异步通知写失败与 close，不能据此认定原生已释放。正常路径由后续 handoff 或 shutdown 释放包、TLS 和 JS 引用（`runtime.c@188-197,722-742`、`runtime_internal.h@45-52,111,159-161`、`net_socket.h@8`、`tcp_transport.c@20-55,67-88`、`network_socket.js@183-211`、`net_socket.c@34-63,148-155,266-285,513-530`）。
- **工作池**　默认最多 2 个按需启动的 worker，128 个操作槽，操作数据共 8 MiB，与文件任务等竞争。提交预留槽、原生数据和 JS 引用。worker 在锁外执行，锁内发布结果并唤醒。已排队可取消，已进入解析器的任务要等系统调用返回，仍可保活。原生 handoff 跳过已取消的结果构造，先退槽再调用内部回调，JS 已摘除的用户回调不会重复执行。关闭时停止交付，quiesce 复查并尝试回收线程（`work.c@135-200,230-249,281-319,339-371,495-507,520-534,551-588,626-695`、`node_file_metadata_work.inc@119-128`、`loop.c@250-272,754-799`）。
- **发送与内存**　预连接最多 64 KiB。连接后按流待发达 64 KiB 返回 false，整笔已入队，超过 1 MiB 拒绝。回调达 2048 提示背压，上限 4096。仅清空时批量确认，非对端确认。小写可合并，操作数据限额至少 8192 B 时新小包按 4096 B 分配。包头与容量同时占原生和操作数据额度，部分发送只减待发量，整包移除才退费。流和 TLS 结构走原生分配，接收另有 16 KiB 栈块。默认原生 16 MiB、引擎堆 64 MiB、单 Buffer 8 MiB、总 backing 16 MiB，部分账本覆盖同一存储，不能相加当 RSS。HTTP 默认正文和 fetch 整体读取上限均为 16 MiB，但默认单 Buffer 限额会先阻止超过 8 MiB 的最终拼接。视图还会保留整块内存，adopt 在锁内查找引擎分配链表（`network_socket.js@9-10,123-129,143-161`、`net_socket.c@9-41,217-263,471-479,496`、`modules.c@44-71`、`runtime.c@138-154,309-315,440-455`、`node_resources.c@9-14`、`node_buffer.c@11-21,48-89`）。
- **TLS 两种计量**　每步 BIO 额度取本轮剩余量与 16 KiB 的较小值，TCP 另受 io_block_bytes 限制。扣的是传输层字节，含握手和记录开销，EINTR 会清空该步剩余额度。已缓存明文可不新增传输。队列和空闲期限按应用读写进度推进。TLS、X.509 和 utilities 的分配以线程局部变量暂存 owner，块前缀记录原 Runtime 和含前缀大小，退出库调用时恢复。PSA 经 pthread_once 初始化，核心及驱动走无 owner 的 calloc，共用释放入口。单 Runtime 原生峰值未覆盖这部分（`scripts/m4_provider.py@17-18,62-78`、`tls_memory.h@6-14`、`tls_memory.c@7-52`、`crypto_provider.c@8-18`）。

## 每个有效载荷字节复制几次

仅计成功路径中写入另一块用户态字节存储的次数，默认输入为非空 Buffer，读写各算单向。视图、引用传递和原地异或为 0，掩码写入新帧为 1。排除内核、清零、头部、字符串编解码、算法内部及引擎隐藏临时量。`Buffer.from(ArrayBuffer)` 与 subarray 共享存储，`Buffer.from(Uint8Array)`、concat 和 **ArrayBuffer** 的 slice 各复制一次（`node_buffer.js@66,99-130,146-156`）。

| 路径 | 次数及构成 |
|---|---|
| DNS | 从 C 字符串到 worker 的主机名 **3** 次，依次到校验数组、请求字段、整份 POD。结果原位填写，每个唯一答案结构赋值一次，首地址另复制一次。JS 字符串转换另计。 |
| TCP | 读 **1**，recv 直接填栈块，JS_NewArrayBufferCopy 后建视图。写 **3**，from、ArrayBuffer.slice、原生包 memcpy。预连接用 concat 替换 slice，仍为 3。直接写 ArrayBuffer 为 **2**，预连接首步只建视图，合并前修改可能可见。空写即使需要回执也为 0。 |
| HTTP | 两端读 **1**，parser 用 subarray。客户端写 **4**，bytes 快照加 TCP 3，分段不复制。服务端普通分块响应写 **5**，多一次拼帧 concat（`network_http.js@66-72,215-220,544-570,689-698`）。 |
| fetch | 未压缩流读 **1**，text/json 解码前 **3**，另有 32 KiB 块 set 和最终 concat，arrayBuffer 再 slice 共 **4**。新 Buffer 上传单跳 **7**，Body 快照 1、读全 2、HTTP 写 4，每次完整重发再加 4。gzip 压缩输入到 codec 前 **1**，另按解压后的字节从 codec 输出到 JS **1**，再按消费方式加 0、2 或 3。两侧字节数不同。codec 状态和 32 KiB 输出块走引擎分配（`install_codec.c@9-21,30-39,55-78,128-138,196-207,216-235`）。 |
| SSE | identity 下非换行字节到行缓冲 **2**，CR/LF 只经历流读 **1**。字符串累加成本另计。 |
| WebSocket | 二进制发送 **4**，写新帧 1 加 TCP 3。接收一次成帧 **4**，TCP 1、pending 拼接 1、分片快照 1、整消息 concat 1。某字节若跨 k 次未成帧的读尾保留，总计 **4 + 2k**，每次额外保存尾部并在下次重拼。协议分片与 TCP 分读分开算。文本另做 UTF-8 解码和重编码校验。 |

**TLS 增量**　对上述 TCP 及上层路径，记录层每个方向加 **1**。写入 out_msg，已有 out_left 时仅续发。读从 in_offt 拷到调用者。BIO 直接使用库缓冲（`library/ssl_msg.c@2016-2022,2078-2084,5626-5649,5862-5915`）。候选默认配置未定义 `MBEDTLS_PSA_ASSUME_EXCLUSIVE_BUFFERS`，成功的单次 AEAD 调用另有 **2** 次主体搬运，输入按长度拷入，输出按传入容量回写，小记录的回写量可大于有效长度。此口径下采用该 AEAD 路径的 TLS Socket 读 **4**、Buffer 写 **6**。不外推到其他套件、配置或握手（`library/ssl_msg.c@1043-1049,1412-1418,2660-2663,2682-2686,3712`、`tf-psa-crypto/include/psa/crypto_config.h@1088-1105`、`tf-psa-crypto/core/psa_crypto.c@192,218-224,260-266,276-281,4993-5019,5059-5086,9682-9684,9721-9723,9745-9756,9785-9794,9810-9816`）。

## R6 决策与验收建议

1. 先分开记录 drive 等待、每轮探测、Windows 写前检查、扫描项数、有效字节和零进度步数。验证能否复用刚观察到的事件，保留手动泵、持续作业、暂停恢复、TLS 内部待处理和 fd 复用的正确性。当前链表构建、回填、选择就绪流和移尾都可能线性扫描。
2. 优先验证 WS 残帧累计复制和 Socket 写快照。若 B 为消息字节数，Tᵢ 为第 i 次读末尾保留的该消息载荷量，接收搬运量为 4B + 2ΣTᵢ，细碎输入可使单帧成本随长度平方增长。可比较分段队列与有界连续缓冲，写入可评估原生同步接收精确视图范围。必须保持调用后可变输入隔离、TLS 重试稳定和回执顺序。
3. 分别测 DNS 公开取消到物理释放的间隔、双 Runtime 同时握手和单侧关闭。对照每实例的句柄、任务、backing、原生峰值和进程 PSA 分配。以慢读、密集微任务、gzip 和小 TLS 记录检查定时器延迟与回收，避免把一个交付步骤当作固定 CPU 成本。
