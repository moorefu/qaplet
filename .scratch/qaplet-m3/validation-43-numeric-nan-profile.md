# 第 43 票 Buffer NaN 表示差异

原版 `numeric-nan-profile.mjs` 用同一封存 SDK 在 Ubuntu WSL2 x64 和 Windows x64 上实际执行。两端的 Qaplet CLI 与同平台签名 Node v24.21.0 各成功完成八条断言。用例 `10-numeric-nan-profile` 的回读结果为 `pass`，比较结果为 `expected_difference`，`parity` 为 `false`。能力矩阵继续声明 `partial`。两个 macOS 目标和 Linux ARM64 仍为 `not_run`，第 43 票保持 `in_progress`。

| 身份 | 值 |
| --- | --- |
| 产品源码 | `93dc8bf145eae88d0050cd2349c64a35b6b2777d` |
| Ubuntu SDK 配方 SHA-256 | `ad7a688f564edf2b1317067bf0abc2adef94dfe405e24b8ade52cbd09f803b5a` |
| SDK 成员集合 SHA-256 | `7cadd74b8db383a642de8de5d755e9208debd3d4ff9f635fdebcde26c768a4d5` |
| SDK ZIP SHA-256 | `d279dd0001957bf9125a9146ab39c47d4088c88fd8828de0921c1b1c331e0910` |
| 审计的 Qaplet CLI SHA-256 | `dfad6c2cece5fdaf0ccbd4caf9d00c64f1bac195194f199980ec68f1baa50cb3` |
| 封存夹具 SHA-256，1248 字节 | `51a1bd850823ad72fa9b8a26891092cc572b3f636674faa41bbf415acaeaa59d` |
| Linux x64 签名 Node .tar.xz 输入 SHA-256 | `fd8e59d5a511510f6a298afb548f18c7d2b1be404d8b4a27d94fbe49f56cb2d6` |
| Windows x64 签名 Node ZIP 输入 SHA-256 | `158f7685b44de51f6c0df1d153526cbcd3e1bc739a8dfc607721cef75de9e541` |

| Buffer 操作 | 输入字节 | Node 输出字节 | Qaplet 输出字节 |
| --- | --- | --- | --- |
| FloatLE | `0100c07f` | `0100c07f` | `0000c07f` |
| FloatLE | `0100c0ff` | `0100c0ff` | `0000c07f` |
| FloatBE | `7fc00001` | `7fc00001` | `7fc00000` |
| FloatBE | `ffc00001` | `ffc00001` | `7fc00000` |
| DoubleLE | `010000000000f87f` | `010000000000f87f` | `000000000000f87f` |
| DoubleLE | `010000000000f8ff` | `010000000000f8ff` | `000000000000f87f` |
| DoubleBE | `7ff8000000000001` | `7ff8000000000001` | `7ff8000000000000` |
| DoubleBE | `fff8000000000001` | `fff8000000000001` | `7ff8000000000000` |

夹具读取 NaN 并逐条校验写回字节，成功时不打印数据。回读校验夹具的配方、SDK ZIP、两份实际副本、固定调用和退出状态，并读取空的原始 stdin、stdout 和 stderr。Windows 10.0.22000 以 PE 直接运行，Ubuntu WSL2 6.6.87.2 通过锁定 ELF 加载器运行，两端页大小均为 4096 字节。新 CI 步骤只选择已声明差异的两个 x64 目标，另外三个目标的矩阵缺项继续可见。

原始供件在 [封存的 93dc8bf Ubuntu SDK](F:/qaplet-m3-build-work-20261201/out/sdk-93dc8bf-extended/supply/lineage.json)。[Windows 原件](F:/qaplet-m3-build-work-20261201/m3-nan-profile-proof/win-x64-final/lane.json) 和 [Ubuntu 原件](F:/qaplet-m3-build-work-20261201/m3-nan-profile-proof/linux-x64-final/lane.json) 同时由 [Windows 回读](F:/qaplet-m3-build-work-20261201/m3-nan-profile-proof/windows-file-only-checks.json) 与 [Ubuntu 回读](F:/qaplet-m3-build-work-20261201/m3-nan-profile-proof/ubuntu-file-only-checks.json) 确认。回读进程设定了禁止启动子进程的审计钩子。Windows 拒绝四份单独的替代证据，含重新计算摘要的 stdout、相同长度的替代夹具、另一路真实的空 stdout 与重新计算摘要的 Node 可执行文件，随后从未改动的原件重新取得相同结果。早期执行因签名输入目录与 Oracle 用例目录重名而停止，其原件仍保留在同一证明树下。
