# 第 51 轮五平台原件回读

2026-12-02，固定提交 `923caf0ccdedf57f4b27559b908c90744b1ea3ea`。[M3 GitHub Actions](https://github.com/moorefu/qaplet/actions/runs/46813323832) · [M0 GitHub Actions](https://github.com/moorefu/qaplet/actions/runs/46813323903)

按 GitHub 发布记录复核了十五个原始归档的大小和 SHA-256，包括五份共享供应以及五个目标各自的主包和 Oracle 分卷。Ubuntu SDK 包包含 957 个成员，1,231 个配方文件与固定提交逐一匹配。签名 Node 归档包含锁文件在内的六份签名来源文件，以及五个平台的原包。七个 npm 包的原始 tarball 与锁定的 SHA-512 一致。[归档和目标结果](F:/qaplet-m3-build-work-20261201/archive-replay-46813323832/archive-provider-recheck.json) · [SDK 供应核对](F:/qaplet-m3-build-work-20261201/archive-replay-46813323832/verified-provider-supply.json) · [签名 Node](F:/qaplet-m3-build-work-20261201/actions-46813323832/verified-signed-node-provider.json) · [npm 原件](F:/qaplet-m3-build-work-20261201/actions-46813323832/verified-npm-provider.json)

| 原生目标 | 用例通过 | 待运行 | 已执行未通过 | 生命周期 | 混合资源 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Linux x64 | 424 | 8 | 0 | 1,000 | 100 |
| Windows x64 | 417 | 14 | 0 | 1,000 | 100 |
| Linux ARM64 | 409 | 17 | 1 | 1,000 | 100 |
| macOS x64 | 400 | 22 | 0 | 1,000 | 100 |
| macOS ARM64 | 399 | 22 | 1 | 1,000 | 100 |

两个 ARM64 原生目标的 `08-c-precheck-heap` 在构造输入时触发 `MEMORY_LIMIT`。两份 stderr 的 SHA-256 均为 `40bede879c0d89ab4e342f0201e9710a73802cb83cf72a67375d39f7deff5844`。两端的堆压力和包裹 GC 通过。两个 macOS 目标的 `package-cache-files` 和 `module-format-os` 在签名 Oracle 探针启动前拒绝了宿主读数，对应用例保持待运行，原始作业保留失败。[Linux ARM64 诊断](F:/qaplet-m3-build-work-20261201/m3-path-url-engine-923-arm64-qemu/verified-hosted-arm64.json) · [macOS ARM64 作业](https://github.com/moorefu/qaplet/actions/runs/46813323832/job/143231347878) · [macOS x64 作业](https://github.com/moorefu/qaplet/actions/runs/46813323832/job/143231347933)

同提交 M0 的实际 Linux ARM64 来宾测得 65,536 字节页，241 项 SDK 合同独立回读通过。Full Core 的六个目标、235 项和 13 份内层原件复核通过。M0 总门槛失败，Windows SDK 批次在 `m2-process-node-admission` 观察到托管关闭时的原生回收线程尚未退出；托管原件和受控复现分别留存。[64 KiB 原件回读](F:/qaplet-m3-build-work-20261201/m0-native-replay-46813323903/verified.json) · [Full Core](F:/qaplet-m3-build-work-20261201/m0-native-replay-46813323903/full-core-independently-replayed.json) · [Windows 失败原件](F:/qaplet-m3-build-work-20261201/actions-46813323903/windows-child-admission-923-diagnosis/hosted-selected-case.json)

第 43 票保持 `in_progress`。后续候选的复测和正式判定保留独立提交与供应身份。
