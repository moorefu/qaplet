# M3 第 18 票合入验收

2026-11-27，`codex/qaplet-m3` 以 `d24c06ec2ce37015bfa9f247ebf7314ce7c15ab4` 无快进合入固定候选 `12f200d3d3278502149a1ea9656f99d0feb58d33`。合并第一父提交为 `f78d8c5308f545818c931c9061bdf0c6f65719f4`，第二父提交为固定候选。合并树 `c3d74cb14d1f55beb82e049e8665d6c5bf0bf1a3` 与候选相同。主工作区 746 个 recipe 文件及两个生成头逐字节等于候选 Git blob。父规格、设计、覆盖表、ADR 及 15 的领取记录通过合前合后核对。

## 独立审查和原件

根聚合为 `out/qaplet-m3/reviews/18-12f200d/review.md`，SHA-256 `d9f6af826456b4557fa07cac512e66e28405918d23492599482a69f917d7a921`。在 18 工作树复核了 `out/qaplet-m3/18-review-repair-12f200d` 的两轴材料、固定 base/head 和摘要。Standards 为 0 actionable、0 规范违反。Spec 为 0 P0/P1/P2，P3 见下。本次独立审查为静态检查。

| 原件 | SHA-256 |
| --- | --- |
| Standards `packet.json` | `b1b7092c4013066aafbb7d1086c507e26fd44de8fc1c0b01c1b0bc68e26204ec` |
| Spec `packet.json` | `fa24911f35072cb8416e88658f8f9888a3a86512a93507c968f244681b3549a9` |
| 18 工作树 `18-review-fix-validation-1a49257/verified-evidence.json` | `7de6b3e7b211efe0729f540c744c7b40972ea00ebae7a87466d0f8bcc8abaec1` |
| 18 工作树 `18-final-fixed-byte-consumers-v2/candidate-proof.json` | `c5e820c30f285b49a080b7e7f750b34aa882f95d06df83af4c6e4d8d5a892294` |
| 主工作区 `out/qaplet-m3/18-merge-12f200d/ubuntu/validation.json` | `43483f9cebbde928c54f441c8baf88913f020caabcac8c5ee6c606c26be3b79b` |

合入前只读重放原执行绑定和候选证据核对，重算结果分别与两份原件相同。包外 C 编译报告、封存 ZIP 中的公开头与归档库、消费者 APE、实际 CLI/fixture 及双宿主报告按摘要核对。[实施检查点](18-progress.md)和[能力证据](18-capability-evidence.json)记录命令、固定 Oracle、较早失败及普通 OS/受控故障的范围。合入收据和常规文件 stdio 位于主工作区 `out/qaplet-m3/18-merge-12f200d/`。

## 实际执行和合并主入口

Ubuntu 供应源码 `1a49257abea3667a22e8327646dd088843b56c35`，recipe `a75798042ee50209a3613cd804ef3dce6b6e6aaad0ae2e5b82b68199f2568244`，SDK `0ab48f56bd0c1e4012d68cf55c6de748afafcc9cd8ab100ade5055a45596189a`，ZIP `4a297f0848261fa9ad88d99b15d3b25f283eb950c39bc06b6bedd5c5f7e497c0`，CLI `601e7c6e352eaf1ce3c71fe89f8e07f07406a5081b71e6b979dae09f7cce29de`。沿用锁定引擎兼容身份 `cc004c7c338c7e96079f339d016b2f5e2166f00f4da3840feca21f5b4c7108d2`。npm 输入不适用。

- Linux x86_64（Ubuntu WSL）与 Windows x86_64 各通过 21 项包外公开 C 用例、四项固定 Node v24.21.0 CLI 对照，覆盖双 driver 共享账本、100000 上限、实际 31 秒级等待及 Host 停留、独立检查点、总期限、旧 M1/M2 绝对期限和 performance 同对象。分别保留 owner JS/同步 native/GC 计量和受控时钟故障。Held executor 保持容量占用及 destroy BUSY，实际退出、join 与 native quiescence 后才核验资源退役。
- 后续修订使用同一封存供应。两端各通过九项针对性包外 C 用例（三项普通及六项受控），包括 ABI/POD、总期限前 stop、长 Host 停留与首因竞争。更新的 CLI 长等待固定 Oracle 对照以及 Qaplet 专属缺失接口用例在两端通过，分别验证有限时钟样本、缺失 `PerformanceObserver` 的导出错误及缺失 `performance.mark` 的调用错误。
- 候选 `12f200d` 的 Git 字节派生 recipe 为 `9c6f4489058f7766da5de05e745666ecbfc75bf01ccc7b9265cf2246e4aef92f`，静态验证通过。该 recipe SDK 构建 status 为 not_run。取自候选的后续 fixture 和包外 C 消费者保持各自实际字节身份。
- 合并主工作区在 Ubuntu 22.04 WSL x86_64（4 KiB）通过 `dev.py preflight`、`dev.py context`、`capabilities.py --check` 及 `test_capabilities.py` 的九项合同。命令和 WSL 启动器均实际退出并回收。上下文报告确认使用仓库根的物理 `.cache/`。

## P3 回归敏感度

后续补强仍待办。给 M1 增加绝对期限到达前仍为 pending 的公开断言，给 M2 的 `run_once(40000)` 增加实际 elapsed 断言，使两例都能捕获过早触发。已封存同字节运行记录了 M1 实际 Host 停留约 31 秒、M2 实际等待约 30 秒。该建议属于回归检测强度，当前审查的产品缺陷计数为零。

18 声明的本地范围 Execution completed，Status ready-for-agent。其余原生目标与实际 64 KiB 为 not_run。正式 M3、全平台、耐久、严格证据、独立的 M2 欠项及发布门禁仍开放。
