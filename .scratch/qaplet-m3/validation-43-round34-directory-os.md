# #43 R34 目录 OS 合同

2026-12-02，使用 Ubuntu 封存供件 `240d7f025a3b0c5cfde5821866b7cac7923ddde9`、配方 `e40f141ce1cc69ca5d20632ec79761fe59c5a6650573da58e16de9561a2f4758`、SDK `d8487710fe8db299b2bc6fca0fdb30905e40fcd6ba041d2a6f757e1adb8f32a0`。CLI APE SHA-256 `123f3074808bf1f902ea46b540bfeba8cccfcbdc18167b56562c1c1790451825`。四项差分使用各宿主签名锁定的 Node `v24.21.0`。`28-remove-abort` 使用既有 Qaplet 产品夹具，只计产品侧的 AbortError 字段、单次结算和允许的文件副作用。原始的包外 C 路线独立计分。

| 合同 | Ubuntu WSL2 x64 | Windows x64 |
| --- | --- | --- |
| `28-link-metadata-sync` | 通过，POSIX symlink | 通过，目录 junction |
| `28-readdir-linked-tree` | 通过，实际跟随外部目标 | 通过，实际跟随外部目标 |
| `28-remove-linked-tree` | 通过，保留 `target/keep` | 通过，保留 `target/keep` |
| `28-metadata-permissions` | 通过，UID 1000、原生 ext4 `/tmp`、实际 EACCES 和权限恢复 | 目录 DAC 用例不适用 |
| `28-remove-abort` | 通过，产品 | 通过，产品 |

每一侧使用独立创建的临时树。外部目标位于移除范围的同级路径，仍归该临时树所有。原件记录执行前后的链接类型、原始目标、物理同一性、实际文件内容和路径退役。Windows 同盘工作目录沿用第 28 票原始布局。初次跨盘运行使用 C 盘的工作目录和 junction、F 盘的脚本入口。产品元数据出现 `Invalid URL operation`，原始 stderr 为 `F:/qaplet-m3-build-work-20261201/out/r34-directory-os/win-try1/node-fs-oracle-suite-directory-os/28-link-metadata-sync/product-capture/stderr.log`。同盘 Oracle、产品与链接检查均通过。跨盘行为未计分。

入口为 `python -B scripts/m3_native_matrix.py oracle --suite tests/fixtures/node-fs/oracle-suite.json`，对应目标的命令使用固定供件、签名采购报告、Node 缓存，Ubuntu 另使用锁定的 x64 ELF loader。普通目录套件六项在两端仍通过。运行原件位于 `F:/qaplet-m3-build-work-20261201/out/r34-directory-os/{linux,win}-verified`。独立脚本将原件封存为 `file-only-originals.zip`，SHA-256 `5f530c3a48b0f2ec6ed6b67dd513fdde9f26fe1cd94c23eec74b6fc36fcee461`。从新目录解包并由原生矩阵只读回放，Windows 10 项、Ubuntu WSL2 11 项通过。

Windows 负测在另一个副本重写外部目标内容及其摘要，并将一个捕获文件与缺失后续报告行的捕获文件硬链接。回读在读取前拒绝物理别名，拒绝内容改写，缺失行保留未运行。六项普通目录用例和产品 Abort 仍通过。原件与结果为 `immutable-negative-*`。只读回放的矩阵仍是 `incomplete`，其余三个原生平台、实际 64 KiB、独立耐久和剩余合同按原范围报告。

`test_m3_native_matrix.py` 运行 54 项，51 项通过，3 项按宿主适用性跳过。当前 checkout 的 1,230 个配方文件与封存供件逐字一致。
