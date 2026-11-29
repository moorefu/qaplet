# 36 · 子进程接受、继承与提前回收复验

第 36 票修复提交为 `692db1faa3f8fd919813e52fb102d79fe8b2d558`。精确验证提交 `ef332b1605dcd9d6b2e3448a8bab81c96fb7f325` 合入第 31 票修复 `f5fbff73595284b1b144e8db1b398cb1d3d43fc3` 及其已验收集成祖先 `87b259f26ca47100ff26be1ec8dcea33a168d6ba`。以下 `out/` 指 `C:\Users\moorefu\AppData\Local\Temp\qaplet-m3-validation-20261129\out`。

Ubuntu 运行 `python3 scripts/dev.py build-sdk --source-ref ef332b1605dcd9d6b2e3448a8bab81c96fb7f325 --output-dir out/31-32-36-sdk-ef332b1`。构建前后均核对固定输入，继续使用主仓库 `.cache/`。供应命令、输入和原始证据见 `out/31-32-36-sdk-ef332b1/{workflow,source-snapshot,sdk-build}.json`。

| 输入或制品 | SHA-256 |
| --- | --- |
| SDK 配方 | `a6a3d6613dcece6cb702ddefb130ef1bef4604c7887043f1a53ec9442f94a2de` |
| SDK 内容身份 | `e8d19093b2c15a2301640150f9f1f3e01a66338723b3195b38c8b32ddfa10545` |
| 封存 SDK ZIP | `f08213f2cf2dc253c53d9d893fd26a6b0252c5a3ad71427d7e006b0d4c713c9a` |
| CLI `qaplet.com` | `a6e0b6e12a78515f773f6aff5024b0ea0a6ca5f14020115b327d2b15af2b0e54` |
| 供应 Host `qaplet-host.com` | `440273c52db8e763b80851b2ee974b8189397c06f3c716a13335bacea69acbd4` |
| Windows 原生子进程 `sdk/process-child.exe` | `f9fd2fad4d8c6240027a0105e95536f1f7583ba5193d0f95bb5085479477f47b` |
| Node Oracle 锁签名验收原件 | `35913d813f2b0edd0ac6e36140038640fa82316e751936faaae01b2f4dba5643` |

## 基线与定向修复

- 将新的公开 C 用例链接到已供应的 `30e6a943d4ba5556890aad0b560c5dc0626cb522` SDK 后，监听限额已满时 `spawn` 抛出 `ERR_QAPLET_LIMIT`，同时公开计数显示 `accepted=1`。Ubuntu 原始输出在 `out/36-red-30e6a94/admission/admission.log`。修复后，同一用例在监听限额满时得到有效子进程。三路公开 Stream `close` 之后才收到进程 `close`，检查点后监听、Stream、进程、I/O 与 native 计数恢复基线。
- 在同一旧提交的精确 CLI 上，阻塞输入管道保持为空且写端一直打开。子进程仍被接受并立即返回 98。原始报告在 `out/36-red-30e6a94/inherit-pipe/evidence/report.json`。修复后，精确 CLI 同步返回 `ERR_QAPLET_UNSUPPORTED`，退出后 Host 保留的管道读端 flags 为 `0 → 0`。新报告位于 `out/36-oracle-ef332b1-linux-v2/inherit-pipe/report.json`。
- 包外 C 通过受管子进程的真实 PID 或 Windows process HANDLE 观察 native 终止。自然、显式 `process.exit`、SDK stop、FAILED 四条路径在 Context close 前达到终止，POSIX 另证实 wait status 已收取。直接 close 路径在关闭前观察到子进程仍存活，并在 close/quiesce 后确认回收。

## 公开 CLI 与固定 Oracle

Linux x86_64 与真实 Windows x86_64 各匹配 8 项，覆盖 native 查找、二进制 stdio、实际文件 inherit、信号、启动失败及 exit、EOF、close 偏序。两平台所有产品用例在监督器清理前的保留进程计数均为零。使用 `scripts/node_child_process_acceptance.py` 和保留的签名验收原件，Node v24.21.0 profile 为 `--require-module --no-addons --unhandled-rejections=throw`。命令、输入摘要、原始流和清理事实位于 `out/36-oracle-ef332b1-{linux,windows}-v2/`。首次运行选用了版本目录的上一级缓存，报告保留为 `not_run`，复跑使用原锁指定的版本目录。

## 公开 C Host

Ubuntu 使用 `scripts/sdk.py package-consume` 从 ZIP 提取公共接口、静态库和夹具，在源码树外编译并执行 109 项，全部通过。报告与原始命令、入口快照和锁复验见 `out/36-package-ef332b1-linux/report.json`。包外 Host `artifacts/qaplet-process-host.com` 的 SHA-256 为 `ec60f589d07eca4f9ced7bb5e0d7dba15094625ebbbe4b9e25aff10a8fdb9a28`。Python 入口写出通过报告后，复用的临时 shell 包装因并行修正 Oracle 缓存参数时被编辑而另外报告解析错误，109 项状态、出厂产物和前后输入均由独立报告复核。

同一包外 Host 和 Windows 原生子进程字节在 Windows 通过 `--m2-process-node-admission`、`--m2-process-node-retirement` 与 `--m2-process-node-limits`。OS Job 监督器清理前保留进程均为零，报告位于 `out/36-process-ef332b1-windows/report.json`。供应 Host 对同三条入口的独立 Windows 重放见 `out/36-supplied-process-ef332b1-windows/report.json`。
