# 第 43 票 · process 视图包外 C 验收

新增的 `process-view-c` 路线从密封 SDK 的公开头、x64／ARM64 静态库、现有 C Host 和九份原有 JS 夹具链接同一个 APE。编译和 APE 审计在 Ubuntu 完成。五个 CI 原生目标使用这一镜像，Windows 直接执行 PE，POSIX 使用各自的固定加载器。矩阵的 `process_view_c` 选择读取 `lane.json`、构建来源和实际标准流。

八项目录映射覆盖默认 env／path／native 预算及拒绝后的复用、双 Runtime 视图隔离、一个全局监听的容量、普通错误及安全 Proxy 诊断、env 转换期间 stop 的首因、stderr IGNORE 下的 warning 交付、一次操作额度下的 warning 复制拒绝与复用、真实直接子进程所使用的提交快照。隔离用例固定动态导入的相邻夹具。快照用例沿用显式 POSIX launcher 和 Windows 自执行参数，等待两个子进程实际回收，宿主再执行 quiesce 和 destroy。

## 本地原件

从第 20 轮本地冻结供件复制原 SDK ZIP、Ubuntu SDK 报告、启动证据和加载器并重新封存。供件源码为 `c2c8543fece898ccc2a66110ab65df0c2c655b39`，配方为 `46af470acb668ec4ac2bbe3316e34905187ccee810a4839e278cc2f9197c16c4`，SDK 为 `500fd37af1964907b478d85e1f6b9ca29c11211c7d90edadad6c0cee2c1d8741`。SDK ZIP SHA-256 为 `93bf6534c22e6c0311d1910c20f0cabb3b3db61dcc9c975ffd96fbff6626b728`。两端使用的审计 APE SHA-256 为 `28b9cbb14664b98dcc67c901887746ae67bda750a2916841f2f836ed13a8aef0`，大小为 5,910,501 字节。[冻结供件](E:/qaplet-m3-build-work-20261129/m3-r20-url-format-staged-worktree/out/sdk-c2c8543/combined/supply/lineage.json) · [包外构建和审核](E:/qaplet-m3-build-work-20261129/m3-r23-process-view-c-worktree/out/frozen-c2c8543/supply/process-view-c/build.json)

Ubuntu WSL x64 和 Windows x64 分别实跑八项，均完成并通过矩阵回读。逐例校验真实 argv、文件标准流、超时、退出和实际进程组／Job 清理。标准流和隔离夹具核对实际文件身份。在计算摘要或读取标准流之前，用实际普通文件的元数据确认 stdin 为空，且 stdout 和 stderr 合计至多 64 KiB。超额负测记录了三个标准流均未进入摘要读取。warning 复制用例要求两条原文依次写出。其余三种原生目标仍待实跑，矩阵保持 `incomplete`。Windows NTSTATUS、受控 TLS helper、真实 UNC 和 Proxy Oracle 差分继续按各自路线待验。[Ubuntu 原件](E:/qaplet-m3-build-work-20261129/m3-r23-process-view-c-worktree/out/frozen-c2c8543/native-linux-x64/lane.json) · [Windows 原件](E:/qaplet-m3-build-work-20261129/m3-r23-process-view-c-worktree/out/frozen-c2c8543/native-win-x64/lane.json) · [Windows 回读](E:/qaplet-m3-build-work-20261129/m3-r23-process-view-c-worktree/out/frozen-c2c8543/matrix-windows-preflight.json) · [Ubuntu 回读](E:/qaplet-m3-build-work-20261129/m3-r23-process-view-c-worktree/out/frozen-c2c8543/matrix-ubuntu-wsl-preflight.json)

Windows 复核在副本中删除隔离动态导入的夹具收据，并逆序写入两条真实 warning 后更新摘要。这两个用例各自拒绝，其余六个 Windows 用例和八个 Ubuntu 用例仍通过。首次构建因临时路径位于源码树而拒绝，改用 E 盘独立目录后通过。[拒绝对照](E:/qaplet-m3-build-work-20261129/m3-r23-process-view-c-worktree/out/frozen-c2c8543/matrix-windows-negative-preflight.json) · [临时目录拒绝原件](E:/qaplet-m3-build-work-20261129/m3-r23-process-view-c-worktree/out/frozen-c2c8543/build-attempt-1-inside-checkout/build.json)
