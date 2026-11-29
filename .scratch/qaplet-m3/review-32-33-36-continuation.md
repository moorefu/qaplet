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
