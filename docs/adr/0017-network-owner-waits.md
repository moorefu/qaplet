# 0017 由单一所有者驱动平台等待与完成回收

日期 2026-12-19。状态为本地开发采用，IOCP 传输仍是独立实验。承接 [0014](0014-embedded-builtins.md) 和 [0016](0016-network-reactor.md)。

## 选择

保持自研事件循环和 SDK ABI 1，不引入第三方异步框架。原有 Reactor 管理时钟、取消、唤醒和交付预算，现有 CompletionQueue 承接 WorkPool 的 DNS 等完成消息。TCP 和 TLS 继续在所有者线程推进。就绪事件仅更新流状态，不制造额外的异步任务，也不从系统回调进入 QuickJS。

```mermaid
flowchart LR
  JS[JS Socket / HTTP / Fetch / SSE / WS] <--> Owner[Runtime owner]
  Owner -->|lookup| Pool[WorkPool]
  Pool --> CQ[CompletionQueue]
  CQ -->|wake| Owner
  Owner <--> State[TCP / TLS state]
  State -->|interest| W{wait}
  W --> L[Linux epoll LT]
  W --> N[Windows WSAPoll]
  W --> P[portable poll]
  L -->|ready| Owner
  N -->|ready| Owner
  P -->|ready| Owner
  Probe[isolated Windows TLS probe] <--> IOCP[IOCP requests and final drain]
```

- Linux 网络与唤醒通道独占等待组时使用持久 epoll LT。每次等待仍需遍历流来发现兴趣变化，但只为变化的项执行控制调用。cookie 0 留给唤醒，流 cookie 只存单调递增的非零 ID。按 ID 匹配结果，避免持有可失效指针。所有就绪时查找最坏为二次复杂度，默认上限 64，禁止据此承诺数千路全活跃性能。
- 可选 epoll 使用 CLOEXEC 和与唤醒通道相同的低编号迁移及账本。在自动模式下，剩余不超过两个句柄时不新建 epoll。连接和接收前若剩余不足两个句柄则退回 poll。关闭最后一条流时释放 epoll。负 fd 表示传输已退休，不再 DEL。暂停或 TLS 改变方向时同步兴趣。
- Windows x64 在纯套接字、已脱离 Connecting、阻塞等待超过 63 项时尝试 WSAPoll，避免尾部等下一次短超时。只借用由 owner 保活的 Winsock 句柄，显式转换事件位。ConnectEx 收尾仍走 libc。混合 M2、临时 TLS 等待、其他平台或自动能力不足沿用 poll。若 Linux 自动 epoll 等待调用不受支持或被拒绝，先以零超时回读就绪，再由 owner 重新核对取消与原期限。Windows 自动 WSAPoll 调用异常则使用原始超时回退，尚未验证延迟失败时的时钟误差。不要把 libc 管理的套接字再挂到独立完成端口。
- 实验进程可在启动前设置 QAPLET_NET_BACKEND 为 auto、poll、epoll 或 wsapoll。强制模式在适用等待点使用指定实现，混合等待和连接建立仍保留上述例外。不可用的平台请求会报控制错误，不能把它记为回退成功。禁止在进程运行期间并发改变环境。5.1.0 私有 syscall thunk、x64/ARM64 事件布局和 Windows Fd 表是下次工具链升级复核点。

## 异步操作合同

| 阶段 | 产品 readiness | 独立 completion 实验与未来接入条件 |
|---|---|---|
| 身份与存储 | Runtime、流 ID、当前操作及兴趣。一条流的写队列拥有有效负载，TLS 重试固定输入 | 端口、非零 key、请求槽、OVERLAPPED 构成在途身份。完成包被取走前不得复用地址和存储 |
| 启动 | 非阻塞尝试，忙时保留兴趣。等待期间释放 Runtime 锁 | 提交前固定操作存储，区分同步拒绝和已提交的同步成功。后者仍等完成包 |
| 通知 | 就绪允许重试，实际结果以 I/O 调用为准 | 仅 owner 取包，区分控制唤醒、等待超时、失败包与成功包。每次提交只退休一次 |
| 取消与期限 | 现有单调时钟和停止判定优先。JS 关闭可以先于原生退休，后续 slice 负责释放 | 取消与完成可能交错。超时本身不释放存储。迟到成功或失败只做回收，不重新交付 |
| 半关闭与销毁 | EOF 与写方向分别处理。停止交付后清空流、队列、TLS、JS 引用和后端句柄 | 停止新提交，停止并回收生产者，取消或关闭，排空包含失败告警的所有操作，最后释放缓冲区和端口。无法证明退休时不能释放 owner |

应用只看到原有 JS 协议层及资源快照。私有原生改动只处理系统调用、所有权、范围校验与计量。所有实验保持单文件与离线构建。回退可先对照 poll，再按独立 Git 提交回退。IOCP 原生传输在 Runtime 账本、全双工并发、销毁与迟到包联合回验之前不进入自动选择。

参见 [实测与发行差距](../development/m42-report.md)。
