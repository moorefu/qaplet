# 20 自然完成对照与证据范围

最终普通 Ubuntu 供应产品为 `38cbadd7acb32c042a8d748327e1e18a3e83cb69`。供应工作流在主工作区 `out/qaplet-m3/20-sdk-38cbadd/workflow.json`，实际通过并回收。独立核对了 1,645 个 Git 文件、1,040 个 recipe 输入、823 个 SDK 组件、852 个分发文件及 851 个 ZIP 成员。两宿主实际消费同一份 CLI，runner 在启动前核对供应凭据中的 CLI 大小和 SHA-256，并记录固定 source、recipe、SDK 与镜像身份。

| 绑定对象 | SHA-256 |
| --- | --- |
| Recipe | `3d7c1d2811bf7bd48c689ee876e9dd1ac4adac12500d190a573273872aa85ed8` |
| SDK | `9a1096471fbc448b09eb594b1d40b3868e6634a15036fcaab14cec82673003af` |
| ZIP | `e9a3ebe1f1f73f6d9e555419688d983ad8b633437c0fd1c339213dbf7caf2032` |
| CLI | `7c789a63218403f4fe979d5a0f576f0d4c64ace1deaa0326faab0c9742dc7cab` |

主工作区 `out/qaplet-m3/20-differential-final-38cbadd/` 保留两宿主的实际命令、退出码与 raw 日志。Linux x64 与 Windows x64 的默认 profile 均通过 12 项并退出 0。独立 `--profile unsettled-custom` 均记录 `status=mismatch`、`comparison=mismatch` 与 `observation=expected_difference`，runner 均退出 1。两侧的 trace 都是 `before:-1:-1\nexit:-1:-1\n`，同宿主 Qaplet 与 Node 的实际 OS 退出码一致，Linux 为 255，Windows 为 4294967295。Qaplet stderr 为 `qaplet: UNSETTLED_ENTRY`，固定 Node stderr 为空。两宿主的编译能力 JSON 均与冻结矩阵一致。矩阵精确限定该差异的 case 与宿主，记录 `execution=fail` 并链接 [9a8afe3 输入绑定的差异记录](20-unsettled-custom-evidence.json)。

Ubuntu 能力生成检查及 12 项 capability contract 通过。先前同一 reporting 修整对 `9a8afe3` 的实跑在主工作区 `20-differential-reporting-9a8afe3/` 下单独保留。隔离的 runner 控制在本工作树 `out/20-differential-controls/`，给两个已结算用例注入异常的未结算标记后恰好两项失败，消去预期的 stderr 差异后记录 `unexpected_observation` 并退出 1，用其他产品供应凭据配对 CLI 时在启动前失败。受控证据独立保留。

与 `9a8afe3` 相比，两种架构的 SDK 各有 35 个归档成员，逐字比较只有 `capabilities.o` 变化。Recipe 仅矩阵、runner、生成的能力头与版本头发生变化。实际 C、CLI 相邻合同和受控 Core 执行各绑定其原始产品，见[来源与退出码复验](20-provenance-validation.md)。

最终索引为主工作区 `out/qaplet-m3/20-differential-final-38cbadd/evidence-index.json`，SHA-256 `4ecb74224de996eb9ce6cb882d1c83368ea86bc378c657cda16e48db9a637508`。其中 `linux/replay.json` 与 `win/replay.json` 记录完整调用，`archive-and-recipe-comparison.json` SHA-256 为 `f4d5bb8360d95d8a7368cd408d37db661b5a9031e8d6568b69d81103e134d9d9`。所有执行已回收。Execution 保持 in_progress，交独立复审与根接收。
