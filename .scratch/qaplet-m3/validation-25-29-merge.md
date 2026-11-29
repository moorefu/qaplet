# M3 第 25、29 票合入验收

固定组合 `032c6b22396d2c3129806d28705871177ddcd7cd` 由 Ubuntu 构建，以 `5285d54` 合入。集成树和供应树的差异只有四份已接收第 30 票的 Markdown。组合保留第 24、28、30 票历史及其标准流注册。文件流工厂使用 `node:stream` 的公开导出，同一套 Readable、Writable、Duplex 类和资源额度在组合与文件流中共用。

## 独立复审

Standards 和 Spec 各使用 `e27035a…032c6b2` 的已验证独立材料，位于 `out/qaplet-m3/reviews/continuation-20261129/followup/composed-032c6b2/`。Standards 无阻塞。Spec 指出在 `autoDestroy:false` 的 Duplex 已经发出 end 和 finish 后，晚注册的 finished 会继续等待。以固定 Node v24.21.0 和组合制品重放，双方均在显式 close 前保持等待，在 close 后交付 callback 并结算 Promise。原件位于 `out/qaplet-m3/frontier-sdk-032c6b2-25-late-duplex-close/linux-x64/`，报告 SHA-256 为 `ff1f5de6de002e71f3922727e3f554ba89e6e617d4614b143946d769ae0d28cb`。该行为与构造后未 resume 的空 EOF Readable 不同，后者的公开修复已通过同样差分。

第 29 票的 Promise 构造器 getter 差异有独立能力条目和[原件绑定](29-promise-hooks-evidence.json)。两边均已退役描述符。Qaplet 不调用应用安装的构造器 getter，因此该用例的 close Promise 为 fulfilled，固定 Node 为 rejected。包外 C 另确认首个 stream hook 错误继续交付给调用方。

## 组合重放

- Linux 与 Windows x86_64 各通过三项 Stream 组合、五项文件流普通差分、五项 Duplex、十四项目录及元数据差分、四项标准流和文件流经 Transform 写入文件再输出的跨模块对照。两端另通过文件 Abort、标准流显式退出和借用端点。第一次 Linux 借用端点的应用输出正确，监督器未取得进程组清理观察。串行重放通过，两个原件保留在 `out/qaplet-m3/frontier-sdk-032c6b2-borrowed/` 和 `out/qaplet-m3/frontier-sdk-032c6b2-borrowed-replay2/`。
- 第 25 票由封装 SDK 在 Ubuntu 链接包外 C，同一 APE 在两端通过预算和准入、监听器退回、逻辑关闭而写入仍占额，以及 STOPPED／FAILED／关闭用例。普通晚 EOF 和管线接收方监听器差分也在 `0b96591` 的独立供应通过。
- 第 29 票 Ubuntu 包外 C 通过十一项，Windows 用同一 Ubuntu 二进制通过七项。Linux 实际阻塞 FIFO 验证 stop、直接关闭、core FAILED 保持一个原生句柄和操作数据，quiesce 零等待超时且 destroy 返回 BUSY。放行后归零并完成 destroy。Windows 的 FIFO 路径为 `not_run`。

| 对象 | SHA-256 |
| --- | --- |
| SDK 配方 | `b9c4d5b3fba365057a5acbaeeb52b7ac1f2d2345f7915618c8938db97593170a` |
| SDK 聚合 | `f6592145e048e17ce041572b6ec54bb80f6923b941a2de6df31b7f11839bdbf5` |
| SDK ZIP | `e155dc95148fa19efdad4bb78d5037043bcb7bc5b520ec5ca1c142d8eebff293` |
| CLI APE | `669af9219694217c1510bd12f6fb4af32ba5645d3f180e6e3dfe91be770b3314` |
| 供应收据 `frontier-sdk-032c6b2/sdk-build.json` | `c4bf7b65cb4ef88dc48a10ab5bc3ea4c522a2274137f80e806aac20362bfbf98` |
| 第 25 票 Ubuntu C `frontier-032c6b2-composition-c/linux-x64.json` | `50957745a96c48fe38ce004e08b3e918f7ff027e5e3c61419526f8d173d48d10` |
| 第 25 票 Windows C `frontier-032c6b2-composition-c/win-x64.json` | `a0693782bb450f27022e199e0679f76aec53856228a522614b4227dcbffdb5e6` |

组合 CLI 原件位于 `out/qaplet-m3/frontier-sdk-032c6b2-replay/`，第 29 票包外 C 原件位于 `.cache/worktrees/qaplet-m3-29-species-repair/out/29-composed-c-032c6b2/` 与同处 `29-composed-c-win-032c6b2/`。Windows C 报告所引用的两枚 APE 在合入前与 Ubuntu 原件重核摘要。构建无 npm 输入。

第 25、29 票完成声明本地范围，01–30 共 30/48 票完成本地接收。其余原生宿主、实际 64 KiB、耐久、严格证据和发布门禁待验。
