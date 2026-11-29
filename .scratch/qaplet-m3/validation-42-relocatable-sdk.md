# M3 第 42 票可搬迁供应实跑

2026-11-29，Ubuntu 22.04 从固定源码 `e559ef433e78275b27721786c6f25191239d3f6b` 构建 CLI 与静态 SDK。生产配方 SHA-256 为 `54658bc72ced0b44a0125c9a69a3614170cfbbf697ce86ebe89f661a57219746`。封存 ZIP 为 `d6a39c63b25f22f53b069f5b6047cf9495a72ac8353e1509aa6ed0f6696a5a7b`，CLI 为 `866f4e6bded555891e1e704d20e1b5420d3c1b55cb7150a20dc34027386244f9`。供应快照、SDK 成员、能力矩阵、Oracle/npm 锁及实际 loader/provider ZIP 的摘要集中在 `out/qaplet-m3/42-relocated-c-e559ef4/handoff.json`。

- Ubuntu `sdk.py node-example-consume` 在源码树外只用解包后的公开头、双架构静态库、C 源码和文件夹具构建并审核了包外 Host。Host APE 的 SHA-256 为 `32e83dd6f86260b563bd40410869f116efc3edc857c9ecef2f6ecd8112cd072d`。同一份 Host 与 CLI 复制到两个宿主的独立临时目录，分别从应用工作目录执行。执行前后核对原始与搬迁输入，结束后移除临时目录。
- 独立的 `sdk_node_example.py` 监督重放入口支持 Linux 与 Windows，编译入口在 Ubuntu 执行。本票实际重放为 Ubuntu／WSL2 Linux x86_64 与 Windows x86_64，均实测 4 KiB。两端使用 `a10eafcbda4251bf672bac10c90a849838b1236e` 的重放入口，其它执行模块来自固定供应源码。该后续提交只调整重放入口的宿主判定，`consumer-source/receipt.json` 绑定入口字节及原供应身份。
- 两端各通过九项公开重放，覆盖三路 attach/ignore、真实文件字节、复制的 Host Module 和 Event、队满、停止首因、独立应用退出码与执行结果、实时和关闭后查询、close/quiesce/destroy、宿主原始句柄复用及继续存活。真实阻塞 stdout 管道触发工厂拒绝，已借用的 stdin 随回滚退役，宿主继续读取原句柄并重新创建实例。CLI 对缺少入口和相对导入均返回公开解析错误码 14。
- Linux 重放在新网络命名空间进行，仅启用 loopback 供本地 wake 使用，外部连接实测 `ENETUNREACH`（101）。重放进程的有效 capabilities 为零，启用 `NoNewPrivs`。实际进程执行跟踪记录九次固定 loader 启动，Node/npm 启动数为零。Windows 以原生 PE 和 Job 监督运行同字节，产品环境使用空 PATH。Windows 的网络隔离观测保持 `not_run`。
- 原版 Commander 在两端各通过 12 项。原版 Clack 使用固定 Node Oracle 与真实终端，Linux 通过 9 项 CLI 与 12 项包外 C，Windows 通过适用的 8 项 CLI 与 12 项包外 C。Windows 原生 SIGTERM 保持 `not_run`。两端实际提示等待超过 31 秒。第三方文件和原 `node_modules` 均由固定 tarball 另行备料。两个宿主各通过 31 项 Buffer 文件夹具，复验了忽略 stdin 时 `Buffer.concat()` 跳过空片段的修复。
- 七项物理供应负测保留坏 ZIP、坏成员、一致重封后的错误 schema/SDK 版本/ABI 与缺失隐藏 ARM64 archive 的证据。专门合同额外拒绝了用 JSON 布尔或浮点数伪装 ABI 整数的封存包。对 21 份封存声明执行六份类型夹具，开启和关闭库检查均无诊断。固定 `e559ef4` 的独立 Ubuntu 合同执行 538 项，289 项通过、249 项跳过。

| 原件（`out/qaplet-m3/`） | SHA-256 |
| --- | --- |
| `42-relocated-c-e559ef4/handoff.json` | `3508f82a089dc674586a5b30084b1f53035b0c229d11a80ea37e20c3399afc5c` |
| `42-relocated-c-e559ef4/ubuntu-compile/report.json` | `e76b36b3d34effe28cec56e9e95986e060bb7e9f8aef48f1a364486bc52b01cb` |
| `42-relocated-c-e559ef4/ubuntu-offline/replay/report.json` | `f63274277aa9dd5697729f4a12191665a7203159057dd79f8225d74d06d0400a` |
| `42-relocated-c-e559ef4/ubuntu-offline/offline.json` | `62db1eeec192a38d87d9409b19d4467830742acfd5e76366bf2e49518bf815e7` |
| `42-relocated-c-e559ef4/windows/report.json` | `90bb78744c889184c081bac176deb6af535488ad4abeb742a81ec698a7be5be6` |
| `42-relocated-c-e559ef4/package-refusals/report.json` | `914c825471a5845d9f60d04e2fe42fa3089c9666d4ff6344210acb30c7658e96` |
| `42-relocated-c-e559ef4/types/report.json` | `3552222eb7c80bede4487944560bae1b3c4a96b07dae2f0503b49906a5f75e52` |
| `42-relocated-apps-e559ef4/independent-index.json` | `03fb288e5223785d5695740e3a6a234c810dcc7111b4403d24a23e6b8c31d1d0` |
| `reviews/continuation-20261129/42-a10eafc-recipe-comparison.json` | `7604fffdfc772713b9c977432b574b1aaf71e433c178a7cc8bafccedde09ac44` |

Linux 与 Windows 的第 42 票范围均达到 `local_complete`。第 43–46 票消费这套固定供应。原生 Linux ARM64、两个 macOS 架构、实际 ARM64 64 KiB、完整连续性及长期耐久保持各自门禁状态。
