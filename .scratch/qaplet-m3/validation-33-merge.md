# M3 第 33 票合入验收

固定源码 `063ef2b261588e5ff511ce01d6e1b6244def75a0` 由 Ubuntu 构建，`d71a1777390e1aaf3a9222476743c54689e4a284` 无快进合入。两者的树均为 `05be96e045ac9e0e4b95ca12ff97edeeef037d31`。Standards 和 Spec 原审材料基于 `bb5c852`，修复材料基于 `063ef2b`，两组共四份 packet 均通过完整性与轴边界验证。材料位于 `out/qaplet-m3/reviews/continuation-20261129/` 的 `after-30/33/` 和 `33-repair/`。修复 `16d0f8d` 对应[续审记录](review-32-33-36-continuation.md)中的两个第 33 票补项。

- Linux 和 Windows x86_64 各通过四项固定 Node v24.21.0 差分，覆盖实际重定向到 EOF、回调及 Promise question、配置选项和实际文件输入。两端的公开 `rl.write()` 回归均报告 `RangeError` / `ERR_QAPLET_LIMIT`，拒绝时无行交付，之后可交付 `recovery`。低额度包外用例也验证拒绝前的暂停、待结算 question、CR 和不完整 UTF-8 状态。两端的固定 Node 与修复制品均通过同步 `line` 监听中重入写入的 `out/qaplet-m3/frontier-next-tracers/33-reentrant.cjs` 对照。Windows 沙箱中的管道探针超时，原生 Windows 对同一制品的文件和管道重放均通过。
- 供应 SDK 的包外验收 profile 在 Ubuntu 通过 7 项，在 Windows 通过 4 项，分别含 6 项和 3 项 C 消费者用例及 1 项默认额度 CLI。Ubuntu 的 C 用例覆盖 stop 和 FAILED 后的监听释放。两端从相同 C APE 运行受控普通文件读取，Context 关闭时 JS 监听和存储已释放，执行者仍保留 native read 和操作数据。零等待 quiesce 返回 `WAIT_TIMEOUT`，destroy 返回 `BUSY`。放行后验证真实读取的字节、native quiescence、destroy 和迟到输入未交付。普通 OS 重定向和受控读闸分别保留原始记录。
- 合入工作树通过 readline／Buffer 嵌入检查、能力生成检查及 12 项能力合同。第 34 票负责交互编辑、终端粘贴和未完成 escape 缓冲。其他原生宿主、实际 64 KiB 页、耐久、严格证据和发布门禁待验。

Ubuntu 供应通过 115 条命令。构建无 npm 输入。以下原件相对于临时供应目录 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/33-sdk-063ef2b/`，相邻目录保留实际命令、日志和输入身份。

| 对象或收据 | SHA-256 |
| --- | --- |
| SDK 配方 | `18d70647c55688b0de703167177c5d4ab84a0d142b08989f2d16e8d8ab574098` |
| SDK 聚合 | `d7120640a4b9c140273990be88417342cefed342f751a2805e66dbc348c2c6b1` |
| `artifacts/qaplet-sdk.zip` | `0f75c09ac3d366b041b9d4a6c99530e22103472382595f210486f6b8a6da1ae3` |
| `artifacts/qaplet.com` | `48a0ceb42e6c245c96abc8ea49a24b7f4ec20f1c9e43bec073b525396c060b7f` |
| 包外 C APE | `b742b0f5fe1690f252a800295407b7dcbfdb3e65b859a0110db6829d36487abc` |
| `workflow.json` | `351c4b1e905a453761c8828eb8b16bb5a58c0668f4febd511a960cbbe71de8fb` |
| `sdk-build.json` | `180e6c30e35e884fd08f4780939563f53cb3b207f1d23c716c1ff5a0b0e80474` |
| `external-c/report.json` | `36d32beecaae9342c53ebc293adf15a7b692ccc6697ec1d136b332dc326513e1` |
| `external-c-windows/report.json` | `3dde4637305af1938f1eb68170420507fd9be7e07996550fd9bb08696b075dbb` |
| `oracle-linux/report.json` | `13049a7e796db8bcca6df4a09451a28f284e255afd54e70e80f5647a7c81e9ad` |
| `oracle-windows/report.json` | `0f60ed9e09c0da09065b25b059165e25e46f1c6746b275bb5483a032ca0e4a25` |
| `tracer-ubuntu/report.json` | `67bbf7ae5c7bb8f5acc7e768e303ce6332280fe452c35b145284a37eb99469e6` |
| `tracer-windows/report.json` | `c39800afd46575a67f9be7f170640cf839f7f5a1b56397d66a2d6a4782af59ff` |
