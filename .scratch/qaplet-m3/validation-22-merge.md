# M3 第 22 票合入验收

2026-11-28，`codex/qaplet-m3` 以 `5562c29268cde922ee14d194cac43b7046635d3f` 无快进合入 Writable 候选。第一父提交为集成基线 `990582de72a830596d04701139d3ec222fed5f00`，第二父提交为 `8f916f250aae283d1ccaffe691a1e4c87f57b7d2`。合并树与候选同为 `35e848252ac2ba858957a1055d14275becdb017d`。供应和实际运行绑定 `66195190e0e8257b3a360a6e03de7f039919473d`。该供应至合并树的差异限于票据、索引和审查文档。

## 独立复审

单独重新验证 `out/qaplet-m3/reviews/` 下的 Standards 和 Spec 材料。两轮材料各自以对应固定候选为准。

| 轮次 | Standards `packet.json` SHA-256 | Spec `packet.json` SHA-256 |
| --- | --- | --- |
| `22-continued-0604fba` | `d3018d96028120e11405e0198ed67550f824cb22af81155b4b2e586375cd74d7` | `0f8c1957ab09c679e42a0060e95b4a04e3b5c0d954322f1a154ac3ecee3fed5a` |
| `22-final-order-6619519` | `c34cecbeba0ee03df596de365be04546e2385e005d480ae0d36389847f3a224c` | `3bd0e677ee5a7103b899ef88e37c121ed21e5d7681c45fa55a536dcf5d8d3c6b` |

前一轮公开红本保留在 `22-continued-observations/` 和 `22-final-order-verified-red-utf8/`。旧供应 `b33574e` 在 `end` 内交付同步 `_final` 错误，未安装监听器时直接抛出。固定 Node v24.21.0 在 `end` 返回后交付同一错误，再执行 end 回调。旧版包外 C 还观察到最后一笔在途写入的回调被应用捕获时，空队列的 Stream 槽仍被占用。新版按完成时机和 `autoDestroy` 选项验证错误偏序，并核验空队列归还 Stream 槽、仍持有的队列继续计费、实际 Runtime close 后归零。见[前一轮复审与复现](review-22-final-order.md)。

最终 Standards 无阻塞项。为 `observe(11)` 使用具名标记是维护建议，stop 与直接 close 已断言禁止交付标记。验收 runner 拒绝失败、超时、监督清理未完成和具有额外标准流输出的执行结果。冻结配方及 SDK ZIP 均含最终生命周期 fixture。

最终 Spec 要求补齐 `_final` 待结算时 Abort 后的公开原生计量。包外 C 使用封存 SDK ZIP 的公开头文件和静态库在 Ubuntu 编译，两个宿主运行同一 SHA-256 `a2d43c81e906d7d6d743195f224dc565eb32a8b36fc11744be253e828b0d7d6d` 的 APE。Abort 关闭后 Stream 槽读数为 1，迟到完成后为 0。Runtime close、quiesce、destroy 通过，两个进程均退出 0 且监督清理完成。

| `out/qaplet-m3/22-pending-final-c-probe/` 收据 | SHA-256 |
| --- | --- |
| `linux-report.json` | `40db841a18b73a4aed327d123d52b699856b2db5c0df8514b3b3de33a597510a` |
| `windows-report.json` | `c7a973a26fbd8cba9d240b97838f1025c482ee8de09bd4d2b1abbfc23140d906` |

## 固定供应与运行

Ubuntu 供应完成 114 条命令。根复核覆盖 1,667 项冻结 Git 与源快照、1,059 项 SDK 配方输入和 861 个 ZIP 成员。收据 `out/qaplet-m3/22-final-order-root-verification.json` 的 SHA-256 为 `7c8d52c76b66ad428079fe03b5c3a7f897d634e48b61c38fbbba246e756e7b92`。本次再次把封存配方的 1,059 项输入逐字核对至供应 Git、候选 Git、合并 Git、主工作区 index 和主工作区原始字节。`git diff --check` 通过。

`out/qaplet-m3/22-final-order-support-6619519/evidence-index.json` 的 SHA-256 为 `5b257cc76899e9eb1d2f86065638c88e42a633ead4ef1eb49ffafc929369be29`。该索引绑定配方 `57205fb059b40c7490b031d0c6ec5d753ec8bc8e6748a6dac652fbc0ce302fb3`、SDK `25312379ec644a9bd8dd7a3e59070c4d2dd91409bfa5227cf3659362ebc565dd`、ZIP `32fe972e367e4b75637cff6aedbd8383d3234ba49023ed5f763fcc83ff3bf3ce`、CLI APE `c46360412037589a212cbe8f50a6398c917532682a0df50f6d0ed485b6dde781` 和包外 C APE `66624f71bd555b76913920c314f96daa8b7b057ac96e19b74abeb5740d0c51a0`。本票没有 npm 输入。

Ubuntu WSL x86_64 和原生 Windows x86_64 分别通过 38 项固定 Node 结果比对和 6 项追加检查，包含同字节包外 C APE。普通运行覆盖高水位与硬限分离、超限后队列状态、错误与取消路径、迟到写入与 backing 的真实退役、stop 和直接 close。Linux 受控 allocator 与首因探针和 Windows TypeScript 6.0.3 严格类型编译分别通过，原始收据均由索引绑定。历史红本和旧正向成绩保留其实际供应身份。

## 合入工作区检查

Ubuntu 22.04 WSL x86_64 实测 4 KiB 页，上述合并提交通过执行上下文核对、预检、Stream 嵌入生成核验、能力生成核验和 12 项能力合同。Git 换行设置仅在验证进程中使用 `core.autocrlf=input`。

| `out/qaplet-m3/22-merge-6619519/` 收据 | SHA-256 |
| --- | --- |
| `merged.json` | `dbb6af15507a33a71c0cbe231c596681930ed02d7646e5d655d0dc234074cdd1` |
| `ubuntu/validation.json` | `1764a12247a7fc7e3bc27a0f4536ea7d7aad4ef2cce3366f1881484596e59687` |

本票 `local_complete=true`，Execution 为 `completed`，Status 为 `ready-for-agent`。其余原生宿主及实际 64 KiB guest 为 `not_run`。其他 Stream 类、流组合、真实标准流重定向、正式 M3、耐久、严格证据、旧 M2 欠项和发布门禁按各自票据推进。`formal_complete=false`，`release_ready=false`。
