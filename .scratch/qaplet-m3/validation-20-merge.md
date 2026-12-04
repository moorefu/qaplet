# M3 第 20 票合入验收

2026-11-27，`codex/qaplet-m3` 以 `ffbe06d54f8269ee91b8ddc8d61dd17352867b50` 无快进合入。第一父提交为 `6794aa3268ba963122a5d984cabb120471b0ddc1`，第二父提交为候选 `8219c6021f3cc155a13320789a5a64754c9d1940`，合并树与候选同为 `78d95d4d89ce64b80d7179310d1e33ceccdd581f`。最终实跑产品 `38cbadd7acb32c042a8d748327e1e18a3e83cb69` 至候选仅有第 20 票及其[对照验收记录](20-differential-validation.md)两份 Markdown 差异。完整合入差异通过 `git diff --check`。

## 独立审查

重新验证 `out/qaplet-m3/reviews/` 下 `20-c047321`、`20-finish-unsettled-rereview`、`20-9a8afe3-composed`、`20-9a8afe3-raw` 和 `20-38cbadd-reporting` 的十份轴材料。最终 `20-38cbadd-reporting/review.md` 的 Standards 和 Spec 均零发现，SHA-256 为 `0a7438a79ed49a2be29247019de8d82d35e7e610d2a70af0c7590e75c78a6e0d`。两轴 `packet.json` SHA-256 依次为 `83d3aeb724659626ef18a21f8cf2032b94cb169396c3d3ef71983986c60e3124`、`051de9269fa59e57195cdbd51dd6ce1804bac1597079ab1a3027b6cd8fc4eb53`。

前两轮发现及实际红本保留在各自目录。`20-9a8afe3-composed` 的产品路径、应用退出码和先发 stop 原因经复审，`20-9a8afe3-raw` 的原始输出核验覆盖两宿主 settled／pending 的带类型化错误钩子。最终轮补齐了报告器的负向诊断断言、已知差异的实际 `mismatch` 和非零退出、以及运行前供应身份校验。见[早期验证](20-validation.md)、[审查修整](20-review-fix-validation.md)和[退出码复验](20-provenance-validation.md)。

## 运行证据

最终普通 Ubuntu 供应为 `out/qaplet-m3/20-sdk-38cbadd/`。冻结 recipe、SDK、ZIP、CLI APE 和 pinned 输入身份由[最终执行记录](20-differential-validation.md)列出。主工作区重新核对 `20-differential-final-38cbadd/evidence-index.json` 的 SHA-256 `4ecb74224de996eb9ce6cb882d1c83368ea86bc378c657cda16e48db9a637508`，并复核索引、实际报告、进程输出和同字节 CLI 的绑定。

| 目标 | 普通 profile | `20-unsettled-custom` | 同宿主实际 OS 退出码 | 编译矩阵 |
| --- | --- | --- | --- | --- |
| Ubuntu WSL x86_64 | 12 项通过，退出 0 | `mismatch`，runner 退出 1 | Qaplet／Node 均 255 | 一致 |
| 原生 Windows x86_64 | 12 项通过，退出 0 | `mismatch`，runner 退出 1 | Qaplet／Node 均 4294967295 | 一致 |

单项的 Qaplet 和固定 Node trace 均为 `before:-1:-1\nexit:-1:-1\n`。Qaplet stderr 为 `qaplet: UNSETTLED_ENTRY`，Node stderr 为空。该宿主及 case 范围内的实际差异记录为 `expected_difference`，矩阵按 `partial` 和 `execution: fail` 引用[输入绑定记录](20-unsettled-custom-evidence.json)。

先前 `9a8afe3879c7a1bfc738b803e1c9ed0e76c7f37d` 在两宿主各通过 77 项 CLI，索引 SHA-256 为 `f9b1067cb967f854629bb87892ef32f1c8928d496516096156b8ef9dea4b1219`。公开包外 C 在 `0a9da6c203ca0f368e8370398832a215ce9ea581` 两宿主各通过 34 项。Ubuntu 受控探针用真实外部线程在指定 checkpoint 前发布 stop，分别保留旧红本和通过原件。实际 owner 领取、Promise 与完整检查点、持有中的 worker，以及 close／quiesce／destroy 的结果见[运行边界](20-validation.md)和[复验记录](20-provenance-validation.md)。外部 producer 与最终 idle claim 的特定非受控时序待实测。输出排空由第 30 票组合验证。

`9a8afe3` 到 `38cbadd` 的 x86_64 和 ARM64 SDK 归档各 35 个成员，仅 `capabilities.o` 字节变化。归档和 recipe 对照报告 SHA-256 为 `f4d5bb8360d95d8a7368cd408d37db661b5a9031e8d6568b69d81103e134d9d9`。历史运行成绩继续绑定原产品。ARM64 证据范围为构建、链接与归档字节。

## 主工作区核验

1,040 项 recipe 输入与冻结供应、产品和候选 Git blob、合并 index、主工作区逐字一致。Ubuntu 检查前另确认 187 项非 recipe 文件的工作区原始字节与 index 仅有 CRLF／LF 差异，保留其原字节。验证子进程临时采用 `core.autocrlf=input`，保留逐文件摘要。

Ubuntu 22.04.5 WSL x86_64（4 KiB）通过预检、执行上下文核对、统一输入锁 resolve／audit、QuickJS 离线源码验证、process 嵌入与能力生成核验。12 项能力合同、16 项输入锁合同、15 项 Oracle 合同和 2 项 Node 验收环境合同通过。另有 2 项 Oracle 合同按原件和工具前置条件显式跳过。11 条检查命令及外层启动器均退出 0 并回收，复用既有普通供应产品。

| `out/qaplet-m3/20-merge-38cbadd/` 下的收据 | SHA-256 |
| --- | --- |
| `premerge.json` | `0a0dd1ad051cb937affd133f4206ce11d55a62e5bb85a5bea4581ce47b32037e` |
| `merged.json` | `4132818183179f7dde301e523fe8b47c3ab15f5cb9daf9f546ec92d944e33b70` |
| `ubuntu/validation.json` | `a3845d4cb31592f9e2c6e4a77e3e1a576e588564c87f97972da3bee6f23311d7` |
| `ubuntu-launch.json` | `9fbe4b335e4350d81c2c1cdbee7cbf37f8b29ce02ff668e38fd8fe3dacbe9c59` |

本票声明的本地范围 `local_complete=true`，Execution 为 `completed`，Status 为 `ready-for-agent`。第 21 票直接前置已满足。正式 M3、其余原生目标、实际 64 KiB 页、耐久、严格证据、独立 M2 欠项及发布门禁待验，`formal_complete=false`，`release_ready=false`。
