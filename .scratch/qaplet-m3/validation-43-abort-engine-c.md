# 第 43 票 Abort 引擎首因与受控保留验证

2026-12-02，Ubuntu WSL x64 以原 93dc 供应 SDK 构建两份包外 C 消费镜像，Windows x64 直接执行同一组镜像。两端在各自的原生路径上通过两项合同。两种 Darwin 和 Linux ARM64 已接入原生调度，执行结果保持 `not_run`。第 43 票仍为 `in_progress`。

| 目录用例 | 公开观察 |
| --- | --- |
| `06-real-engine-memory-first-cause` | 原 `failed-host.mjs` 在 12 MiB 引擎限额内先注册实际 listener 和 timer，再施加堆压力。原 SDK Host 核对 `QAPLET_MEMORY_LIMIT`、Core FAILED、再次 stop 后的同一终止首因、无后续用户回调，以及 listener、timer 和引擎存储退役。最终 close、quiesce 和 destroy 均通过。 |
| `06-controlled-engine-retention` | 原 `retention-probe.mjs` 在单列的 GC 镜像中使用 WeakRef 核对已观察信号的保留、无观察关系与循环的收集，以及移除／完成后的释放。原 SDK Host 核对活跃期间的 listener／timer 快照和最终资源退役。GC 镜像仅链入原 `sdk_node_abort_gc.c`，包装 `JS_ExecutePendingJob`。 |

两项保留原 C 和 JS 字节、监听器与 timer 限额，以及 30 秒进程看门狗。`abort_engine_c` 的两个证据种类分别为 `controlled-engine-memory` 和 `controlled-engine-gc`。归档的 `b79610e` 普通 `abort_c` 证据另经当前读取器复核，两端各计八项。受控 GC 结果的适用范围为指定引擎条件下的生命周期。

## 供应和执行身份

读取器提交 `662047fd8f64b63a57d79c23e8c204fce9ad64a1`，tree `5a340c5aa58e852ba61f75c92e65c7a5998d93b5`，基线 `41549a9d2235699fca309130f6729ddfb438e7b4`。实际 SDK 生产提交为 `93dc8bf145eae88d0050cd2349c64a35b6b2777d`，tree `a8dff433b68fbe4ab72a96a4ae7792d198f3f5a4`。副本逐字保留原 SDK 生产报告、ZIP、公开头、两种架构的静态库、CLI 和 x64 加载器。Ubuntu 用原生产 checkout 为副本生成新的本地 handoff，后续读取器从副本链接夹具。原 SDK 生产配方的 1,230 个文件中，只有 `scripts/sdk_guest.py` 与读取器工作树不同。两个实际 C 编译输入、两个 JS 夹具及公开头的原始字节与原 SDK 密封 ZIP、生产配方和两个 Git 提交匹配。本次是 93dc SDK 本地验证，候选 SDK 及本轮 GitHub Actions 原件待取得。

| 输入 | SHA-256 |
| --- | --- |
| SDK recipe | `ad7a688f564edf2b1317067bf0abc2adef94dfe405e24b8ade52cbd09f803b5a` |
| SDK | `7cadd74b8db383a642de8de5d755e9208debd3d4ff9f635fdebcde26c768a4d5` |
| 原 SDK ZIP | `d279dd0001957bf9125a9146ab39c47d4088c88fd8828de0921c1b1c331e0910` |
| 无包装 C APE | `8d79019741ac4bb6215a156b239cfc61c527a80bfa0e7a08db63813f5a921e37` |
| GC C APE | `42bd823f0cebf0c8d240ce5d335a2db5f1e4282df5bf52739df670217a03b064` |
| 本地回读原件 ZIP | `2271f639ba05af32280afb1f72ecde99b4125170eccc2fe30af49fd1bb0ae8e5` |

## 对照和回读

- 新路由落盘前，读取器回归记录内存首因未计分。旧入口 `sdk.py node-abort-consume` 从原 93dc 供应在 Ubuntu 实测 14 项通过。
- 两端以无包装的同一 C 镜像运行完全相同的 retention fixture，均在 `unwanted signal/target retention` 处失败。两端以原密封 `close-host.mjs` 运行内存模式的负例，实际入口返回 `QAPLET_OK`，被 `QAPLET_MEMORY_LIMIT` 断言拒绝。
- 原件 ZIP 在 Ubuntu 与 Windows 各自解包，仅按显式路径映射读取两份原生收据、两种架构的 SDK 静态库、原 C／JS 输入、编译链接和审计记录，以及三个实际标准流。两端均只取得选定的两项分数，其它目标保持 `not_run`。Windows 回读分别拒绝刷新摘要后增加 stdout、将 GC 改写成普通 scope、以同供应无包装镜像替代 GC 镜像。恢复字节后重新回读通过。
- 首次旧入口执行缺显式源缓存，第二次使用主工作区物理缓存完成。早期本地重新封装的 runner 给链接提供重复 cwd 参数，在实际执行前失败并保留原件。最终助手仅给 APE 审计提供原生产 checkout 的默认 cwd，编译与链接仍在包外目录执行。原 93dc 公共 SDK 字节逐件复核。

[原件 ZIP](F:/qaplet-m3-build-work-20261201/m3-abort-engine-retirement-proof/originals.zip) · [生产与消费身份](F:/qaplet-m3-build-work-20261201/m3-abort-engine-retirement-proof/source-and-payload-identity.json) · [Ubuntu 回读](F:/qaplet-m3-build-work-20261201/m3-abort-engine-retirement-proof/artifact-only-linux-positive.json) · [Windows 恢复后回读](F:/qaplet-m3-build-work-20261201/m3-abort-engine-retirement-proof/artifact-only-win-restored.json)
