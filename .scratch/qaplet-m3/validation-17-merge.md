# M3 第 17 票合入验收

2026-11-27，`codex/qaplet-m3` 以 `d8bfbe3a5e6ce8c0b01903e50150dd460f4c871c` 无快进合入。第一父提交为 `a4ba9369d5b472fa582c8489ca357ec82bb7d92b`，第二父提交为已审候选 `41fea49e3ac3011ec9d0a4987288798c6c45ff41`，合并树与候选同为 `494c71e79f0f1bb444bb6326212efdec541fb9f6`。主工作区、Git index、候选 Git 对象和冻结供应源码的 778 个 recipe 输入逐字节一致。父规格、设计、覆盖表及 ADR 通过合并差异核对。

## 独立审查与原件

审查 packet 和执行原件都保存在 17 工作树的 `out/`。根审查报告位于主工作区 `out/qaplet-m3/reviews/17-{5924091,41fea49}/review.md`。两次各自固定 base 和 head，Standards 与 Spec 分别重新验包，原件按 SHA-256 和大小核验。

| 复审材料 | 组合范围 `a4ba936…5924091` | 修复范围 `5924091…41fea49` |
| --- | --- | --- |
| Standards packet | `52cac8ff8ba96999ed0e8f9c8b34f83b88a1a73f3f13c66f8df2970c7233c17a` | `2adc5d8351bf32a3f624e0f31f83e1051c008865590807b70b3a5cce4337de4c` |
| Spec packet | `d1981adeddd42cd2c7eae489ed7d72866748f18b1357b245ac7f8d1cd828f79a` | `9f6f77d24623c155ecd97b4ed3d8103a6570c9006b9cc9ddcac0ec7655342cc7` |
| 根聚合报告 | `06fefd18f79a48bfacb2cd7dd8fa0b19da43f3cf5f71b3686b9b98712eb6f2c3` | `3921be257fed40b7228a01b258f6eca24fba88f6f38df92324c161e88c02a767` |
| `review-repair-evidence.json` | `7538e6b6f79b95886c3a9dc2c359d5428ffe5450ddabf49059c509f8f448ccc3` | `d854cb1556bcb6b8140ede9ad9d87cd5f7c687cab7622aae47f561da3ede2431` |

组合 Standards 无规范违反。Spec 的继承 options getter 和无保活者自然退出两项经 `41fea49` 的独立定向复审核销，最终 Standards 和 Spec 均无须修复项。共用 readiness/claim 判断、用命名字段描述 phase selector 和统一 runner 的 60 秒默认值均为可选维护建议。

主工作区 `out/qaplet-m3/17-merge-41fea49/premerge.json` 记录全部四个 packet 的验包和每组所有已选指针的重验，分别为 37 项和 38 项去重原件。两份供应核验分别登记 1,366 和 1,367 个源码 Git blob、610 和 611 个 ZIP 成员和各自的类型声明闭包。

## 实际执行

两组均由 Ubuntu 22.04 供应，Linux x86_64（WSL）和原生 Windows x86_64 分别消费各组相同字节。Node 对照固定为 v24.21.0；npm 输入不适用。

| 供应身份 | `5924091` | `41fea49` |
| --- | --- | --- |
| 完整产品提交 | `59240915e848bb28ccaad3cd1ca482ea40601246` | `41fea49e3ac3011ec9d0a4987288798c6c45ff41` |
| Recipe | `070b8f2eb3300b7aca19baaf79ad3d648782921244cfe9d7aba6e6fe552e6ea3` | `404fedcf3e230aee9cdf38c65c77ebd607e7dec9099558bd893793f3a8dbe242` |
| SDK | `1bae89b0a1d07a849c29e181d163b2bc75757b2c1eebe92aec823b77408d8128` | `dee7773e17122170ac3732fe4d1efaf6e0627466334f89549d9111d069a931b9` |
| ZIP | `dc719a447ed771e7b0c7a9ca6890a61e7e2e7f74c7bd033b84c99c8abd778cb9` | `f62e67cdc7ef1547a309b50bd0117f3a0ad9448d8bfbae87a9d0f5ff5276cd5f` |
| CLI APE | `04eea62b8a98a9dceb24f85ecd0f5945560c82ab6b8a934dff26ec40e4689791` | `a30b9e671667b9290b61c9af47dc98658b13763d38204b3bdf7b6efa91756f96` |
| 默认 Host APE | `d54d95a295d6d514d3c41dfb82563607cf1324d3f84fe9f7986328b011f96934` | `20609c440a6b1f4a6f6ddb7de65bd7525a9e66536eae4f228526cd4ad234e844` |

- `5924091` 广泛组合见 17 工作树 `out/qaplet-m3/17-review2-validation-5924091/`。每端通过 12 项 timer CLI（其中 9 项固定 Node 对照）、11 项 Abort CLI、13 项检查点 CLI、5 项第 18 票执行 CLI、1 项 timer 与 performance 组合 CLI、8 项公开 timer C、6 项终止退役以及 Abort／检查点／第 18 票公开 C 分别 14／21／27 项。普通真实 I/O 组合验证阶段和有限 quota 续接，另外保留受控 GC、三项分配／时钟首因及 held worker 的实际运行记录。held worker 的回调与 TLS 析构器分别持有 native 执行责任，退出前保留容量，quiesce 返回 WAIT_TIMEOUT、destroy 返回 BUSY。实际退出及 join 后才核验 native quiescence 和退役。managed close 与 owner 交付保留各自的证据边界。
- `41fea49` 最终定向复验见 17 工作树 `out/qaplet-m3/17-review3-validation-41fea49/`。每端通过 13 项 timer CLI（其中 10 项固定 Node 对照）、11 项 Abort CLI、8 项公开 timer C 和 14 项公开 Abort C。私有 listener 注册选项隔离继承 getter，公开 options getter 仍按合同求值，listener 容量经回收后可再使用。无其它保活工作的 unref 普通定时器和 Promise timer 在两端均于记录的五秒限时内自然退出。Windows 将一个 timer 恢复 ref 的敏感度对照触发预期失败。广泛组合和第 18 票回归成绩归属 `5924091`；最终候选成绩采用本条定向范围。
- 17 工作树 `17-review2-red-windows-final/report.json` 保存 `1d6bceb` 的 event-target、Promise 顺序及 Abort 容量首轮失败。根审查 `17-7388010/independent-options-isolation-5924091/report.json` 和 17 工作树 `17-review3-baseline-windows/report.json` 保存 `5924091` 的继承 options getter 失败，独立 Windows 对照中固定 Node 退出 0、Qaplet 退出 1。更早供应中的终止存储、GC、首次分配探针以及未通过的本地和旧目录检查继续引用其原始执行身份。见[早期验证记录](validation-17.md)。

## 合入验证与本地接收

主工作区以 Ubuntu 22.04.5 WSL x86_64（4 KiB）运行八条命令，含 `dev.py preflight`、`dev.py context`、timer 和 Abort 嵌入字节核对、能力／类型／version 生成一致性、10 项能力合同、17 项 Oracle 合同（2 项显式 skip）和 2 项 Node 验收环境合同。各命令和外层启动器均正常退出并回收。上下文确认使用仓库根物理 `.cache/`。178 项非 recipe 文件的原始差异均为 CRLF 到 LF，Ubuntu 验证仅为当次子进程使用 `core.autocrlf=input`。合并差异通过 `git diff --check`。

| 主工作区收据 | SHA-256 |
| --- | --- |
| `out/qaplet-m3/17-merge-41fea49/premerge.json` | `ae4fe3a007b87e0384979bbbc240ba1cdb0eb55b6e27af74084a1618de78e8bc` |
| `out/qaplet-m3/17-merge-41fea49/merged.json` | `de16d237bd5503054be58709ac6012646fece31ab5310dabc08127abb4ec2998` |
| `out/qaplet-m3/17-merge-41fea49/ubuntu/validation.json` | `8bcb3ed7796be46e501ef06a72b03fa9f090b44a117e48bddc8a95ac89c15ff4` |
| `out/qaplet-m3/17-merge-41fea49/ubuntu-launch.json` | `cc95070c21aa2b8b0fcbd70d16e35771b19f5abfb60ac1a094df82e4ea9559f4` |

第 17 票声明的本地范围 `local_complete=true`，Execution 为 `completed`，Status 为 `ready-for-agent`。第 20 票的直接前置 17 和 19 均已接收，第 20 票仍待领取。正式 M3、五原生平台、实际 64 KiB 页、耐久、严格证据、独立的 M2 欠项与发布门禁仍开放。能力矩阵维持对应 `partial`／`not_run` 标记。最终验收提交与主工作区状态见同目录 `postcommit.json`。
