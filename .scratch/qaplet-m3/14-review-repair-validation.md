# 14 ESM/CJS 互操作复审修复与验证

普通 Ubuntu 供应固定源码 `f40f2e5ec879d1ec17b91c8765a84ba3e9975c81`，已合入第 20 票接收提交 `a554360913b784d06e1c70dcae92535f1d30a945`。第 14 票原 pinned 输入字节、11 项 QuickJS overlay、可复用工具链与上一轮第一次普通供应一致。标准 `scripts/dev.py build-sdk` 退出 0，重新核验了 1,708 项冻结源码。后续提交只更新报告器和 Markdown，该差异不属于供应的二进制 recipe 输入。

| 对象 | SHA-256 |
| --- | --- |
| Pinned input ID | `65a59a9abd8a951335f4b448c96ebfef56e5adcfb3dae5ffd75b9ad7c1bd9569` |
| SDK recipe | `3ce21be0bd14826102e817e22bc86e27d026743aaa83e888e936fa990fa8eca8` |
| SDK aggregate | `5512ecb78d88b5cf10dc898b9c1ea7cd3736ba24d7afd13e2e0751d6bd58b5da` |
| SDK ZIP | `435fb7d0c247b0236db7c3c51f1b5ee9fb00e5efe6ab9c092f291c98ee9be8b5` |
| CLI | `9aa6c9d6be922877567ed12134caa0ce995b3b38e948cb5e706edd6ef0c57628` |
| 复审执行索引 | `3b407d27cb9edb143bd05efa223694b673d9de51f15c8d7b42691e955aa628b2` |

本票工作树 `out/qaplet-m3/14-review-ordinary-sdk-f40f2e5/` 保存工作流、SDK 供应、源文件清单及原始日志。`14-review-ordinary-handoff-f40f2e5.json` 绑定 35 项报告和 3,594 项文件。先前选型、普通供应及首次复审原件保持各自源码和状态。

- 固定 Node v24.21.0 同一 [互操作 manifest](../../tests/fixtures/node-oracle/interop-suite.json) 在两宿主复现三项原供应差异。修复在 `require` 重新分类文件前复用已接收的 ESM 身份，同步编译和求值拒绝指回正在执行的 CJS 来源。reexport 使用 canonical require 分类，包含 extensionless CJS 并排除 package 声明的 ESM 名。复验每宿主 16/16。
- 真文件 SDK C quota 原件显示，失败 graph 在两个宿主分别把源码从 674 留到 693 字节、模块从 24 留到 26，且 require 读取旧值。修复后失败 graph 仍发布其自身失败模块身份，临时源码及模块额度释放。两宿主均观察 674→674 字节、24→25 模块，新的 require 读到临时文件的改写值 9，先前成功 graph 保留已计费值 1。公开 close、quiesce 和 destroy 通过。
- 两宿主各从 CJS 和 ESM 入口重放原始 Node 探索的 21 组，42 次驱动及 116 项公开观察通过。另通过补充互操作 3、JSON 9、文件判型 42、延期拒绝 6、包解析 10、实际源码移交、require/JSON 静态图、原包外额度和退休 3 项，以及 CLI／SDK 能力矩阵一致性。Core 单项独立验证产品退出 1、诊断码 17、无标准输出。含内嵌 NUL 的静态导出名继续明确排除，CJS default 自身属性保持可见。
- 第 20 票普通 12 项在两宿主全部通过。独立 `20-unsettled-custom` 仍为已记录的 mismatch，应用码、trace 和实际 OS 退出值匹配，Qaplet 的 `UNSETTLED_ENTRY` stderr 保留在其原 profile。
- T06 使用同一 pinned 输入的 Ubuntu M0 producer 实跑 17 项，再由 Ubuntu x64 和 Windows x64 各执行同字节 Hello / QuickJS APE 的 17 项 startup、eval、ESM 和 jobs。两宿主还从普通 SDK 各执行 22 项定向 M1/M2 连续性检查，覆盖旧 CLI eval/run、冻结头的 ABI、模块缓存和额度、M2 定时器 TLA、close，以及六个 package C 实例场景。

权威固定验收入口为 `scripts/node_oracle.py run --suite tests/fixtures/node-oracle/interop-suite.json`，使用实测签名输入和普通供应 provenance。旧 `node_interop_acceptance.py` 的本地比较只记录为 development-only，固定 Oracle eligibility 为 false。产品 Core 单项继续走独立 scope，固定 Oracle eligibility 同样为 false。报告器两条路径在同一供应的两个宿主实跑。

早期 scoped C fixture 的花括号内语法触发不了声明的 top-level helper 识别。校正后的原件和修复原件均保留。此记录供独立复审。ARM64、macOS、64 KiB 实机、耐久和第 44 票的完整门禁仍待运行。
