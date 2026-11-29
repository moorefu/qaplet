# 31 · util 与真实 console 验证

首个公开 CLI tracer 固定在 `b9e690761d7716e27cba4a1aaf9cb301ca01a205`，fixture SHA-256 为 `1295bc4c234987bb8f10cb7fef2fa0b1d5ae2118563f7c4ddd0d1bddf612438e`。旧供件 `4330f46` 的原始红测位于主仓库 `out/qaplet-m3/frontier-sdk-4330f46-31-oracle-red/linux-x64/report.json`。固定 Node 退出 0，旧 Qaplet 退出 1，缺少结果文件及预期 stdout、stderr。

实现提交为 `ddad0ef9428869e8a742a8474ae60b9a540c81de`，供件提交 `493513f13b83ccfbb3d1feff21276c5c44335e82` 已合并集成基线 `7bbff4af46195baf5c5c16d799e5b457e14712cf`。两个宿主重放同一 CLI 字节。Ubuntu x86_64 WSL 实测页为 4096 字节。

## 固定输入与原件

Ubuntu 供应工作树为 `/mnt/c/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129`。实际缓存是 `/mnt/d/Workspace/dairn/qaplet/.cache`。下文所有以 `31-` 开头的报告目录均在该供应工作树的 `out/` 下。

```sh
python3 -B scripts/dev.py build-sdk --source-ref 493513f13b83ccfbb3d1feff21276c5c44335e82 --output-dir out/31-sdk-493513f
```

| 供件 | SHA-256 |
| --- | --- |
| SDK recipe | `e5f2e227d9d723bd689fe22c1f88d4314b8b3e0c722d026317cf50f52a29ce51` |
| SDK 聚合 | `5572e4cba3ba428c18506d3e687f338e253db878999d557c21a8a0dacbc1e945` |
| SDK ZIP | `297855f2f9c7069cea67fa525dc2368027e47b496fe7c74931a24ec3a262f7d0` |
| CLI APE | `0450d06e977135ebeb67fb457ba055e7a1351a247fa53b8f4ca5ce4550a1d268` |

`31-sdk-493513f/workflow.json` 及 `sdk-build.json` 记录实际命令、锁定输入及原始日志。ZIP 包含 918 个成员，17 份声明的引用闭合。外部 C runner 在 Linux 校验原 ZIP、解包身份及运行后身份，仅从解包路径取 C 文件、公开头与静态归档。本轮案例没有 npm 执行输入。

## 公开 CLI 与 SDK 结果

| 结果 | 原始报告 |
| --- | --- |
| Ubuntu 固定 Node v24.21.0 对照 5/5 匹配。覆盖常规文件输出分流、七个 util 方法、导出身份、颜色与 VT、Promise 顺序、真实慢管道和两个真实断管分支。 | `31-sdk-493513f-util-console-suite/linux-x64/report.json` |
| Windows 普通进程上下文固定 Node v24.21.0 对照 4 个匹配，原慢管道 fixture 结果保留 mismatch。补充 fixture 中两端均退出 0，stdout 字节匹配。Node 记录 `ready,return,callback`，Qaplet 记录 `backpressure,return,drain,callback`。 | `31-sdk-493513f-util-console-suite-ordinary/win-x64/report.json`、`31-sdk-493513f-windows-pipe-policy-suite-ordinary/win-x64/report.json` |
| Ubuntu 和 Windows 各通过 6 个运行案例。覆盖低配置 UTF-8 拒绝与每侧和实例队列预检、默认 1 MiB 边界、安全诊断、受控 stop/close 物理退役和实际 malloc NULL 首因。两端消费相同的 Ubuntu 链接 C 应用、SDK 和 CLI。 | `31-consume-493513f/report.json`、`31-consume-493513f-windows-ordinary/report.json` |
| Ubuntu 既有 stdio 4/4、Stream 组合 3/3 原始对照通过。 | `31-sdk-493513f-stdio-suite/linux-x64/report.json`、`31-sdk-493513f-stream-composition-suite/linux-x64/report.json` |
| 能力生成与 12 项合同通过。封存类型在 TypeScript 6.0.3 应用声明检查通过。启用完整库检查时，`node-buffer.d.ts` 的既有 TS2430 保留在相同报告中。 | `31-sdk-493513f/util-types.json`、`31-validation-tools/util-types.mts` |

stdout 与 stderr 各走 Runtime 的映射 Writable。默认文本 1 MiB 包含 console 的换行。实际 OS 慢管道和 EPIPE 使用原始捕获。包外 C 在低预算下观测两笔 10 字节的已接受写入、恢复后的空队列及关闭后清理。受控写入分别验证 stop 和 close、`WAIT_TIMEOUT` / `BUSY`、释放线程后物理退役。受控 malloc 返回 NULL 产生 sticky Memory 首因。普通格式化可调用应用的 `toString`，由其抛出的 Proxy 在短 SDK 诊断内未执行 getter 或 trap。

Windows 受限上下文的同一 CLI `--version` 超时。普通上下文同一摘要退出 0。启动对照与可复现 runner 位于 `31-validation-tools/`，原受限 CLI 尝试保留在 `31-sdk-493513f-util-console-suite/win-x64/report.json`。

能力矩阵标记选中子集为 partial。`node:console`、`Console` 构造器、额外全局方法和 `inspect({},{showProxy:true})` 继续按各自缺失或拒绝合同处理。任意值类型和多行 inspect 排版、TTY 色深、其余正式平台、64K 和耐久范围保留待验状态。
