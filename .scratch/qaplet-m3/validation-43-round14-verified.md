# 第 43 票 · 第十四轮五原生验收原件复核

2026-12-01，源码 `0d8794b9b3910229064a96e6effdc0557d52c69a` 的第十四轮 GitHub M3 验收全部成功。五个宿主各完成 1,000 次生命周期与 100 次混合资源用例，均通过。八份 GitHub 原始 ZIP 已与公开的 SHA-256 和长度核对。回读使用同一提交的干净快照、各宿主实际记录、Ubuntu SDK 和锁定的 Node、npm 输入。[GitHub 运行](https://github.com/moorefu/qaplet/actions/runs/46605063208)

| 原生目标 | 已通过 | 失败或差异 | 必需项待跑 | 包外解析 C | 产品 CLI |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linux x64 | 262 | 0 | 171 | 15 | 6 |
| Linux ARM64 | 260 | 0 | 168 | 15 | 5 |
| Windows x64 | 259 | 0 | 175 | 15 | 6 |
| macOS Intel | 258 | 0 | 167 | 15 | 5 |
| macOS ARM64 | 258 | 0 | 167 | 15 | 5 |

第十四轮独立回读纳入 15 项包外解析 C、6 项签名 Node 异常事件差分和适用的产品 CLI。异常事件与产品 CLI 的必需缺席路径均用不跟随链接的检查确认。Ubuntu x64 和 Windows x64 各 27 项，其他三端各 26 项。五端原版 Commander 共 60 个子用例通过，Linux x64 与 Windows x64 原版 Clack 的真实终端共 17 个子用例通过，应用组的正式目录仍独立待计分。

Ubuntu 供应制品 ID `15465004480`。配方 SHA-256 `8cf2dd05a41cbb61d0edb4138ad71154141afb308b16f5a77cd05ca13800d279`，SDK `5cbefcc934baaede5e32f12ab14e831b98a449b8b22dce302a91b97936ec9caf`，ZIP `e10523fadc9d3afb25decba5bcbc4ee1f01353ee6f8aa53926430c2fc2f0114a`，CLI `ec194a69684d8568ee8be0af40728a1325a2eb7bc9b40d817f369c8e0e334bbb`。Node 输入制品 ID `15465432384`，npm 输入制品 ID `15465058370`。

| 原生 ZIP | 制品 ID |
| --- | ---: |
| Linux x64 | 15465638832 |
| Linux ARM64 | 15466052394 |
| Windows x64 | 15466931262 |
| macOS Intel | 15467377930 |
| macOS ARM64 | 15467361809 |

原件目录 `E:/qaplet-m3-build-work-20261129/actions-46605063208`。独立读取、各工作负载的原始收据及应用报告位于 `E:/qaplet-m3-build-work-20261129/archive-replay-46605063208`。最终汇总 `archive-replay-summary.json` 的 SHA-256 为 `0b1a1d810d1f3440dd30851d0451a330e27c17366a1fc77659ea116b427326fc`。第 43 票仍为 `in_progress`，后续第 47、48 票继续依赖完整必需目录验收。
