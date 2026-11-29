# 45 · 实际 Linux ARM64 / 64 KiB 验证

## 固定供应与执行身份

- 产品提交 `e559ef433e78275b27721786c6f25191239d3f6b`，SDK recipe `54658bc72ced0b44a0125c9a69a3614170cfbbf697ce86ebe89f661a57219746`。消费 [42 原件索引](../../out/qaplet-m3/42-relocated-c-e559ef4/handoff.json) 的 Ubuntu 发布 SDK ZIP、CLI 与包外纯 C Host。ARM64 ELF loader SHA-256 `255583cb792109859388afc600366c8e048a07c68cb81a23e97846cd0837a74d`，Nightly provider ZIP SHA-256 `f2f984d3a9790674fc0da11c1c00a32d4fe3f8dafde99af74b0c6dc24a2a16cf`。
- Linux 正式原生 ARM64 目标继续由 43 记录。此处使用锁定完整系统 QEMU `virt-6.2`、Cortex-A72、单线程 TCG、RAM only、无网卡。guest 每次独立读取 Linux `aarch64`、`6.8.0-147-generic-64k`、`PAGESIZE=65536`、`PAGE_SIZE=65536`、`smaps KernelPageSize=64 KiB`。外层监督宿主为 Linux x86_64 WSL2 / 4096；guest 计时为这一配置实测值。
- 固定 Node Oracle v24.21.0 原版 Linux ARM64 tar.xz SHA-256 `6ad1325edbdb5649c379b75a237147a666c95d4f9ae8d340fef2d1575d289ad2`。三项 profile flags 来自 lock。Oracle 原包签名和 Ubuntu ARM64 动态库签名分别取证，Oracle 运行另测其 `aarch64`、kernel、65,536 页大小及 Node 运行身份。Node/npm 不进入独立产品合同 guest。

## 生命周期及混合资源

| 验证 | 原件与范围 |
| --- | --- |
| 单进程 lifecycle 1000 | [严格重放](../../out/qaplet-m3/45-lifecycle-single-e559ef4-v2/verified.json)，同一 PID/TID 110 完成 1000 次加三次 warmup，实测 1243.992 秒，FD/thread 固定 6/1，逐次检查 application result、close、quiesce、destroy 和 native 退休。 |
| 独立分批 lifecycle 1000 | [严格重放](../../out/qaplet-m3/45-endurance-groups-e559ef4/verified-batches.json)，20 个进程各 50 次及独立三次 warmup，全部读回相同 FD/thread 6/1。单进程证据在上一行。 |
| mixed 100 | [严格重放](../../out/qaplet-m3/45-endurance-e559ef4/verified-mixed.json)，真实加载/取消/错误 34/33/33，另有三个 warmup，耗时 288.176 秒。同一原始双命令的 lifecycle 探索在 300 秒得 137，保留为失败；下一条 mixed 命令独立关闭、退出 0，sealed journal 两条均校验。 |
| 包外资源 C | [公开 mixed Host](../../out/qaplet-m3/45-mixed-contracts-e559ef4/verified-v2.json) 验证实际文件和 stdio 字节、原生子进程、共享操作/数据额度及完成/清理。受控持有 worker、强退出/首因和 close-at-barrier 的路线在记录中标明。 |
| 包外 checkpoint C | [锁定 guest 原件](../../out/qaplet-m3/45-checkpoint-contracts-e559ef4/guest.json) 验证 19 条公开 Host 合同，覆盖 budget 累计/精确边界、首因、active 交付账本、held worker、复用与 64 KiB I/O；受控分配器和引擎探针在此范围外。 |

两类 endurance 复用 46 的独立公开 SDK Host 和 `verify_logs`，正常完成用可核对的 Node 入口、OS baseline、原生 retirement 和退出计数签发。单进程一次性 opt-in 内层 3400 秒、QEMU 外层 3500 秒，普通 300/900 秒上限继续有效。首轮专用 watchdog 在宿主诊断采样器的 900 秒设置处拒绝，未启动客体；重跑将采样保持在前 900 秒，工作负载实际时长由原始 Guest 单调时钟记录。

## 公开 CLI、纯 C 和 Oracle

[产品/Oracle 严格差分](../../out/qaplet-m3/45-oracle-arm64-v2/verified.json) 在独立全系统客体运行同一 21 个原始文件，覆盖真实节点包条件、模块 URL/缓存、CJS/ESM 同步与 TLA 边界、Buffer、EventTarget、FS 与路径、Readable/Writable、流组合、checkpoint/timer 顺序和强 exit。强 exit 三条实测退出码 32、35、55。文件输出从 guest 原件解封后比较，实际错误字段/优先关系由同一 fixture 断言。产品另外验证能力 JSON 与发行矩阵一致，以及六条外部纯 C 接入路线中的有效字节、停止首因、ABI/未配置/不安全真实管道拒绝和物理关闭。

早期产品合同第一次失败包括 Runner 误用普通文件而非 FIFO、Readable 输出参数遗漏和 Writable 缺入口；第二次的 Writable driver 写宿主 native FD 1，产品 logical FS 明确不接管该 FD。最后一轮采用仓库已确认的公开 Writable 生命周期 fixture 和命名文件副作用，保留旧失败，固定供应产物始终相同。

## 重放入口

`scripts/m3_guest_node.py` 导出并只读重放锁定 guest CLI、外部 C、原版 Oracle 和 endurance 原件。`scripts/m3_guest_node_resources.py` 处理 mixed/checkpoint Host。`scripts/m3_guest_node_platform.py` 运行实际 POSIX 与原版 npm 应用的独立后端检查。`--paths` 可显式传入已有 `{ "path_mappings": [{"source": "原前缀", "root": "当前根路径"}] }`，发行物、fixture、实际 raw stdout/stderr、启动命令及 guest 前后 SHA 仍逐项核验。可选平台 Console 始终由其原生目标单列。
