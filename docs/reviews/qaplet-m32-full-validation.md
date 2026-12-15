# M3.2 依赖验收与 M4–M8 开发输入

2026-12-15。C 的受验提交是 [4ec3f1e3](https://github.com/moorefu/qaplet/commit/4ec3f1e3d2c1b960b7f539b6ac79c3665d369d5d)。[M0 Full](https://github.com/moorefu/qaplet/actions/runs/49497992601)、[M3](https://github.com/moorefu/qaplet/actions/runs/49497992466)、[SCM](https://github.com/moorefu/qaplet/actions/runs/49497992558)、[Job](https://github.com/moorefu/qaplet/actions/runs/49497992453)、[仓库工具](https://github.com/moorefu/qaplet/actions/runs/49497992462)和[基础检查](https://github.com/moorefu/qaplet/actions/runs/49497992638)均成功。晋级只改变统一锁状态并撤销六个工作流的临时授权。所有验收判定绑定[候选锁](../../toolchains/m32-1cbb32a0-c1.lock.json)及各自的 Ubuntu 供应。晋级后在 Ubuntu 清空候选授权，重新核对构建锁、QuickJS 源码、Cosmopolitan 归档、解压树和编译器版本，构建输入 ID 保持不变。

| 对照 | A | [B](qaplet-m31-full-validation.md) | C |
| --- | --- | --- | --- |
| 源码 | 998e8a41 | e71e35c2 验收，ebf883f3 固定 | 4ec3f1e3 验收 |
| Cosmopolitan | Nightly 41169443573 / 13031425078 | 重发 5.1.0 / 880037446 | 与 B 相同 |
| QuickJS | 28335104 | 28335104 | 1cbb32a0 |
| 补丁 | 15 | 15 | 11 原样保留，4 移植 |
| 双架构 CLI 字节 | 5,907,504 | 5,975,975 | 5,977,791 |
| 本地 SDK ZIP 字节 | 31,500,834 | 31,948,163 | 31,993,317 |
| 已有输入缓存的 SDK 构建秒数 | 323.217 | 358.997 | 368.515 |
| Embed SDK | ABI 1 | ABI 1 | ABI 1 |
| Linux x64 Fast | 241 | 241 | 241 |
| Windows x64 SDK | 本地 239，链接项受限 | CI 240 | CI 240，含链接项 |
| Linux ARM64、macOS 两架构 | 沿用历史，未重跑 | 各 241 | 各 241 |
| 实际 64 KiB | 沿用历史，未重跑 | SDK 241 | SDK 241 |
| Oracle 及应用 | 本地 Commander 12，其余沿用历史 | 五原生及真实 CLI 通过 | 五原生及真实 CLI 通过 |
| 生命周期、长测、断网双构建、严格判定 | 沿用历史，未重跑 | 适用合同通过 | 适用合同通过 |
| 冷启动 ms / 空闲 RSS KiB / CPU % | 9.33 / 1976 / 0 | 9.25 / 2224 / 0 | 9.20 / 2224 / 0 |

构建时长取本机 Ubuntu 的 `sdk-build.json` 起止时间，每组仅一次，未计网络获取。供应目录依次为 `out/m31/sdk-a`、`out/m31-full/b7/sdk-b7`、`out/m32/sdk-c1-r2`。B7、C1 只按与正式供应核对过的文件复用结果。表中 ZIP 大小和耗时属于本地样本，未做清空输入缓存的全量构建计时。启动测试另分可执行文件私有页冷、热两组，宿主底层缓存不可控。

A、B、C CLI 的 SHA-256 依次为 `855eacf4a7c48d96562eed123d1e14b30fed3e19aa0192cf46124dc7161db957`、`de61e199b84341099b20fea478dab98694cd2a2bca4866087f2e6544d1288f74`、`4d9b614f0ec4d4c62ddb25ef5915dc936e6954b5a2fde990bd3771eb288e59e0`。8 轮本地对照、76 个上游提交及全部补丁理由见 [QuickJS 核对](qaplet-quickjs-upgrade-1cbb32a0.md)。A 的旧成绩只用于比较。按 `out/m31-full/b2-preserved.sha256` 重算 B2 的 1,219 项原件共 1,212,941,953 字节，摘要全部吻合。旧 5.1.0 资产 877709509 及原始性能数据另存，不混入重发包的成绩。

## 身份和复核

- QuickJS 固定 `1cbb32a0b5d235b04cfffb55889958b4ea147fed`，Git 树 `d08f3db052d423cc263fb5509a2c78b7fe03920f`，补丁集 `d4542e593d011451d6d95b634193aac02f7aecb82cbfd7b7fadd5937d2a9906d`，处理后源码 `259c6c547e305772b6871537df258681661680b01aae43f792ef4dba2aa3d03e`。VERSION 仍是 2026-06-04，不能用于单独选缓存。Cosmopolitan 沿用 B 核准的 5.1.0 重发包，tag 提交 `3b5cef4ad7a0c6b5e7517491d97eaeae9565278c`，资产 `880037446`，443,880,999 字节，SHA-256 `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69`。沿用 B 的配方、SYSLIB 11 及辅助程序审计。
- 受验锁 SHA-256 为 `6d6e12c4f782ead33a40891b783b3da8f0e2e5f82967f0392ae10aa6be4e822b`，晋级锁为 `d5a03e5fd7f716d68c83ce3ac3ad2a02fe6117fd30ff2c81c5bd3f584932ac16`。构建 input_id 为 `d4527221d29c0be4ba3fd44e5be12dc21b4a1fc25b3694e6cd64db467be948ac`，SDK 配方为 `809562a958a94ba946f283a09ffe0e2d9cd154c6fe6d6158e72bd0c70388895c`。
- M0 / M3 独立 Ubuntu 供应的 SDK ZIP 分别为 `9694e68d6cf28df75eb27985afbfd495145b4a728cfdb7be82eb58b98b15619e` 和 `b57927c877c41d81c6407f0703d204640c420e1491646ea2c76eccafb7f0e8a7`。每份有 958 项，差异只涉及 12 个 map 和构建日志、三个 qaplet-host 文件及清单的 artifacts。`host-runtime.c` 的 `CHECK` 通过 `__FILE__` 记录不同构建目录。不能跨用测试宿主或声称完整 SDK ZIP 可逐字节复现。两份供应和本地 C1 的 CLI、公开头及两架构静态库逐一同字节。A/B/C 的公开头、各 404 个 `qaplet_` 符号一致。
- Linux x64 与 Windows 各通过 Commander 12 项，Clack 分别通过 9 项与 8 项。签名 Node v24.21.0、CJS/ESM、JSON 属性、导出名、异常、拒绝批次、退出、配额和关闭等沿用现有矩阵。Linux 另跑包外 C 112 项。未引入外部扩展、网络产品或新资源接口。

## C 实测

| 原生宿主 | C SDK | M2 | M3 通过 | 已登记差异 |
| --- | ---: | ---: | ---: | ---: |
| Linux x64 | 241 | 70 | 431 | 1 |
| Linux ARM64 | 241 | 70 | 427 | 0 |
| Windows x64 | 240 | 77 | 430 | 1 |
| macOS x64 | 241 | 70 | 422 | 0 |
| macOS ARM64 | 241 | 70 | 422 | 0 |

M3 合计 2,132 项通过，`not_run` 和 `nonpassing` 均为空。Linux x64 和 Windows 各有一项已登记差异 `20-node-process-unsettled-custom-diagnostic`。五台原生各通过 1,000 次生命周期。Windows 的 `qaplet-host.module-symlinks` 按 [SDK](../../scripts/sdk.py) 和 [矩阵](../../scripts/sdk_matrix.py) 合同为可选。本机环境受限时保留 blocked，托管 Windows 实际运行并通过，见 `ci/m1-m2-originals.json`。严格回读记录相对于 `out/m32/host1/` 的路径和 SHA-256 如下。

| 范围 | 判定文件 | SHA-256 |
| --- | --- | --- |
| M0 Full | `ci/full-strict-5.json` | `d8dd048c860890676b0a9bdd56bdc85778c90ddc02029256b5dab4de9ab92009` |
| M3 | `replay-2/native-evidence.json` | `9f5b928a1afd0e7c2a59250e3d3797176adfc7a083d77de0649dae2e55a486c5` |

两台 ARM64 原生和全系统来宾独立计分。Linux ARM64 页大小 4096，Apple Silicon 16384 且未转译，来宾 65536。三者均通过 quickjs_eval.c 对 bit 47 的合成指针往返。双编译静态断言确认 ARM64 的 JSValue 长 16，8 字节对齐，数据和 tag 位于偏移 0、8，x64 值长 8。两台原生的 pthread TLS 在 join 后各记录一次析构。Apple Silicon 的已核对加载器和原生生命周期记录见 `ci/arm64-verification.json`，1000 次生命周期和 100 次混合循环分别用时 163737、16604 ms。64 KiB 的 9 条补充轨迹覆盖持续生命周期、混合、公开 API、Checkpoint、C 资源、TTY、平台双侧与签名 Node。

| 长测 | Linux x64 | Windows x64 |
| --- | ---: | ---: |
| 混合循环 | 10000 | 10000 |
| 混合耗时 ms | 1541541 | 1945409 |
| 含预热的静止记录 | 10003 | 10003 |
| 持续运行 ms | 3601301 | 3600416 |
| 持续运行批次 | 2406 | 2406 |

两台的静止记录中端点、反应器、物理 I/O、工作操作、辅助线程、进程、流对象和 backing 计量均归零。运行中的句柄或保留容量不计作物理清理。Linux 混合循环比 B 多约 39%，B 使用 AWS 内核，C 使用 Azure 内核，不能单凭两条 CI 记录归因。相同 Ubuntu 机器用原版宿主按 B/C、C/B、B/C、C/B 顺序补测，每次 100 个循环，中位数为 9388.5 和 9160.5 ms。未复现同量级差异，保留长测差异和宿主不确定性，不调整预算。

## 严格判定与回滚

验收目录为 `out/m32/host1/`，提供方目录为 `out/m32/remote/`，原 ZIP 在 `.cache/downloads/ci/`。M0 Core 解包核对 13 份内部传输，另选 SVC 原件及本地 4 KiB。34 项严格回归无跳过。B2 清单的 43 项本次全部按必需项重新执行，详见 `conditional-43-readback.json`。M3 的 6 份供应、10 份原生与 Oracle、2 份长测经 `replay-2/native-evidence.json` 复核。九个适用范围均通过。读取器的历史 `formal_m3` 和 `historical_m2` 仍为 `incomplete`，历史 M2 独立认证未重签。`release_ready=false`。

本地断网复验见 `local-offline/offline/offline-integrity.json`。两次独立构建的六个受检二进制文件逐字节相同，复制后破坏的输入均在执行前被拒绝，已验缓存保持不变。该检查不涵盖上文含构建路径的完整 SDK ZIP。

晋级后，`pinned-audit.json`、`pinned-quickjs.json`、`pinned-toolchain.json` 通过，`pinned-rejection.json` 记录传入原候选授权时按预期拒绝。无授权的 Ubuntu 普通检查见 `out/m32/check-pinned.json`，共 1,120 项，849 项通过、271 项条件跳过。该本地检查与上述基于完整供应逐一验证的 43 项分别计数。

保留初次失败。CI 生产者不能直接和本地来宾组合。改用本地构建的 4 KiB 输入，并补齐 APE 生产者和专门供负测移除的 64 KiB 报告。I/O 第 10 项改用其要求的实际页大小为 65,536 字节的来宾。来宾锁与夹具的原始路径必须出自同一源码目录。Windows 检出的 `types.ts` 及无扩展名的 `plain` 有 CRLF，首次 M3 读取拒绝两个用例。再次读取使用 Git 对象验证过的 LF 源码和脚本，原件不改写。存储观察和引擎测试的最终 sanitizer 原件是 `out/m32/native-wrap-storage-r7.log` 和 `native-wrap-iteration-r7.log`。审查意见见[独立审查](qaplet-m32-independent-review.md)。

回滚引擎用完整提交 `ebf883f3255ecf8250b0f4615e5a60019f50fb21`，回滚两项依赖用 `998e8a41c17e286e1b8e30e299a053a33f608087`。在干净检出使用对应锁和旧归档，重验来源后重建，不跨引擎搬用对象、字节码或 SDK。Nightly 与重发 5.1.0 各有两份本地原件，未声称完成独立不可变远程镜像。原始 libc 源码映射、长期镜像与发布长测继续按发布门禁处理。
