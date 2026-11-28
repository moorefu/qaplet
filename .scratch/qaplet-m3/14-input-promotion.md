# 14 ESM/CJS 互操作输入晋级

受控源码为 `b6ba1b6e4363e5aa541037661ea284d26d827697`，包含已接收的 15 号票 `6794aa3268ba963122a5d984cabb120471b0ddc1`。十一项 QuickJS overlay 先应用 15 的模块 attributes 补丁，再应用同步 ESM 整图检查与 require namespace 补丁。109 项 patched source 文件逐字通过核验，原 Bellard commit、tree、VERSION、许可、工具链和派生配方由 v3 输入继续绑定。

| 项目 | SHA-256 |
| --- | --- |
| v3 输入 ID | `65a59a9abd8a951335f4b448c96ebfef56e5adcfb3dae5ffd75b9ad7c1bd9569` |
| selected lock 原件 | `fc306377dcac25fddba02ad08f3891d99a0d56380e9cb311a385652555880265` |
| 本次 pinned lock | `e083f2e40bed9a0086ef1bc62fc3b2eb7b98e33085fb62ac1b8bfd5a32b92ee1` |
| QuickJS patched source | `59298474c3179a3a1fa0c494acb5560f1c635c7ba466ab6b72d5ffe1ea2fd034` |
| 有序 patch manifest | `274d827d8faef6aa2181daf063b5f0c7f7fda7cfb948ccb21f1ee0f73c936e8c` |

canonical v3 lock 逐字比较仅有 `lock_state` 从 `selected_pending_validation` 变为 `pinned`。输入 ID 相同。selected 原件保存在 `toolchains/m3-14-esm-cjs-interop-candidate.lock.json`。15 号票的 v3 lock、QuickJS source lock 与 patch manifest 原件保存在相应 `history/` 的 `before-m3-esm-cjs-interop` 文件。

受控 Ubuntu producer 使用显式冻结源码、完整输入与工具链核验，供应原件位于本票 worktree 的 `out/qaplet-m3/14-composed-selected-b6ba1b6/`。同一受控 CLI 在 Ubuntu x64 与 Windows x64 各通过 13 项 interop、9 项 JSON 和两项组合 probe。包外纯 C 在两个宿主各通过三个精确额度和退休用例。29 项报告索引 `out/qaplet-m3/14-composed-controlled-handoff.json` 的 SHA-256 为 `13eb13fd3886cedcc65079e18efb3932d3b80ba1a11610cfbad29785508c60c8`。

Ubuntu 独立目标引擎 probe 链接受控供应中的实际 archive，并使用编译时保留的 QuickJS header。15 的原公开引擎 API probe 和新增组合 probe 均通过。组合 probe 检查 warm JSON attributes、require facade、TLA 图拒绝和外部 job 未被同步求值推进。修正首个 C 测试适配器的 `JS_IsError` 参数后，新执行报告 `14-composed-engine-probe-b6ba1b6-v2/report.json` 的 SHA-256 为 `d3cbe5d44afb06e59bd9304a3667b12659d7a639a5f346914f6351ec763c3168`。首个编译失败原件在相邻的非 v2 目录保留。

上述受控记录保留各自源码、锁状态和输出身份。普通供应使用晋级后的独立冻结提交，运行范围由对应普通报告记录。
