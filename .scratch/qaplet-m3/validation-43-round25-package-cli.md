# 第 43 票第 25 轮包解析 CLI 回读

本轮使用 GitHub run 46656610220 封存的 Ubuntu 供应。产品源码为 `c2c8543fece898ccc2a66110ab65df0c2c655b39`，recipe 为 `46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4`，SDK 为 `382ca9b1406c950d71ae608fc9b59cd2bdbb0d29347af54bccf2c5244c2ab126`。Windows 和 Ubuntu WSL 消费同一 CLI 字节，SHA-256 为 `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825`。原版 Node v24.21.0 使用归档的签名获取凭据与固定标志。

- CommonJS 相对搜索和 ESM 精确查找使用原 Oracle 套件中已存在的结果。五个原生目标的原始八项套件全部独立回读通过，三种其他目标上的五项新增补充合同仍待实际执行。
- 保持原套件的八项清单，以单独的原件字段收集裸名称回退、含冒号的 imports 与子路径、编码子路径、CommonJS legacy 和 ESM legacy。原驱动及其配套树与冻结的 SDK recipe 逐字校验。裸名称回退保留位于 `sub/` 的入口和空的近层包目录。ZIP 保存完整目录树，避免制品上传省略空目录。
- Windows x64（10.0.22000，4 KiB）与 Ubuntu WSL x64（6.6.87.2-microsoft-standard-WSL2，4 KiB）各通过 12 项已映射包解析 CLI 规则，其中七项为本轮新计分。两宿主均确认 CommonJS 的 `DEP0128` 一次和 ESM 的 `DEP0151` 两次。原版 Node 带进程和包路径，Qaplet 显示通用诊断，回读分别核对各自的原始输出。
- Windows 副本中将产品 `DEP0128` 改为 `DEP0151`，以及从另一个副本的裸回退原始树和 ZIP 删除近层空目录。每次都重新计算报告引用摘要，回读仍拒绝受影响的用例，其余 11 项继续通过。
- 单独的 OS 驱动在 Ubuntu WSL 执行 7 项，在 Windows 执行 6 项。两端确认权限恢复。Windows 目录别名使用 junction，文件符号链接因实际权限错误 1314 处于可选未运行状态。原件由独立入口生成，`13-os-packages` 继续等待严格 OS 原件回读。专属 C 规则仍使用原包外 C 路线。

[本地两宿主采集和回读](E:/qaplet-m3-build-work-20261129/m3-r25-package-cli-evidence/final-captures/) · [五端旧原件和两项拒绝对照](E:/qaplet-m3-build-work-20261129/m3-r25-package-cli-evidence/final-captures/archive-and-negative-summary.json)

第 43 票保持 `in_progress`。

R25 与 R26 合并后回读了第 20 轮的五份原件。原有 Oracle 用例的逐项结果一致，包解析仍为八项，检查点仍为七项。每个宿主仅新增计分归档中已有的两项包搜索规则。五项补充包用例和 R26 的两个公开 C 项在这五份归档仍为 `not_run`。较早运行 46624919733 的四份原件保留既有 Path/URL 配方错误，同样只新增两项包搜索计分。两个 x64 宿主的 R25 补充用例与 R26 包外 C 分别使用已封存的第 20 轮供件重新回读。
