# M3 第 32、33、36 票候选续审

## 32 真实终端

冻结源码 `d8d765d` 的 Linux CLI 真 PTY 四项通过。Ubuntu 从该封装 SDK 链接的包外 C 在 Linux 通过八项，在 Windows 原生 Console 通过十项。Windows 另通过真实 ConPTY 的字节分块、标量分块、raw Ctrl+C 和原生 Console 键盘记录。当前候选证据在 `codex/qaplet-m3-32` 的 `.scratch/qaplet-m3/validation-32-node-tty.md`。

独立 Windows CLI 的运行前模式为 503，运行后读取为 511。最小 `--version` 也触发同一变化。这条路径在任何 Qaplet Runtime 创建前就已执行。固定工具链的原始 sidecar 显示 `WinMain` 在调用本地 `WinInit` 前读取标准句柄。后者经 PE 导入项设置输入／输出模式及代码页。嵌入 SDK 恢复宿主进入 SDK 时的实测模式。第 32 票继续验证可在 Windows 启动边界保留并恢复进程进入前的值，正式接收待此负向回归处理。

## 33 与 36 独立复审

已验证两轴材料位于 `out/qaplet-m3/reviews/continuation-20261129/after-30/`。固定基线 `f737f13`，分别审查第 33 票 `bb5c852` 和第 36 票 `1a699f2`。Ubuntu 的固定制品与 Windows 对照仍绑定各自源码。实际原件在 C 盘临时供应工作树的 `out/33-sdk-bb5c852` 和 `out/36-sdk-7e02d56`。

- 第 33 票用公开 `rl.write('ok\n' + 'x'.repeat(65537))` 复现拒绝前已交付 `ok`。固定制品报告 `ERR_QAPLET_LIMIT`，之后可交付 `recovery`。B20 要求本次拒绝不接收输入。反例和原始 JSON 位于 `out/qaplet-m3/frontier-next-tracers/33-write-admission.*`。
- 第 33 票既有包外 C 证明输入已提交、stop／FAILED 后监听释放和 close 后最终 quiescence。复审补项是保持实际执行路径被持有，观察非阻塞 quiesce 与 BUSY 后，再放行并验证实际退役。
- 第 36 票 Windows 路径先查找 exe，再进入共用进程字节额度预检。缺失 executable 的超限调用可能先交付 ENOENT。补测低公开额度、直接路径限额及拒绝时的通道。
- 第 36 票既有 C 负例证明存活的 unref 子进程仍占槽，普通终结覆盖自然完成、显式退出、stop、FAILED、close。复审要求补证 shutdown 退回逻辑结果后，原生 helper 尚未退出时的保留额度与 BUSY。

## 合同回归

2026-11-29，Ubuntu 临时供应 checkout 运行 `74eef38` 的 `tests/contracts`。执行 533 项，247 项 skip，8 项 error，涉及 Full Rerun 收集及 StartupReuse 的本地测试等待超时。原始日志位于临时 checkout 的 `out/contracts-74eef38.log`。该成绩不作为当前组合的正式回归通过。

从 Ubuntu 原生临时文件系统和独立测试缓存执行的 `d71a177` 合同通过 533 项中的 285 项，跳过 248 项。共享缓存中 Full Rerun 的合成制品标识重复，在 M3 之前的 `679061c` 也能复现。日志位于 `out/qaplet-m3/reviews/continuation-20261129/` 的 `contracts-ci-full-679061c-baseline.log`、`contracts-ci-full-74eef38-detail-c.log` 和 `contracts-d71a177-independent-store.log`。

## 31 32 33 36 组合候选

`001148a` 构建在 SDK 编译清单解析时退出。修复 `f2efdb0` 后，编译输入的 38 项包含两侧父提交的完整并集。后续 `30e6a94` 在 Ubuntu 完成固定供应和包外实例验证。该候选独立保存，仍在修复审查发现。供应工作树的 `out/31-32-36-sdk-30e6a94/{workflow,sdk-build}.json` 记录固定源码与工具链。普通包外 C 通过 108 项，受控包外 C 通过 25 项，原件分别在 `out/31-32-36-package-30e6a94-linux/report.json` 和 `out/31-32-36-fault-30e6a94-linux/report.json`。

旧混合首因探针在第 36 票之前的供应 `063ef2b` 及修复供应 `be12fc2` 都触发第 44 行失败。在前者进行的独立诊断显示终止首因是 STOPPED，原夹具只观察的 `malloc` 未消费注入。让已包装的 `malloc` 与 `calloc` 共同消费一次注入后，实际分配拒绝发生，STOPPED 首因和夹具的八项检查通过。修复 `2a79474` 的整组结果已从 `30e6a94` 封存 SDK 重取。诊断原件位于 `out/qaplet-m3/reviews/continuation-20261129/aggregate-boundary-{observe,calloc}.json`。

`30e6a94` 隔离缓存的 Ubuntu 合同运行 537 项，跳过 248 项，其余通过。系统 C 启动烟测通过。原件为 `out/qaplet-m3/reviews/continuation-20261129/{contracts-30e6a94-independent-store,bootstrap-30e6a94}.log`。第 32、33 票的接收分别记录在[终端验收](validation-32-merge.md)和[非终端 readline 验收](validation-33-merge.md)。

- 第 31 票的旧 `inspect.compact` 把数值 0、1、2 均作为 true。固定 Node 与上一供应的输出比较位于 `out/qaplet-m3/frontier-next-tracers/31-numeric-compact*`。
- 第 36 票在共享事件监听器额度耗尽时先接受子进程，再抛出同步 `ERR_QAPLET_LIMIT`。POSIX 网关同时需核对继承受管 pipe 的共享非阻塞标志。终止路径的受控验证需要区分 Context close 前的原生活动与最终回收。

固定供应 `ef332b1` 完成上述修复的组合复验。最终候选、修复材料以及两端实际执行的身份和结果见[第 31、36 票合入验收](validation-31-36-merge.md)。
