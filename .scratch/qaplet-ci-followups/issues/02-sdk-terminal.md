# P1 排查隔离环境中的 SDK 终止超时

Status: needs-triage

[同步分支的 Push](https://github.com/moorefu/qaplet/actions/runs/51909312912) 中，Linux x64 的 `packaging.sdk_external` 已打印终止通过记录，`qaplet-process-host.m2-process-js-terminal` 在 30 秒后仍超时，退出码 -9。原始 stdout、stderr、跟踪和判定在同一次 evidence-bundle 内。对应 PR 运行 51909317262 成功，不能替代失败样本。

同一 SDK 用Ubuntu 对照后，仅在外部 SDK 上关闭 strace 的 seccomp 加速，保留完整跟踪。若再次出现，区分进程退出、管道关闭、子进程回收和采集器退出。保留超时失败和实际退出断言。
