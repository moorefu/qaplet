# 第 21 票复审跟进与固定供应验证

独立复审覆盖 `041eb7c…6883c40`，见[本轮复审](review-21-23-27-continuation.md)。跟进以 `26bdfd8745b3ca21a2827bfc24816bf722edbd70` 冻结。Node process 使用具名私有退出和异常钩子。能力条目注册四条拒绝事件复现，绑定[原供应的本地对照](21-capability-evidence.json)，并为未执行目标保留 `not_run`。

## 供应

Ubuntu 22.04 WSL x86_64 构建，实测页大小 4 KiB。使用仓库根物理 `.cache/`。在 `out/qaplet-m3/21-sdk-review-followup-26bdfd8/` 保存供应和命令原件，重核 Git、供应快照、候选工作树的 1,064 项配方及 863 个唯一 ZIP 成员的摘要和 CRC。

| 对象 | SHA-256 |
| --- | --- |
| SDK 配方 | `1e263fdb80d56371042135ec5254ba5e4f72b6a925f68e70369b0abfb9aa1121` |
| SDK | `56835a1806a1d6b5e3ec58970fadf8e8382bc987c853ce5afe50a748d082bd9c` |
| SDK ZIP | `1274e73ea7c4ba6684e02484378b84bfe672b09bb70f80ef4923353c950a6ec2` |
| CLI APE | `40e42ac68d8398de2f83fdc5ed60bee65faa975da3a9b1adbdc406cf513f3a3d` |
| 供应收据 | `62188d3e88781cb4e806207778606eebb996563c00edc2b4e186a5872cd0a594` |

## 本地执行

Ubuntu 和 Windows x86_64 消费同一 CLI，各匹配 6 项仓库 fixture 和 32 项保留 fixture 的固定 Node v24.21.0 结果。另外每端通过 6 项能力及不支持选项负测、13 项检查点、28 项强退出及 12 项自然结束回归。Ubuntu 的 process 嵌入生成检查、能力生成检查及 12 项能力合同通过。

Ubuntu 编译同一 SDK ZIP 的包外 C APE，两端各通过 10 项公开用例和另行链接的 3 项受控故障用例。真实 worker 持有的负例在 Runtime close 之后仍计 1 项 operation、2 字节数据及 1 个 worker。零时限 quiesce 未完成，destroy 返回 BUSY。释放门闩并实际退役后各项归零，destroy 成功，待交付拒绝事件和退出回调保持静默。

原始执行和核验收据位于 `out/qaplet-m3/21-followup-validation-26bdfd8/`。其中 `root-replay-audit.json` 的 SHA-256 为 `7508564b99a59e16b55c1254dfe23f838acdb1e9aa2d266802551bc9d9e8a92a`。早期供应、原复审反例及过往成绩继续绑定各自来源。其余原生目标、实际 64 KiB、耐久及正式 M3 门禁仍待验。
