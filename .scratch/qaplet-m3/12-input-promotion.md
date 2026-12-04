# 12 编译边界输入晋级

这是精确新增引擎输入的局部验证记录，不是本票最终普通 SDK 或完整 M3 平台验收。
原 Bellard Commit `2833510432045f72915919cef680ba59e5153b16`、Tree、VERSION、
upstream inventory 和前三项 overlay 保持原值；旧 canonical 缓存没有改写。

第四项 `0004-module-compile-boundaries.patch` SHA 为
`be1621ad785934af8fa55fc10da91ecd7bd065674dd49d3d87e72ebd266ef7af`，
patchset 为 `9642bed4d1e04835fcfa59aa620b25915da299f1ab104b63f32628d8d826605a`，
patched inventory 为 `ac0bcfb1ecc566c0f4a2ef8134aeeec5c35134c93b5a06eb32bada86dd2df200`。
新主物理缓存为 `.cache/quickjs/2833510432045f72915919cef680ba59e5153b16-9642bed4d1e04835/source`。
由完整已验旧 Git objects 离线重建 pristine，同完整 upstream inventory 比较后顺序应用
patch，再比较 109 项 patched inventory；不声明新的官方下载或修改旧供应报告。

引擎提供原始 FunctionBody 精确 EOF 编译、不注册的 ESM syntax-only 编译，以及 immutable
syntax/resource provenance。Node opt-in 策略允许 resolution retry、保留 named-link 失败。
v2 仅将已消费的引擎同步 runner Promise 标记 handled；公开 module job 与用户 Promise
rejection 仍可观察。产品不读引擎私有字段，不按用户错误 name/message 判格式。

保留的候选 `toolchains/m3-12-module-compile-candidate-v2.lock.json` 仍为 selected；
canonical 只晋级 state 为 pinned，input_id 保持
`026a5fcd767158e295170ad11c4b7993471cbbe04176cb28aa1a65136aff0a76`。
普通最终 producer 必须另行供应，不继承受控 source `2d9de84` 的成绩。

实际依据（路径以主工作区为根，own 表示 `.cache/worktrees/qaplet-m3-12/`）：

- own `out/12-engine-native-v2/commands.json`：ASan 的 exact body／syntax registry／真实 OOM、
  module rejection 与既有 storage observer 三个 probe 均通过。加强的同 URL cached namespace
  检查另在 own `out/12-engine-native-v2-final-test/` 通过，输入不变。
- `out/qaplet-m3/12-controlled-sdk-2d9de84/sdk-build.json`：实际 selected v2 完整受控供应通过。
  `12-v2-package-c-loader/report.json` 的 17 个公开 C／受控 fault case 通过；前两次 cache path／
  missing loader 的 blocked 报告保留。
- `out/12-v2-engine-regression/` 是独立验证者的 exact v2 两宿主 engine／loop 包外回归。
  原 engine 44/45、loop 67/68 唯一 argv 红为冻结 SDK consumer 的中文 literal 损坏；
  baseline287 AST consumer overlay 的 argv／NUL+emoji raw 两案各宿主 2/2 通过。
  Linux driver 的 NUL→UTF16 解码假红保留，实际两宿主 UTF8 原件为 `6100f09f98800a`。
  28/48 C Host、三个 examples、1000 cycles 与 held executor negative 均通过。
  index SHA `08368623617eb232ec699b4183dc5fb297604bb7e099e25c533f57c1c2346ef2`；
  root `out/qaplet-m3/12-v2-regression-root-verification.json` 独立重核 2755 唯一文件通过。
- v1 独立 `8c8b4beaa6ea6f41` 缓存、候选、`615331d` supplier 与 handled evaluation phantom
  rejection 红保留，不重标为 v2；`4baaf24` 首次供应编译失败也保留。v2 public handled／
  unhandled pair 与 legacy policy 探针验证窄修复，没有 blanket rejection suppression。

Windows controlled captured-loader URL case 与 Node 失败是单独 profile 差异，不是普通 parity；
详见开发文档与最终 aggregate。未来五宿主／64K／耐久和正式 reader 门槛仍保持其未验范围。
