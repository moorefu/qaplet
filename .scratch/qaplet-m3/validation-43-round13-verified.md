# M3 第十三轮 GitHub 原件复核

`codex/m3-acceptance` 的 `fba4ca49a36e9d4e74ad98f873fee72464926303` 首轮 GitHub 五原生作业全部通过。原始 Ubuntu 供件、签名 Node 输入、npm 输入与五份原生 ZIP 均按 GitHub provider 的字节长度和 SHA-256 核对，再使用该固定提交的读取器独立回放。 [GitHub Action](https://github.com/moorefu/qaplet/actions/runs/46599634325)

Ubuntu 供件 ID `15463570655`，recipe SHA-256 `4ed5038a5f5955c6108f8985d8029d716f98455cd877fa80c9a863c22abd96e3`，SDK 集合 SHA-256 `0103266339ecad37fffde0ca99157e1c0fa9728fc843b932b2d13ee4caf20762`，实际 SDK ZIP SHA-256 `07c1b7b305b092e453f7a3038d3c79d12d7cb1982d49016c643ef8a5eab832b4`。

| 原生目标 | 通过 | 失败 | 必需待跑 | 长等待仍存活时刻 Qaplet／Node 秒 |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 235 | 0 | 198 | 31.147／31.044 |
| Linux ARM64 | 234 | 0 | 194 | 31.171／31.021 |
| Windows x64 | 232 | 0 | 202 | 31.138／31.050 |
| macOS Intel | 232 | 0 | 193 | 31.377／30.942 |
| macOS ARM64 | 232 | 0 | 193 | 31.027／31.040 |

各目标增加八项 AbortSignal 包外 C、五项签名定时器差分和一项实际长等待。长等待同时核对程序自身的 `performance.now()` 断言及监督器实测的子进程存活时刻。五个平台分别通过 1,000 次生命周期和 100 次混合场景，并各回放通过 17 项普通检查点 C、4 项受控检查点 C、5 项 Path/URL C 和 12 项普通模块格式 C。原版 Commander 五个平台各通过 12 项。Clack 实际终端回放通过 Linux x64 9 项和 Windows x64 8 项。

原件位于 `E:/qaplet-m3-build-work-20261129/actions-46599634325`。回放位于 `E:/qaplet-m3-build-work-20261129/archive-replay-46599634325`，汇总 `archive-replay-summary.json` 的 SHA-256 为 `f4a9210bbfac0055e2e69b73b93c02b05d0d3231922307f5ad47a947da11a948`。第 43 票仍为 `in_progress`，矩阵为 `ci-partial`，每台尚有 193–202 项必需用例。
