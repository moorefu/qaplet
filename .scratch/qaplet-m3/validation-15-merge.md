# M3 第 15 票合入验收

2026-11-27，`codex/qaplet-m3` 以 `222700a8ea8e1ce18f33097ca422efd46b04430b` 无快进合入。第一父提交为 `d19d581a3c74d874d71a485f95fa7069a235caf9`，第二父提交为候选 `2cb475628f6078e6513bee52a94e780ad97f5ca8`，合并树与候选同为 `fdf7a3436e0cc9d0caf1674988fd049fe672d8b3`。固定产品源码为 `672ccbb69f1f3b2a5d0aab20924d595ec164c61b`，产品至候选的差异仅为本票 Markdown 日志。

## 独立审查

重新验证 `out/qaplet-m3/reviews/` 下 `15-ff7c129`、`15-60a7824`、`15-2cb4756` 的全部六个独立 packet。最后一轮 Standards 和 Spec 均零发现，聚合 `15-2cb4756/review.md` 的 SHA-256 为 `2d4806979504d3a66a0ac4cc35c8fe2f9f31649128ebc39a0b51917b5f8299fe`。该轮两轴的 `packet.json` SHA-256 依次为 `28dbd6fb77410035173b97ac594b21ec76fd03f2189f1026f7725c5e17a98b4d`、`492c1ac0d71a28860d9a26ad9743ca80247a9ecda9b9fc1d625fe583fe6747a6`。

早期 P2 修复证据涵盖 deferred 格式与属性的拒绝顺序、读失败首因与独立 close 责任、CJS 和无后缀 ESM bridge 的退役，以及未知扩展的错误分类和文件体未执行。各轮红本、原件和受控引擎的记录见[第 15 票](issues/15-json-module-cache.md)。

## 固定产品与公开验证

Ubuntu 普通供应的 recipe 为 `2649dfd77111044b0c202c96365aa47f865fbd4277d92f3fb056792fae168a34`，SDK 为 `04cd94b58e42dbc96514e6bac3b55be23a46f7690d236054203e192c2d8943f9`，ZIP 为 `416771b00d0978c623371404b2819d79fe5282771986fe2147e208416682b0aa`，CLI APE 为 `05d51bd30fc8f85a910d838fab836e32ed80f482dfbff3513b2b5e5ec46f1b85`。供应原件位于 `.cache/worktrees/qaplet-m3-15-ordinary-672ccbb/out/qaplet-m3/15-ordinary-sdk-672ccbb/`，`sdk-build.json` 的 SHA-256 为 `c97d9f3f28ace35cfe38110c027c15891138c6485a0c228744caa05a6c4e8c5c`。pinned 统一输入 ID 为 `62964e93108a6c231a76eed71f42e00e778c32a846ad3e3c095542dabec82e39`，锁 SHA-256 为 `cf67cb95ca00ed9d669436b115d9322b0004b4b99bc2bfc607dc532dfbb67314`。

同一 CLI APE 在 Ubuntu WSL 与原生 Windows x86_64 各通过固定 Node 对照的 42 项普通格式、9 项 JSON 和未知扩展单项重放，以及 6 项项目 deferred 拒绝合同。实际 OS 路径套件分别通过 8 项和 7 项。Windows 四个文件符号链接场景因 WinError 1314 标记为 `not_run`，AC-M3-02 正式范围保留该缺口。

同批 Ubuntu 包外 C 通过 55 项 format/JSON（22 项 JSON）和 21 项 package；原生 Windows 用相同 APE 字节通过 65 项（JSON、format 各 22 项，package 21 项）。JSON 用例包括预算、旧 M1 入口限制、实际 JS heap 拒绝与适用读取责任。受控分配失败、读/close 组合、短读及时序用例保留各自标记。选定引擎的受控探针对应 `551276f284743af91a24c6cd39e6493dbd6f76d9`；旧合成普通产品的定向包解析 CLI 重放证据对应 `86db599acf78291ebd7a0fabd45118307e5f33ea`。

上述最新消费报告位于 `.cache/worktrees/qaplet-m3-15/out/qaplet-m3/`，报告 SHA-256 如下。

| `report.json` 所在目录 | SHA-256 |
| --- | --- |
| `15-unknown-extension-replay-672ccbb` | `294b41c2cebca54db249b592258de4e6608e0992ba7dbe0a64173dba15263996` |
| `15-ordinary-format-consume-672ccbb` | `d211d6bcc5f1506c8fef344f81934c52f20aa64c5a0e495bf5d299d71c6d3d96` |
| `15-ordinary-package-consume-672ccbb` | `5954efb39c11f31069c4a0cb82c951377225bdf42a234a6fa1d416d41018511b` |
| `15-ordinary-sdk-windows-672ccbb-confirmed` | `4985ed78fc345a6e52954a8593087591f66f4639e0683786f1d1cb37d73f5bb8` |

## 主工作区核验

`out/qaplet-m3/15-merge-672ccbb/` 保存合前、合后和归一化的收据。1,024 项冻结 recipe 文件与候选 Git blob、合并 index 和主工作区逐字一致。Git for Windows 将 `docs/development/node-module-formats.md` 和 `tests/fixtures/node-format/unknown-extensions/throw.xyz` 检出为 CRLF。核实两份的差异全为换行，保存原像后恢复冻结 LF 字节。`merged.json` SHA-256 为 `683a4ea104fb1a863c135d35003d9fad84ac549f3224fc5eb8c49dd440d000a3`，`checkout-byte-audit.json` 为 `8ce644b4145ec7ed8cae4dc7541d76fc1fa9fa7117af62e7d192223fd9e5319f`。

常规 `git diff --check` 的全部诊断来自锁定补丁 `0009-module-normalize-attributes.patch` 的第 5、35、40、75 行空白上下文前缀。已核对每行均为 unified diff 所需的单空格字节。其余文件通过常规检查，补丁以 `f69af3a0bef40caf9c58fc299cda76de2cb15d5f37de93ac2f3bf5011bca20db` 保留供应所用原字节。

主工作区预检、统一输入锁 resolve/audit、pinned QuickJS 离线源码校验、能力生成核验和 11 项能力合同通过。Ubuntu 22.04.5 WSL x86_64（4 KiB）通过 16 项输入锁合同、17 项 Oracle 合同中的 15 项及 2 项验收环境合同。两项 Oracle 合同因需要显式原件或 GPG 工具跳过。一次 Windows 输入锁合同探查出现三处失败，合前基线同样复现。两个构建入口先触发 Ubuntu 门槛，startup 用例先报告缺少 Hello/eval 制品。两份 Windows 原始日志和 Ubuntu 结果均保留。合入核验复用了已有供应及运行报告。

本票声明的本地范围 `local_complete=true`，Execution 为 `completed`，Status 为 `ready-for-agent`。能力矩阵 JSON profile 继续按 `experimental`／`not_run` 记录。正式 M3、其余原生目标、实际 64 KiB 页、耐久、严格证据、独立 M2 欠项及发布门禁仍待验。
