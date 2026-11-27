# 20 自然完成、退出钩子与应用结果

Classification: aggregate。当前为 ticket 20 实现候选的本地纵向验收记录。

## 固定产品与合入

实施基线 `a2afc4cb96260e5b3760a22163bd0daabcae210a` 含已接收的 17／19 产品。自然完成实现 `7f248a6debbde3d736e367ce8df19de9aed68a2f` 与 ticket 13 产品 `601d8efd2440edfe917b4e4a1572c4ef28a4d3f8` 合成为 `e79d3fa847e8915b7c22a617af4596f8e343574b`。只需重新生成两个能力／版本头。读取两侧 matrix 并逐个比较 ID 与内容，保留 20 的 3 个 case、1 个 entry 和 13 的 32 个 case、10 个 entry。两侧 SDK consumer 与公开 C Host 目录均保留。

随后合入已接收的 `d19d581a3c74d874d71a485f95fa7069a235caf9`，得到 `1dc028f175c90bd47084e98c7cf5d87e043c33cd`。相对固定产品只改变 13 issue 和验收记录两份 `.scratch/` Markdown，产品供应仍绑定 `e79d3fa`。Ubuntu 嵌入源、能力／声明生成 `--check` 和 11 个能力合同测试通过，日志在 ownWT `out/20-static-e79d3fa/`。

## 红线与已修行为

- 原已接收的 17 产品 `41fea49` 在 Windows 不运行自然完成钩子，未结算 TLA 返回 1。固定 Node 的钩子顺序及退出 13 原件在 MAIN `out/qaplet-m3/20-natural-finish-baseline-41fea49/`。6 个随后冻结的 CLI 差分在 `20-cli-frozen-red-v2-win-41fea49/`，公开 C 对旧封装头缺少两个应用原因的编译红线在 ownWT `out/20-c-freeze/`。
- `98650fa` 的 6 个自然完成 CLI case 与 7 个封装外公开 C case 在 Linux、Windows 均通过。新增的 4 个钩子抛错 case 在两个宿主观察到相同红线。初值未设置或在 hook 内清除时，旧 Qaplet 返回 0，Node 返回 1。明确保留 0 或 7 时两者一致。原件在 MAIN `20-throw-red-98650fa-{linux,win}/`。`ab8444f` 冻结回归后，`7f248a6` 修复自然 hook 的未设置失败码，并保留显式 `process.exit` 路径。
- 原版 Node 在同步自然 `exit` 内排入的 `queueMicrotask` 会追加 `exit-microtask` marker。最初 Windows Node 原文件、空 stdout/stderr 和 marker 保留于 `20-cli-frozen-red-win-41fea49/hooks.mjs/oracle/`，marker SHA-256 为 `7140e1f95b783124ca47c1b9b28c43f7491cb57deb2c56eccd0f9a8a77d89afe`。同一 fixture 在最终 Linux／Windows 的 `cli-{linux,win}/microtask/` 单独留存，Node 均追加该 marker，Qaplet 遵循 B05 的同步终态并结束，报告 `product_parity_claim=false`。自然完成差分其余用例覆盖可复活的 `beforeExit`、TLA 与 OS 码。公开 C 单独验证退出 hook 的异步工作未续行，包括纯 JS backing、nextTick、microtask、Promise reaction 和 immediate。
- TLA 终态结果保留未结算原因，与 exit hook 改成 0 的应用码独立。固定 Node 在预先设置非零码时不打印 TLA 警告，Qaplet 的 CLI 仍报告 `UNSETTLED_ENTRY`。未比较两者的诊断全文。

## 最终供应与 CLI

MAIN `out/qaplet-m3/20-sdk-e79d3fa/` 保存主 Git 上下文启动的 Ubuntu `scripts/dev.py build-sdk --source-ref e79d3fa847e8915b7c22a617af4596f8e343574b` 供应原件。固定供应 workflow 与 SDK build 均通过。MAIN `out/qaplet-m3/20-final-e79d3fa/supply-verification.json` 对比实际 Git blob、供应快照、recipe 与 ZIP，核对 1,601 个快照文件、1,008 个 recipe 输入、795 个 SDK 组件、824 个分发文件与 823 个 ZIP 成员。

| 绑定对象 | SHA-256 |
| --- | --- |
| Recipe | `4bc59fa80df0632d06761bdc2cd0fa13ed537a120ca301ca5b1a45d3f5350d20` |
| SDK | `6afc190842d6aad7f60e3a2614413888d4321d70fbe6d97448db7b93a0940ec6` |
| ZIP | `f74b98dd6114c27c23293d32313af089fb043ddcefc24f0709d9e310bc41c5ae` |
| Core CLI APE | `0dc143f20ff61e95cb949ad69e22aea4d9975469d02bda591774538f7b80c83c` |
| 默认 Host APE | `5a11decb8f3c48d2a25b3fd936a998b7d2b4922bf706b45a09a318714eaaa705` |
| Canonical input | `405c79cb37a0753a4ac7daa6bc7004002fc365d6d2724f36fa4293df696d8637` |
| Linux x64 Node 原归档 | `fd8e59d5a511510f6a298afb548f18c7d2b1be404d8b4a27d94fbe49f56cb2d6` |
| Linux x64 Node exe | `7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c` |
| Windows x64 Node 原归档 | `158f7685b44de51f6c0df1d153526cbcd3e1bc739a8dfc607721cef75de9e541` |
| Windows x64 Node exe | `ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32` |

MAIN `20-final-e79d3fa/cli-{linux,win}/` 每宿主保留 10 个自然完成、28 个强退出、13 个检查点、13 个 timers、10 个 package 解析的成功 case。runner 及 fixture 身份、实际退出码、argv、标准输入输出日志与固定 Oracle 三个 flags 均在各组报告。throw 的未设置、显式零、显式七、清除分支，两宿主实测分别为 1、0、7、1，同时核验 Qaplet JS_EXCEPTION 错误字段。负数与 Int32 最低值按各宿主的实际 OS 映射核对。package smoke 使用仓库内固定 fixture，没有新 npm 输入或真实 npm 包。

## 封装外公开 C

MAIN `20-final-e79d3fa/c-{linux,win}/node-finish-consume/` 各 7 项通过。Ubuntu 从封装外提取的源码、公开头、静态归档构建 consumer，三者 SHA-256 分别为 `393709aafd52700c969512461b604317153d6e6978e090c32ddb11b5c3ffe59f`、`102e54de467e04102ac08fd4b283dd10bac8eb8467f9d6377bd80194b825b72c`、`6113da764e9541adff4c2a54f107cb71ac880d681c43ae0ca0f32005079a54f0`。包提取、两 CPU 对象、链接、重封装、实际命令与日志汇入 Ubuntu 报告。Windows 实际重用并前后核验消耗同一 APE `5b7f073632c431deae8991b0a3b58c9f8d24f2ff42ef06c48a720edc64c1b955`。ARM64 对象保留为编译／链接证据。

有限驱动无钩子、真实 idle 复活、终态拒绝入口与 event、新 Runtime 重启、TLA 码零及根未结算、预算首因、SDK stop 与 close 均从公开 API 观察。worker 结果发布后，owner 尚未领取时可见 handoff 仍在，Promise reaction 和其 microtask 进一步观察同一责任，`beforeExit` 晚于完整检查点。unref worker 仍物理执行时，应用已经 FINISHED 且 Runtime OPEN，native 为 CLEANING，已取消但仍有操作和数据；重复 close 后，0／有限 quiesce 为 WAIT_TIMEOUT，destroy 为 BUSY。Host 实际释放 worker 后，验证其回调退出、取消观察及数据访问，再确认原生 quiescent 与 destroy。受控 Host gate、限定预算与实际 OS 原生行为按各 case 字段留证。

同一封装的既有强退出公开 C 26 项在两宿主通过，见 `c-{linux,win}/node-exit-consume/`。Windows 使用 Linux 核验后的普通与 malloc 受控 probe 两个 APE，SHA-256 分别为 `a465ac330357507cf2603e73e29a68c4fc79006a9d87c5b7ce1dd71ddb8ac291`、`5860432a592a30bdac3b2d061f042d3b5f00e9470b54b7e45a3e094690dff967`。包外 C 和 CLI 采用真实常规文件 stdio 与有限 wait，已实际退出并回收外层执行。每个 C case 自身的 Runtime close、native quiescence 与 destroy 由公开断言判定。

## 交接

结果索引为 MAIN `out/qaplet-m3/20-final-e79d3fa/evidence-index.json`，SHA-256 `11e71af96391615af727d2275b3dc5871cc3fe73d5d91671e0347b4ebbb0a001`。索引独立核对产品提交、recipe、封装、同字节 CLI／C APE、各报告哈希及当前 13 文档合入边界。运行范围为 Ubuntu Linux x86_64 与 Windows x86_64，ARM64 保留编译／链接证据。其他平台执行、耐久及正式 M3 门禁保留各自状态。输出排空由 30 组合验证。当前 20 状态仍为 `in_progress`，等待独立 Standards／Spec 审查与根接收。
