# 第 43 票 · 第二十四轮五原生作业与归档回读

2026-12-01，源码 `3b80bd409dec5ed9e975b61bf38a52da229d0dda` 的五个原生作业均完成了 1,000 次生命周期和 100 次混合资源验收。八份原始 ZIP 已按 GitHub 登记的 SHA-256 和长度逐一复核。独立回读使用该提交的 Git 快照、原始 Ubuntu 供件和锁定的 Node、npm 原件。[GitHub 运行](https://github.com/moorefu/qaplet/actions/runs/46677632947)

| 原生目标 | 独立回读通过 | 归档缺失 | 必需项待跑 | 原生制品 ID |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 307 | 8 | 118 | 15503884014 |
| Linux ARM64 | 304 | 8 | 116 | 15503733680 |
| Windows x64 | 304 | 8 | 122 | 15503913699 |
| macOS Intel | 302 | 8 | 115 | 15508640436 |
| macOS ARM64 | 302 | 8 | 115 | 15503544935 |

与第二十轮相比，独立回读在每台宿主新通过 13 项，涉及文件系统 C、退出和自然结束、检查点 CLI。每个原生作业的 process 视图 C 收据均记录八项通过。ZIP 保留了各项的标准流，省略了空工作目录，因此独立读取器拒绝为这八项计分。原始 ZIP 按原样保留。

修复提交 `8e7717f64bc3932c9cfd597d3d099199f1d32031` 在进程返回后留存工作目录文件。Ubuntu WSL x64 和 Windows x64 使用原封存 APE，各通过八项实际执行和只含文件的 ZIP 独立回读。删除一个工作目录只让对应的一项被拒绝。主矩阵继续等待新 GitHub 原件。[本地修复验证](E:/qaplet-m3-build-work-20261129/m3-process-view-transport-fix-worktree/out/archive-validation/summary.json)

供应制品 ID `15505605346`，配方 SHA-256 `978d5646ab3d01e3e4780c1eafce4c22fda78bd590598a5b84054a9fe7694060`。Node 原件 ID `15504730380`，npm 原件 ID `15505315070`。原件保存于 `F:/qaplet-m3-build-work-20261201/actions-46677632947`。集合回读 `F:/qaplet-m3-build-work-20261201/archive-replay-46677632947/archive-provider-summary.json` 的 SHA-256 为 `58d3332ac8616c859434451080cfedc018d7bfb19a1589527fe129a2d3ab85b7`。第 43 票继续为 `in_progress`，第 47、48 票依赖完整矩阵。
