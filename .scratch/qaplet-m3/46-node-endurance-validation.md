# 46 · Linux/Windows Node 混合生命周期和 OPEN 长测

**固定 e559 供应字节的本地工作负载:** complete

后续原生矩阵发现需修复的 warning 行为。候选修订需要重新冻结 SDK，并重跑适用的生命周期、小时工作负载和配套边界。以下原件与严格结论保持 e559 供应范围，当前票仍在进行。

本票消费 [#42 同字节交接](../../out/qaplet-m3/42-relocated-c-e559ef4/handoff.json)。Ubuntu
使用包外纯 C Host 和双架构公开静态库，Windows 使用同一个 APE 的原生 PE。Linux 使用
统一锁中的 x86_64 loader。测试驱动复用原生资源采样器和审计链接入口。

## 固定消费者输入

| 输入 | 身份 |
| --- | --- |
| 产品 source | `e559ef433e78275b27721786c6f25191239d3f6b` |
| SDK recipe | `54658bc72ced0b44a0125c9a69a3614170cfbbf697ce86ebe89f661a57219746` |
| SDK | `381194f2e381d16c7720afbca6817451fb175e2ede94948562ba08c57b35bbbd` |
| SDK ZIP | `d6a39c63b25f22f53b069f5b6047cf9495a72ac8353e1509aa6ed0f6696a5a7b` |
| 审计 Host | `a45b8b10e650f99880e9380eceea0a3d5bf11797db98117f41548afd2f22b061` |
| Node 入口 | `7653d6a037e41c66ae64b16173a091fbd66e12c6f57f5e16817356ebff970389` |
| 本次执行器原始脚本 | `4d06e30f6a358958490265a407d677a766026e2b38ecebb925c46f46e045be52` |

[Ubuntu 供应原件及审计](../../out/qaplet-m3/46-endurance-dev-build-2/report.json)旁保留
编译器实际读到的 C 和 JS 原始字节，以及执行期间的驱动脚本。后续只读消费器核对这些
原件的摘要、源锁、原生 argv 及采样 PID。SDK 无 Node/npm 运行依赖，本工作负载未引入
npm 输入。固定 Node Oracle 的二进制和旗标单列于差分原件。

## 实际工作负载

每个进程独立销毁三个固定 warmup 应用。混合循环对每个新 Runtime 执行 Node 文件入口，
再执行一个完成、原生工作取消或受控缺文件批次，按 close、quiesce、destroy 和原生
句柄/线程复测顺序计数。混合批次同时覆盖二进制流、子进程往返及真实回收、异步借用
stdout、真实定时器和有限 FIFO 事件队列。队列满时，已接受的可靠原生完成仍交给 owner。
每个取消批次先令 worker 进入并保留 native 输出，随后观察物理未完成、容量拒绝、
真实 handoff 和释放后的重新接纳。

小时场景在一个未结算的 Node 入口上持有一个合法保活令牌，先执行同一应用内的固定
warmup 批次，再冻结 OPEN 资源基线。每轮以十秒纯 idle、load、cancel 交替。idle 进入
一次实际 SDK reactor 等待，采样器独立观察 owner 线程等待。load/cancel 每次只接纳一个
批次，完成后校验已消耗事件、临时资源归零和固定驻留资源。最终通过 Host 事件结算同一
入口，令牌在结算屏障后释放，顺序核对 beforeExit、exit、真正完成与关闭回收。

普通回放使用实机重定向标准流，终端输入及控制台适用性仍依第 43 票的原生矩阵核验。
Linux 为 Ubuntu WSL2，Windows 为本机 PE，两个工作负载实际架构 x86_64、页尺寸 4096。
共享物理宿主同时有其他工作，CPU、RSS、延迟原样随来源保留，未设统一性能阈值。

## 四份本地原件

| 宿主和模式 | 实际工作量 | Host 单调时间 | 原生回收 |
| --- | ---: | ---: | --- |
| [Ubuntu 混合](../../out/qaplet-m3/46-e559-linux-mixed-10000/report.json) | 10,000 应用 | 1,179,659 ms | 10,000 次独立关闭、quiesce、destroy 和原生复测 |
| [Windows 混合](../../out/qaplet-m3/46-e559-windows-mixed-10000/report.json) | 10,000 应用 | 2,182,216 ms | 10,000 次独立关闭、quiesce、destroy 和原生复测 |
| [Ubuntu OPEN](../../out/qaplet-m3/46-e559-linux-open-3600/report.json) | 1 个应用／120 轮／2,400 批 | 3,601,122 ms | 自然完成，6 FD／1 线程 |
| [Windows OPEN](../../out/qaplet-m3/46-e559-windows-open-3600/report.json) | 1 个应用／120 轮／2,400 批 | 3,600,386 ms | 自然完成，139 HANDLE／3 线程 |

两个混合原件分别记录额外三个 warmup 和 3,334 个完成、3,333 个取消、
3,333 个缺文件的实测应用。Ubuntu 的 warmup 后固定上限为 6 FD／1 线程，Windows
为 140 HANDLE／7 线程，逐轮实测值未超过固定基线。两端混合的实际周期时长范围
分别为 96–295 ms 和 187–424 ms，含工作负载和物理销毁。


两端小时场景按固定 OPEN 基线核对 3 个 native handle、2 个 reactor registration、
1 个 stdout endpoint、2 个 worker 和 1 个 keepalive。每个 idle 窗口只有一次 native
wait，且每端全部 120 个窗口有独立 owner 实际等待样本。过程采样分别产生 3,591 和
3,504 个有效系统样本，实测 CPU 累加分别为 8.530 秒和 9.375 秒，RSS 范围分别为
10,711,040–16,740,352 与 17,911,808–24,027,136 字节。单批实际时长范围分别为
3–366 和 15–393 ms。每端报告的 2,400 批排除 6 个 warmup 批，按 600 个完成、
1,200 个取消、600 个缺文件分布。两次小时进程实际退出为 0，supervisor timeout 为 false。

四份原件均通过只读联接。 [Ubuntu 校验](../../out/qaplet-m3/46-e559-full-local-ubuntu-reader.json)
[Windows 校验](../../out/qaplet-m3/46-e559-full-local-windows-reader.json)



## 终止、故障和敏感性

- 包外公开 SDK 的 stop-before-claim、stop-after-claim、强 exit、核心失败、关闭时
  保留工作和有限容量等八个场景在两端分别通过。每个独立命令保留错误、首因、
  子进程与 native 终态。 [Ubuntu](../../out/qaplet-m3/46-e559-linux-boundaries/report.json)
  [Windows](../../out/qaplet-m3/46-e559-windows-boundaries/report.json)
- 原版 Qaplet CLI 观察到应用退出 0 和 17，对照受控 native write 则仍实际持有一个
  取消操作并在五秒预算用尽后返回进程退出 1 和独立清理诊断。Ubuntu 5,000 ms，
  Windows 5,001 ms，两个用例的 supervisor timeout 都为 false。Windows 的
  同步 pipe 解除场景实际完成 quiesce/destroy 并保留应用退出 17。
  [Ubuntu](../../out/qaplet-m3/46-e559-cleanup-linux/report.json)
  [Windows](../../out/qaplet-m3/46-e559-cleanup-windows/report.json)
- Node v24.21.0 以固定签名获取、同一路由受控输入执行计时器、文件错误字段、二进制文件
  流、stdio、自然退出钩子、强退出和普通未捕获错误。SDK Host 控制和物理回收由公开 C 断言及原生
  证据观测。 [Ubuntu](../../out/qaplet-m3/46-e559-oracle-boundaries-linux-x64/report.json)
  [Windows](../../out/qaplet-m3/46-e559-oracle-boundaries-win-x64/report.json)
- 两个 12,010 ms 的敏感性原件验证单应用 OPEN 协议。十个二次只读回放拒绝
  缩短、supervisor timeout、错源、错 loader、Windows 假 loader、错 argv、重开应用、
  缺清理、矛盾时长和坏摘要。 [敏感性](../../out/qaplet-m3/46-e559-replay-sensitivity-2/report.json)

## 只读入口

`python3 scripts/sdk_node_endurance.py verify-local-full --help` 说明显式选择两端四份独立
原件、source 和 handoff SHA 的入口。跨路径回放提供明确 `--path-map`。该入口单独核对
实际执行的本地 Full 工作负载，并保留 CI 身份为空。每平台 1,000＋100、其他原生平台、
实际 ARM64 64 KiB 和 M8 24h 门槛由各自合同核验。
