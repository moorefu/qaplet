# M3 #43 · 包外托管子进程 C 重放

本轮复用已发行 SDK 的 `host-process.c`、公开头、两架构静态库和 PE 子程序。Ubuntu 在源码树外重链并审计 `qaplet-process-host.com`。Linux 与 Windows 消费同一 Host 字节。运行和文件重放保留各用例的实际命令、独立捕获及清理观测。

| 正式用例 | 已发行 C 模式 | Ubuntu WSL x64 | Windows x64 |
| --- | --- | --- | --- |
| `36-sdk-retirement` | `--m2-process-node-retirement` | pass | pass |
| `37-execfile-sdk-limits` | `--m3-execfile-limits` | pass | pass |
| `37-execfile-sdk-retirement` | `--m3-execfile-retirement` | pass | pass |
| `37-execfile-sdk-held` | `--m3-execfile-held` | pass | not_run |

第 36、37 票退役模式检查一条实际存活并已 unref 的直接子进程占据唯一额度。自然结束、显式退出、stop 和 FAILED 路径在 Context close 前验收原生退役，直接 close 路径验收 close 前仍存活及 close 后回收。C Host 同时检查公开返回码、回调抑制和 close/quiesce 后的共享 I/O、helper、native handle、注册与引擎计数。额度模式检查 timer 和 listener 的提交前拒绝、独立输出上限、部分输出与 Buffer backing 的保留和释放。POSIX 持有模式验证子进程忽略 SIGTERM，Abort 回调保留输出，该 PID 仍存活且占据额度，随后由 Runtime 收取 wait status。每项实跑的监督器介入前保留进程均为零。

Windows 保留 SIGTERM 持有项的 `not_run`，与已发行 `sdk.py` 消费者范围一致。Linux ARM64、Darwin x64 与 Darwin ARM64 等待各自的实跑原件。Actions 的包外 C lane 选择原生宿主已有的 loader 或 Windows PE 路线，在 POSIX 执行持有模式。`36-spawn-inherit-pipe-lease` 继续等待原本的 CLI 夹具接入，所需观测包括实际空阻塞 stdin 管道的写端持续打开，以及 Host 在命令返回后的 fd 标志。

## 原件和绑定

本地执行使用 Ubuntu 22.04 WSL2 x86_64 和 Windows x64。SDK 原件来自 `240d7f025a3b0c5cfde5821866b7cac7923ddde9`，共同配方为 `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758`。归档 R38 工作流 `46726515973` 的供应源码为 `9b0b7a8596f52f964fa448b4afe211c79fc0ec04`。核对了两份供应的 Host 源码、公开头、两架构库和 PE child 的字节，保留各自独立的 SDK、ZIP 和供应收据身份。

原件路径相对于 `F:/qaplet-m3-build-work-20261201/`。

| 原件 | SHA-256 |
| --- | --- |
| `out/sdk-240d7f0/combined/supply/child-sdk-c/build.json` | `bdbe68c0d1be6eb937d23441a047daabbdeec640de7cffff9f9c7611f97713be` |
| `out/sdk-240d7f0/combined/supply/child-sdk-c/artifacts/qaplet-process-host.com` | `284a9df089ca7b285c1cadf85db9a38c094a8919ef8cb33e7cc90b9c5093ca04` |
| `r44-child-sdk-contracts/linux-x64/lane.json` | `439a9470783707f62858344a090ec87ac5c9d0adf92ee570d6219199d8af5dab` |
| `r44-child-sdk-contracts/win-x64/lane.json` | `219f8876b8858717477f9f909d9267e3cb23cf25cb3f25cfb3fdfd3b30eeb29d` |
| `r44-child-sdk-contracts/originals.zip` | `0dfd4c1cecaaefb8aee1016a0f5e018bb42177ca98b314061b27f2da1662cf7e` |

`r44-child-sdk-contracts/official-r38-binding.json` 保留跨供应成员校验。Windows 与 Ubuntu WSL 从独立解包的原件目录重放各自和对方的收据，确认 7 项原始结果。文件重放使用固定位置和逐字原始输出，核对同一供给的审计产物及实际子程序路线、命令界限、独立捕获的完整字节计数和 supervisor 清理。真实原件的等长断言文本替换和非零保留进程计数分别只使其目标项失败。原件恢复后，重放再次得到全部 7 项结果。

第 43 票继续保持开放。原始行为和规格参见[第 36 票](issues/36-spawn-managed-child.md)、[第 37 票](issues/37-execfile-cancel-maxbuffer.md)与[第 37 票验证](validation-37-execfile.md)。

## Windows 持有原生 wait 执行者

2026-12-02，Windows x64 和 Ubuntu WSL2 x64 消费同一份 Ubuntu SDK。供应源码为 `ac88b9d3800720c7dd19d4b2863be78f80a178a1`，配方为 `4a73986c1929974a891006dbd4846d7ea8ab19492c43fdcb4d30beaa4ab06143`。两端的包外 C lane 分别通过四项，包括 `37-execfile-sdk-held`。原 POSIX 夹具继续核验忽略 SIGTERM 后仍存活的直接子进程。Windows 验收目录将本次证据标为 `controlled-held-executor`。

Windows 包外 Host 使用 SDK 原有 PE 子程序。两条路径均确认 SIGTERM 被拒绝、真实进程提供字节 `R`、Abort 保留首因与部分输出并仅回调一次。SIGKILL 取得真实的 Win32 退出结果，受控夹具在原生 wait 返回给 SDK 前暂停执行者。此时子进程额度仍拒绝新申请，公开计数保留进程和 helper，0 ms 与 10 ms owner drive 均记为 WAIT_TIMEOUT。继续执行的路径在释放后观察 SIGKILL 的 exit 和 close。关闭路径在释放前验证 CLOSED/CLEANING、0 ms 与 10 ms quiesce 的 WAIT_TIMEOUT 和 destroy BUSY，释放后核对完整物理清理。独立 Job 监督器介入前保留进程为零。

| 原件 | SHA-256 |
| --- | --- |
| `execfile-held-supply/child-sdk-c/build.json` | `8459bb83f6eb2f603ad6c8c6774f25c8e168589e3e92e510b28fa5964814db76` |
| `execfile-held-win-x64/lane.json` | `2ddd167136fde0b107237eb52940c9e11cf454a3a22ac5f10289a49da090304e` |
| `execfile-held-linux-x64/lane.json` | `b8875480c34a3910b4099a0fffc8393a236a059f1a6d011603b0e3778cf1ceeb` |
| `execfile-held-final-replay/originals.zip` | `ade1f0ee0738c4ed2a3af25dd67ad9e31ef23c8d419cac284684f2498a078f98` |

[原件和独立回读](F:/qaplet-m3-build-work-20261201/out/sdk-ac88b9d/execfile-held-final-replay/)。文件归档在独立目录中回读取得八项通过。仅置换 Windows 原始文本的持有计数并更新摘要时，严格读取器拒绝该项，另外七项通过。恢复原字节后八项均通过。此轮原件覆盖 Windows x64 与 Ubuntu WSL2 x64。第 43 票继续开放。
