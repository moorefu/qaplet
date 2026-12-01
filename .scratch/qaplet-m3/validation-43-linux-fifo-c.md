# 43 · Linux 异步文件与真实 FIFO

第 27 票原版包外 C Host 及五个固定 JS 夹具接入 [五原生矩阵](issues/43-native-platform-matrix.md)。Ubuntu 从密封包提取公开头、两架构静态库和两个已分发夹具，另输入固定摘要的 Host 和三个原版夹具。Host 在源码树外编译，链接审计核对两个架构。CI 在供应封存后构建同一 Host，Linux x64 与 Linux ARM64 使用各自的固定加载器。原版测试范围见[实施记录](validation-27-implementation.md)和[合入记录](validation-21-23-27-merge.md)。

| 目录项 | 公共观察 |
| --- | --- |
| `27-mixed-logical-fd` | 挂起时同步操作返回可恢复 EBUSY，描述符和游标保持可用。异步关闭撤销令牌并等已接受的读取结束。实际 FIFO 在 Runtime close 前拒绝非阻塞 writer，返回 ENXIO。 |
| `27-held-read-abort-write` | 实际内核 `pipe_read` 和 `pipe_write` 均达到阻塞。前者在逻辑 close 后仍计费，零等待 quiesce 超时、destroy 返回 BUSY，Host 放行后清零。后者仅结算一次 Abort 并保留部分实际字节，以可查询的物理退役和 destroy 结束。原版单槽、外部令牌和额度复用检查同时执行。 |
| `27-whole-fifo-budget` | 借用的逻辑 fd 读取 24 字节刚好符合数据额度，25 字节得到 `ERR_QAPLET_LIMIT`，两次调用及随后 Runtime 关闭都清理完毕。 |

后两个目录项对应原版 Linux 专用合同，分别补充 GX-03 和 AC-M3-06。混合逻辑 fd 还被第 26 票的全平台声明引用，因此 Windows 与两个 macOS 仍保留该项执行缺口。Linux ARM64 已接线，实际结果待 CI。此记录不增加 64 KiB、耐久、受控分配故障或其它平台的执行成绩。该线路使用公开 C 与实际 Linux 资源，无额外 Node Oracle 或 npm 输入。

## 本次执行与回读

集成基线为 `93dc8bf145eae88d0050cd2349c64a35b6b2777d`，验证脚本及 Host 提交为 `ff5184186db12adb8e3e08f653abe2be62bdcef4`，tree 为 `178253efbe14696db28cd7dbcad5e22a43b00adf`。实际供件保留其源提交 `43e36223870b2cf8ff71ddb76670a6b5d0e1a07b` 和原收据。另将 `93dc8bf` 的 Ubuntu SDK 配方逐项与验证提交的 Git blob 对比，1,230 项字节和摘要相同，配方摘要均为 `ad7a688f564edf2b1317067bf0abc2adef94dfe405e24b8ade52cbd09f803b5a`。下列执行成绩属于 `43e36223` 的实际包。

Ubuntu 22.04 WSL2 x86_64 在内核 `6.6.87.2-microsoft-standard-WSL2`、4,096 字节页下通过三项。独立 Windows 进程仅从解包的普通文件读取矩阵，包括固定的编译、审计、命令、实际 FIFO 建立与清理、标准流。原件确认关闭后仍有 1 个读操作和 8 字节。Abort 回调执行时有 1 个写操作、524,345 字节和 1 个仍在 `pipe_write` 的 worker。FIFO 容量为 65,536 字节，Host 从 512 KiB 请求中累积验证 131,072 字节。退役后操作与数据均为零，读写两条路径各观察到一次 Host 回调。

基线目录回归以缺少本路由失败，候选通过九项定向回归。M3 合同发现运行 190 项，跳过 4 项，工作流测试另通过 18 项。Windows 独立回读将原始 `pipe_write` 替换为等长内容并更新摘要，只有实际持有／Abort 项进入失败。恢复原件后再次通过三项。两次矩阵等级仍为 `incomplete`。首次 WSL 编译因 Windows Git worktree 元数据中的盘符路径失败，第二次以明确且核验的 WSL Git 路径及原物理缓存重跑。两次日志均保留。

原件目录为 `F:/qaplet-m3-build-work-20261201/r45-linux-fifo/`。Ubuntu 供应和 C 审计位于同一工作目录下的 `out/sdk-43e36223/combined/supply/`。

| 原件 | SHA-256 |
| --- | --- |
| 供应 `lineage.json` | `41244f8384e60acc460ebef14efbd5e10fc0513992aa655852e802daa0b0a220` |
| 生产者 `sdk/build.json` | `6ba0963815c4d3eb62506d12e54e4481f1e00b68041f484ec03a4afa146c11c2` |
| SDK 身份 | `e5d7ababb52a9e3a598c4a857ed11e2008acdf550ab27956f5aa2a27cfd31616` |
| `qaplet-sdk.zip` | `61c59017e2766c0a24011d022e9e3361695c8a71d6773f737b98d3353cc8ec39` |
| 供件的 CLI `qaplet.com` | `dfad6c2cece5fdaf0ccbd4caf9d00c64f1bac195194f199980ec68f1baa50cb3` |
| Host 的 `async-files-c/build.json` | `67c076d223385460dab3bd66997dba63442e282de399f00921ec0684b0b131f0` |
| `qaplet-node-async-files.com` | `80d71fd1fbe9d20e42a66814c6ca1f742e47cd14e28a6403072e50d5a071da6f` |
| `linux-x64-donor/lane.json` | `c169c5aa582cfb1872727fd4bbe5ad73794cd985de622f754a3eabd9ad76f5f0` |
| `donor-originals.zip` | `a415eec3a8e0a8491e2abf5bb2fa89eaacf4faad12ef40208cd3be8da5cfd10b` |
| `donor-independent-file-only.matrix.json` 与恢复回读 | `cd8fc8ddf3a8339ff560861a3d30dea02d1360522405b845e4c6ab802d3bf9df` |
| `donor-negative-rehashed-inactive-write.matrix.json` | `6df39b791e56bffaa111b7ce4b15f889245dfa9765018096bd068a7c38642e49` |
| `exact-recipe-git-check.json` | `dee7684a1d3ebb53c45b9319ded8a6c2e3fc57a578c36d84640104030807e954` |
