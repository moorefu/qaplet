# 36 · 托管直接子进程验证

## 来源

产品提交为 `7e02d5677296094eeda1365bb77501f6e27ea773`，已合入验证时的 M3 集成提交 `f737f13f1bbd1b9a0e95a8f137d7a92f91df7732`。Ubuntu 使用 `python3 scripts/dev.py build-sdk --source-ref 7e02d5677296094eeda1365bb77501f6e27ea773 --output-dir out/36-sdk-7e02d56` 固定检出并编译，沿用 D 盘主仓库物理 `.cache/`。以下 `out/` 位于验证 checkout `C:\Users\moorefu\AppData\Local\Temp\qaplet-m3-validation-20261129`。

| 输入或制品 | SHA-256 |
| --- | --- |
| SDK 配方 | `f788a8e1f17d27003f2a809593c5fcc71ad16445babc6715ea6bece4af9d275a` |
| SDK 内容身份 | `db43b11d1c4ec25cb0d224a689a035a25a946f322eba2f56a253e93e9e671f13` |
| 封存 SDK ZIP | `3b5faf11c1beaa591f0463b638d9491d4a0614ba86ff8d10008310fc92e1445a` |
| CLI `qaplet.com` | `37a5081020a930fc1a9b93e9e5fc0c72fad1babd4f79adce82fdf56c1ac09785` |
| 供应 Host `qaplet-host.com` | `b947d66e5ddace9c5d586f76b08694b2f842245425f9bc23ab9663f45aa5ea4f` |
| 原生子进程 `sdk/process-child.exe` | `f9fd2fad4d8c6240027a0105e95536f1f7583ba5193d0f95bb5085479477f47b` |
| Node Oracle 锁 | `ff162d00109a6c5d1bbb8789adeedcda15f5adb732fa784adad740fba42eac2d` |
| 对应签名验收原件 | `35913d813f2b0edd0ac6e36140038640fa82316e751936faaae01b2f4dba5643` |

供应记录在 `out/36-sdk-7e02d56/{workflow,source-snapshot,sdk-build}.json`，包含原始命令、锁、架构、打包输入与实际工具链。Windows 使用同一 Ubuntu 供应的字节。验收输入为 JavaScript 夹具和原生子进程。

## 公开 CLI 与固定 Oracle

Linux x86_64 与真实 Windows x86_64 各匹配 8 项。固定 Node v24.21.0 读取已验证的原归档与当前锁签名验收原件，启动 profile 为 `--require-module --no-addons --unhandled-rejections=throw`。Linux 和 Windows Oracle 可执行文件 SHA-256 分别为 `7fde7b8afa198da66257f42ee2001d874c7355631e6d1579a5fb5ef1f246df4c` 和 `ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32`。

| 夹具 | 已观察行为 |
| --- | --- |
| `flood` | ESM 和 CommonJS 内建身份，真实 stdout 按序 1 MiB，独立 stderr，`spawn`、exit 37、两路 EOF、`close` 的偏序 |
| `context` | 相对 PATH 查找、实例 cwd 与 env 及接收后修改，Windows 实际 `.exe` 文件，Unicode、空格、引号和元字符 argv |
| `stdio` | 默认子流、pipe stdin 回写、实际文件 inherit、显式 ignore 与二进制 stdout/stderr |
| `signal` | Linux 实际 SIGTERM/SIGKILL，Windows 实际强制终止 SIGKILL 与其 wait 状态 |
| `edges` | ENOENT 错误字段与 error/close，进程仍等待时两路 EOF，子进程仍存活时原生 EPIPE 回调与事件 |

按组使用 `scripts/node_child_process_acceptance.py --case GROUP`，显式传入供应报告、制品、当前 Oracle 缓存和签名原件。逐组执行命令、输入摘要和原始流在 `out/36-compare-7e02d56-{linux,windows}-v2/GROUP/`。两平台的每项产品执行在监督器清理前均有零保留进程。

同一 CLI 的 Linux 与 Windows 定向探针各通过 2 项。关闭实际实例 stdout 映射后，inherit 返回 `ERR_QAPLET_UNSUPPORTED`。实际子进程验收 4096 字节后关闭 stdin，128 KiB 写的余量以 EPIPE 结束，回调和错误事件各一次。命令、夹具身份和原始流在 `out/36-product-supplement-7e02d56-{linux,windows}/`。

首个 red 使用旧供应 `e27035a`，闭环为 Oracle 的真实子进程输出与生命周期通过、旧 Qaplet CLI 的内建模块拒绝，原始记录位于实施 worktree `out/child-oracle-{linux,windows}-red-v2/`。首轮冻结供应 Oracle 进场被历史签名原件锁摘要拒绝，记录保留在无 `-v2` 后缀目录，当前锁原件用于实际验收。

## 包外 C

Ubuntu 的 `scripts/sdk.py package-consume` 从封存 SDK 提取公共头、静态库、公开 C Process Host 源与 PE child，107 项全部通过。记录为 `out/36-package-7e02d56-linux/report.json`。包外可执行文件 `out/36-package-7e02d56-linux/artifacts/qaplet-process-host.com` 的 SHA-256 为 `2b807f18a4e09ea2ad629fee486a5be14ab359fb80d062e995919613a4020264`。

两平台使用该文件进行 `--m2-process-node-retirement`，通过一槽低限下的 unref 保留计数及自然结束、显式 exit、SDK stop、FAILED、close 五个路径的回收。Linux Host 通过 `waitpid` 观察回收，Windows Host 通过原生 process HANDLE 观察终止。Windows 监督器清理前保持零保留进程，命令和原始流在 `out/36-package-7e02d56-windows/`。失败的两次早期诊断留下各一个生成的入口文件，已按 SHA-256 保留原件并移除临时副本。

## 声明边界

支持直接托管的 `spawn`。Windows SIGKILL 调用实际 Win32 强制终止，Windows SIGTERM 返回 `ERR_QAPLET_UNSUPPORTED`。Windows 替换环境仅使用实例输入。inherit 使用实例授权映射，Windows 限于同步文件与管道，无法安全继承的流返回 `ERR_QAPLET_UNSUPPORTED`。execFile 由第 37 票负责。当前实际平台范围为 Linux x86_64 和真实 Windows x86_64。43–48 票承担其余平台与完整组合门禁。
