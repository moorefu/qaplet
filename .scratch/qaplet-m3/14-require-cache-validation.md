# 第 14 票 require.cache 修复验证

修复供应固定于 `70d382fb4466a6237cb4d6b2388891c9ccc8e394`，基于集成提交 `990582d` 和原候选 `9eb71a0`。Ubuntu 22.04 x64 执行 `python3 scripts/dev.py build-sdk --source-ref 70d382fb4466a6237cb4d6b2388891c9ccc8e394 --output-dir out/qaplet-m3/14-cache-repair-sdk-70d382f`。workflow 与 producer 均为 pass，冻结快照核验 1,713 个文件。

| 对象 | SHA-256 |
| --- | --- |
| Pinned input ID | `65a59a9abd8a951335f4b448c96ebfef56e5adcfb3dae5ffd75b9ad7c1bd9569` |
| SDK recipe | `920749bf305cd0c11fb09927241444985b22a45be53322d5764e0b76b5b4655b` |
| SDK aggregate | `9cc7d7ec1c0d20ea75e041e74780de8f530f8c7f44e89a50d16a2e12587e6e32` |
| SDK ZIP | `f6d73ab8494122117b88f6a940f61944845bc7e2dc24c8cf2a6c927a64624bf3` |
| CLI | `32d1a6d8c70817af4d6bef5e4bebfb2f738329aa2c70276b2bba161fd53d3ffb` |
| 包外 C probe | `7abc042dfa45e207500b2a6b69c14800bfe4947b672aa021a59bb70cbed3e93a` |

- `out/qaplet-m3/14-cache-tdd-red-windows/replay.json` 使用固定 Node v24.21.0 和旧供应 `f40f2e5`。Node 退出 0，Qaplet 退出 1，并在首次成功 require 的缓存发布断言处失败。
- Ubuntu 与 Windows 用同一 CLI 字节和各自固定 Node 发行物执行 [互操作清单](../../tests/fixtures/node-oracle/interop-suite.json)，各 18/18。新用例验证规范文件名、返回值与缓存 exports 的对象身份、替换、删除后回填及 ESM namespace 身份。原用例同时覆盖 typeless ESM、特殊 `module.exports` 的缓存值和异常后的空缓存项。CJS、JSON 回归在两宿主分别 5/5 和 9/9，报告与 raw 日志位于 `out/qaplet-m3/14-cache-validation-70d382f/{linux-x64,win-x64}/`。签名回执、实际命令和每个进程清理观察随报告保留。
- 扩充后的包外 C consumer 从上述 SDK ZIP 取头文件及双架构 archive，在 Ubuntu 编译，然后在两宿主执行同一制品，各 4/4。单文件限额、实例源码总额和模块数三项真实拒绝均释放暂存源码，保留失败 ESM job 身份和此前成功的源码。缺少 named export 的 link 失败保留 93 字节（失败 importer 74 字节、成功预解析的 CJS 源码 19 字节）。改写文件后，require 和 import 仍使用原 CJS 源码及同一执行结果。四例均完成 close/quiesce/destroy。实际计数、原始日志及编译输入 SHA 随 `quota.json` 和 `consumer-compile.json` 保留。
- [内嵌 NUL 用例](../../tests/fixtures/node-oracle/interop-nul-boundary-suite.json) 的两宿主 `interop-nul-boundary-file.json` 均记录预期的单一文件内容差异。Node 与 Qaplet 都退出 0，CommonJS default 保留 42，单独的前缀 named export 保留 17。Node 提供 NUL 名称 slot，Qaplet 的 NUL 终止接口省略该 slot。早期使用尚未提供的全局 console 的观测仍保留在 `interop-nul-boundary.json`，实际边界证据使用双方支持的 `writeFileSync`。
- 只有已生成 scanner 头文件的临时源码树在旧预检通过，修复后报缺少 `source.lock.json`。完整 worktree 预检与同组 3 项预检契约均通过。根级 notice 记录嵌入 lexer 的固定版本、来源和 MIT 许可；SDK 继续提供该许可文件。

独立 Windows 探索位于 `out/qaplet-m3/14-cache-validation-70d382f/exploratory/`。Node 在 ESM 体执行中可见 `loaded=false` 的缓存项，Qaplet 在 require 成功后发布。显式删除缓存并把 typeless `.js` 改写成 CJS 后，Node 的 require 读取新值 9，Qaplet 返回既有 ESM 值 7。两者仍通过 import 观察到值 7。这两项保持 mismatch；上述 18 项验收范围为成功缓存、普通失败及所列重载组合。

本记录的供应和执行均绑定 `70d382f`。ARM64、macOS、64 KiB 实机、耐久与正式连续性门禁仍待执行。
