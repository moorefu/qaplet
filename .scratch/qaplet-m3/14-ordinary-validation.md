# 14 ESM/CJS 互操作普通验证

Ubuntu 22.04 x64 的标准 `scripts/dev.py build-sdk` 从冻结提交 `4ccbb90cec9743d0ac55d33784e987c89ae10b0f` 完成，包含已接收的 15 号票 `6794aa3268ba963122a5d984cabb120471b0ddc1`。canonical lock 为 `pinned`。SDK 报告记录普通构建，工作流退出码为 0。封存前重新校验了冻结源码的 1,672 项文件。

| 项目 | SHA-256 |
| --- | --- |
| 普通输入 ID | `65a59a9abd8a951335f4b448c96ebfef56e5adcfb3dae5ffd75b9ad7c1bd9569` |
| Pinned lock | `e083f2e40bed9a0086ef1bc62fc3b2eb7b98e33085fb62ac1b8bfd5a32b92ee1` |
| 11 项补丁后的 QuickJS 源码 | `59298474c3179a3a1fa0c494acb5560f1c635c7ba466ab6b72d5ffe1ea2fd034` |
| SDK recipe | `4bc361801b972c24fa3dacb218442db75c505f6da49be5d16bc87ee7caeceec9` |
| SDK aggregate | `ae235afe3a3d7446f4bfa730e11e206a45f125358f969108f67a4a8d965efc12` |
| SDK ZIP | `5c09c49d07cfb04a1bab315567c95363775b2d2e348eb32b5c7c6d269ad5426b` |
| CLI | `51d54a6437a370d62f7a9c7f66112af15def3eefdbb6af53efa2361e149b3d60` |
| 包外纯 C 图额度消费者 | `feab1d2932227bac9d0f6e0dbe700a51d2bf21592387ebe561b9046068ff83ce` |
| 包外纯 C 能力消费者 | `36cc45653b18e2bc56488207f48bc5f45db973c8a4b8d82f3e63faf8e0aee5e8` |
| 普通供应报告 | `be8797dbb075deb39115f1b05c783662c3868a9f2aed739239420dafba5e3732` |
| 普通工作流报告 | `1ad07feb2ea68d6df3f43fc3e8c6c48e85770957d9913af2e1784f3a815cb65b` |
| 普通证据索引 | `7aa2c4501e657a2cecc660673e7559af3deadfa3331d1e74cbacde17bfb2fa52` |

本票 worktree 的 `out/qaplet-m3/14-ordinary-sdk-4ccbb90/` 保存 `workflow.json`、`sdk-build.json`、源码 inventory、产物和构建原始日志。`14-ordinary-handoff-4ccbb90.json` 绑定 24 项消费者报告和 2,758 项文件身份。晋级前的受控供应、引擎 ABI probe 与首次 red 见 [输入晋级记录](14-input-promotion.md) 和其索引。普通与受控供应的 CLI 字节和 recipe ID 相同，SDK 组件仅 `sdk/manifest.json` 字节不同。ZIP 包内的 lexer MIT 许可和来源锁逐字匹配冻结源码。

Ubuntu x64 与 Windows x64 执行同一供应的 CLI 和两个 Ubuntu 链接的包外 C APE。JS 差分使用各宿主签名验证的 Node v24.21.0，flags 为 `--require-module --no-addons --unhandled-rejections=throw`。报告目录后缀分别为 `-linux` 和 `-windows`。

| 普通报告目录前缀 | 每宿主的实际结果 |
| --- | --- |
| `14-ordinary-interop` | 13 项通过，含同步静态整图、TLA 拒绝和导入后重试、异常身份、混合循环、特殊字符串导出、普通静态名/快照、传递 reexport、循环与 require-first、builtin 同步和 cache 替换。 |
| `14-ordinary-extra-interop` | 3 项通过，覆盖 namespace 与 export-star、缺静态名时拒绝且未执行 CJS body，以及数值、undefined、带静态方法的 class 特殊导出。 |
| `14-ordinary-expanded-v3` | 21 组各从 CJS 与 ESM 入口重放，42/42 且 116 项公开观察与原固定 Node 记录和当次 Node 一致。 |
| `14-ordinary-json` | 9 项 15 号票 oracle manifest 全部匹配。 |
| `14-ordinary-require-json` | 同步 require(ESM) 图保留 JSON 对象身份，缺属性的图在模块副作用前拒绝。 |
| `14-ordinary-source-handoff` | 真实文件在链接后被改写，求值仍使用已预解析和计费的源码。 |
| `14-ordinary-c-graph` | 3/3 通过。精确额度为 23 模块和 151 源码字节。分别少一模块或一字节返回 16 与 10，释放 staged 源码。三条路径都通过 close、quiesce、destroy 及引擎、源码、模块、原生句柄退休检查。 |
| `14-ordinary-core` | 单项受控执行预算观察。普通 CLI 退出 1、错误码 17、标准输出为空。Node 此项记录为 `not_run`。 |
| `14-ordinary-capabilities` | CLI 和包外 C 查询的矩阵字节一致，声明 `syncBuiltinESMExports` 为 `() => void`。已有发现、缺失、拒绝 fixture 和公开 C 能力/实例状态回归通过。冻结能力生成检查和 11 项源码合同通过。 |
| `14-ordinary-format`、`14-ordinary-deferred-format`、`14-ordinary-package` | 42 项格式、6 项保留拒绝、10 项包解析通过。 |

可执行静态识别清单由冻结的 `tests/fixtures/node-interop/` 与扩展重放共同记录。覆盖点包括点号赋值、字面量括号、转义与非 ASCII 字符、`Object.defineProperty` 值描述符、未执行分支中的声明、`module.exports = require(...)`、对象 spread、`__exportStar`、全图循环及两种加载先后。反例包括 computed 键、拼接键、getter、普通对象字面量及未识别的 helper 名。含内嵌 NUL 的静态名受现有引擎 C 命名 API 限制，保留在此清单的边界之外。

扩展重放沿用 2026-11-18 探索的观察体。适配器将 fixture 写入和结果落盘改为公开同步文件接口，并分别隔离 Node 和产品目录。首次适配器误用 ESM 文件扩展名，第二轮使用当前产品缺少的全局 `console` 两宿主均失败。相邻目录保留这些执行事实。最终 v3 以常规文件 stdio 与独立 JSONL 结果提供有效差分。

包外 C 图额度、真实文件观察和公开能力运行使用普通供应，引擎私有 Context 的共享堆、deadline 与退休仍由原受控 probe 证明。Linux arm64、macOS、Windows arm64、64 KiB 实机和里程碑完整门禁为 `not_run`。本记录提交供独立审查。
