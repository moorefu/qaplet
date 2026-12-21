# M4.2 TLS 与 PSA 内存短测

本轮只改变可选 M4 Provider 的内部计量与探针。SDK ABI 1、JS 接口、加密配置、网络等待和依赖锁保持不变。

## 口径与所有权

- `src/tls_memory.h` 中的私有 `qaplet_provider_memory qaplet_psa_memory_snapshot(void)` 返回进程内这份 Provider 自启动以来的 `size_t live_bytes` 和 `peak_bytes`。统计成功的 `qaplet_psa_calloc` 请求，含对齐前缀。所有线程和 Runtime 共用一个峰值，不能按连接或 Runtime 分摊。静态区、分配器内部开销、栈、内核缓冲区和进程 RSS 另计。
- 计数锁只保护两个字段。申请成功、返回指针前增加，归还指针、实际释放前减去。零长度、乘加溢出、申请失败均不增加。锁内不调用 Provider、Runtime 或分配器。快照可跨线程读，与其他账本之间没有原子快照保证。
- `scripts/m4_provider.py` 已将 TLS、X.509 与 utilities 接到 `qaplet_tls_calloc`，PSA 核心及驱动走共享分配。同步 TLS 调用临时设置线程局部 owner，返回前恢复。释放按块头原始 owner 归还，和释放时的调用上下文无关。原生库看不到 JS 计量，故需在现有原生分配边界记录。无需引入 JS 操作。
- `qaplet_get_snapshot` 的 `native_current_bytes` 已含所属 Runtime 的 TLS/X.509 动态分配，沿用 `native_storage_bytes` 限额。JS Socket 的 `qaplet_tls` 结构也在该账本内，单次原生交换的结构在栈上。连接增量是原生总量的子集。静止时统计多实例总量可将各实例当前值相加，再加一次 PSA 当前值。不能把不同时间的峰值相加作为实测峰值。

## 复验

按 [M4.1 构建入口](../../scripts/m41/README.md) 在 Ubuntu 一次生成带 `--m4-provider --installer --check-builtins` 的 kit，Windows 核验并消费相同文件。使用新的输出目录。两端需要 Python、OpenSSL 和本机环回。Windows 用 `python` 替代 `python3`。

```sh
python3 -B scripts/m42/resources/audit.py out/kit out/m42-memory
```

`audit.json` 包含宿主、两个 APE 的 SHA-256、原生双实例检查、独立进程的交换计量及 CLI 增量。`exchanges.log` 保存协议结果，`tcp.json`、`tls.json` 保留 M4.1 的原始时序。私有 `tls-client.com --memory issuer.pem` 使用单独进程，使并发分配测试不污染握手峰值。双实例测试覆盖交错释放、跨线程 PSA 释放、无 owner、溢出、坏证书与限额拒绝。CLI 先预热一轮，再顺序建立 1、16、64 条连接，统一取消，核对两轮关闭后的原生账本。首次加载会保留模块等资源，因此用预热后关闭值作基线。

新版 audit.py 要求带三个网络计数器的集成 CLI（始于 5364e285）及同次编译的探针。旧版 55c0b7a7 只能用于下列独立实验，不具备新计数器验收资格。

## 资源分支历史实测与决策

2026-12-19，Ubuntu 22.04 WSL2 x86_64 构建一次完整 kit。CLI 使用 `55c0b7a7`，该分支之后只改探针、实验脚本和文档。第一次探针错误地假定取消不影响 Loop 的存储。停止在泵检查点生效时会走 `qaplet_application_shutdown`，同时释放 Loop 资源。修订后的 `66ef0916` 探针单独链接，使用同配置、未调用 TLS 的停止实例作为该分支的对照。其他分支与调用前的原生字节数比较。

| x86_64 宿主 | 构建 | TCP 64 条 | TLS 1 条 | TLS 16 条 | TLS 64 条 |
| --- | --- | ---: | ---: | ---: | ---: |
| Ubuntu | M4.1 | 13,312 | 42,075 | 673,920 | 2,705,280 |
| Ubuntu | M4.2 | 13,312 | 42,075 | 674,640 | 2,705,520 |
| Windows | M4.1 | 13,312 | 42,075 | 676,800 | 2,707,920 |
| Windows | M4.2 | 13,312 | 42,076 | 676,816 | 2,707,984 |

单位为 B，单轮空闲连接相对关闭状态的增量。本轮 CLI 两次关闭后均回到 517,652 B（Ubuntu）和 539,135 B（Windows）。每组都重新签发本地证书，不能把不同运行的小差值当作优化收益。CLI 样本只含 Runtime 计量。PSA 的独立探针结果不能当作 64 条并发时的进程测量。

- 同等 51 B 请求实际计入 67 B。两个实例交错配置与释放时，单实例的配置增量约 37.3 kB，另有 2,288 B 的 `qaplet_tls` 结构。上述增量包含初始化和握手前分配，不应与表中空闲连接直接相加。
- PSA 初始化后 1,932 B，独立 HMAC 导入、销毁密钥后 2,844 B。Ubuntu 另测 100 次仍为 2,844 B。固定 TF-PSA-Crypto 在 `core/psa_crypto_slot_management.c` 按需分配第一组 16 个易失密钥槽，解释了首次新增的 912 B。此后仍可能随同时使用的密钥数量增长。没有调用进程级清理来强制归零。
- 两端各 12 个独立进程的环回交换覆盖 TLS 1.2、1.3、ChaCha20、主机名与信任链拒绝、ALPN 不匹配、超限、截断、超时和取消。PSA 峰值范围均为 20,359–20,567 B，结束均为 2,844 B。正常 TLS 1.3 交换时，Runtime 原生峰值比交换前高 39,834 B（Ubuntu）和 39,833 B（Windows）。两端取消时原生账本均减少 74,752 B，与停止对照一致。
- 使用本次 Provider 的编译宏读取 Mbed TLS 4.1.2 `library/ssl_misc.h` 的缓冲区长度。收、发各 16,765 B，加两个前缀共 33,562 B，约占 64 条空闲 TLS 连接平均增量的 79%。`library/ssl_tls.c` 中 `mbedtls_ssl_setup` 分别分配两块。改为显式对齐的块头实测仍是 16 B。保留 16 KiB 双向明文容量。缩小入站容量会限制合法记录，出站容量还取决于握手消息大小，当前没有所有受支持组合的充分边界证据。未改变证书保留、校验、ALPN、协议、重试和截断处理。

限定于本地短测。未量化多线程锁竞争、持续高并发的共享峰值或长期稳定性。撤回时一并恢复私有分配器、原生探针与实验脚本，重新生成可选 kit。
