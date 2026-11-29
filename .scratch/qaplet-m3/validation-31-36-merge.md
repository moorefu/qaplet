# M3 第 31、36 票合入验收

2026-11-29，Linux 和 Windows x86_64 的声明本地范围通过验收。集成基线 `87b259f26ca47100ff26be1ec8dcea33a168d6ba` 以 `f2443af09167abbcf1fe5177a3c1be5172417eed` 无快进合入候选 `f4b27877839b40fae769e370bb8d626a9ae59ae5`。合入树与候选均为 `511f9959ba538499bebb9cc29a194644822255ef`。Ubuntu 固定供应 `ef332b1605dcd9d6b2e3448a8bab81c96fb7f325`。候选在供应提交之上仅新增验收记录。运行夹具未加载 npm 包。

## 第 31 票 · util 和 console

- `util.inspect` 的重复引用、循环、品牌判断和文本额度经修复复验。`compact` 接受布尔值和 `0`，其他数字以 `ERR_QAPLET_UNSUPPORTED` 拒绝。公开声明为 `boolean | 0`，能力矩阵保留该选项的实际范围。TypeScript 6.0.3 应用检查在 `skipLibCheck` 下通过。完整库检查仍报告继承自 `node-buffer.d.ts` 的 `TS2430`。
- 固定 Node v24.21.0 同平台比较覆盖格式化、颜色和 VT、`this`、继承、Promise 桥、stdout／stderr 及断管。组合 CLI 在 Linux 匹配 14 项，在 Windows 匹配 13 项。Windows 原慢管道用例的 stdout 131073 字节匹配，Node 退出 1，Qaplet 退出 0，stderr 有差异。补验保留相同输出字节且两端退出 0。Node 记录 `ready,return,callback`，Qaplet 记录 `backpressure,return,drain,callback`。两个比较报告保留 `mismatch`。
- Linux 与 Windows 各通过 6 个运行用例，验证配置和默认 UTF-8 文本上限、队列拒绝、安全诊断、实际分配拒绝及受控 stop／close 后的物理退役。Windows 消费 Ubuntu 封装以及同一包外 C 制品。历史供应与早期负测见[第 31 票实施验证](validation-31.md)。

## 第 36 票 · 托管直接子进程

- 两端各匹配 8 项固定 Node 对照，覆盖实际路径查找、实例输入提交快照、Unicode argv、三路 stdio、受管信号、启动错误、EOF 与 close 偏序。监督器介入清理前产品保留进程为零。Linux 实际慢管道的继承拒绝在公开 CLI 返回 `ERR_QAPLET_UNSUPPORTED`，宿主读端 flags 实测 `0 → 0`。
- Ubuntu 从封存 ZIP 包外编译的常规 C profile 通过 109 项。Windows 消费同一 Host 和原生 PE child 字节，`--m2-process-node-admission`、`--m2-process-node-retirement`、`--m2-process-node-limits` 三项通过，监督器清理前各为零保留进程。监听额度全满时仍可交付取得授权的子进程，进程 `close` 在三路 Stream `close` 之后，公开资源计数恢复。自然、显式退出、stop、FAILED 在 Context close 前观察到物理终止，POSIX 另观察到 wait status 已收取。直接 close 路径在 close 前观察到子进程仍存活，随后验证 close、quiescence 及最终回收。
- Ubuntu 包外受控 `fault-consume` 通过 25 项，包含实际创建失败、执行者持有期间的物理保留及混合终止首因。Windows 用同一受控进程 Host 字节通过 `--cancel-physical`。受控预期与故障注入边界见原始报告，旧供应与审查反例分别见[第 36 票实施验证](validation-36-managed-child.md)和[准入、继承与退役修复](validation-36-admission-repair.md)。

## 组合回归与审查

固定供应的包外 C Node TTY 在真实 Linux PTY 和 Windows Console／ConPTY 分别通过 8 条和 10 条。合同套件在 Ubuntu 原生临时文件系统与独立缓存执行 537 项，289 项通过，248 项跳过。根合入预检通过。

完整性和轴边界重核通过 10 份 Standards／Spec packet，目录为 `out/qaplet-m3/reviews/continuation-20261129/` 下的 `combined-001148a/`、`combined-ef332b1/`、`combined-delta-ef332b1/`、`31-compact/` 和 `36-repair/`。组合审查最初暴露的 SDK 清单编译问题、混合首因夹具的分配注入问题及原始失败分支见[续审记录](review-32-33-36-continuation.md)。各审查与实际供应保留各自固定提交身份。

## 原始收据与制品身份

下表路径相对于 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。逐条原始流、执行命令、清理事实及签名 Oracle 输入见报告目录。固定供应的配方 SHA-256 为 `a6a3d6613dcece6cb702ddefb130ef1bef4604c7887043f1a53ec9442f94a2de`，SDK 内容身份为 `e8d19093b2c15a2301640150f9f1f3e01a66338723b3195b38c8b32ddfa10545`。

| 原件 | SHA-256 |
| --- | --- |
| `31-32-36-sdk-ef332b1/workflow.json` | `69e8d927a0f54a091e273fadded69737aa7e459e4d049491433fd9d392f89155` |
| `31-32-36-sdk-ef332b1/sdk-build.json` | `62dd07659f385921d9956c5e174dabb6d1331876e63f96e5ec80c065e779f8f1` |
| `31-32-36-sdk-ef332b1/source-snapshot.json` | `a23f90040a0cec27c690f6281317b421d3c7bcb9d2741d5b1351cfcd4ee55765` |
| `31-32-36-sdk-ef332b1/artifacts/qaplet-sdk.zip` | `f08213f2cf2dc253c53d9d893fd26a6b0252c5a3ad71427d7e006b0d4c713c9a` |
| `31-32-36-sdk-ef332b1/artifacts/qaplet.com` | `a6e0b6e12a78515f773f6aff5024b0ea0a6ca5f14020115b327d2b15af2b0e54` |
| `36-package-ef332b1-linux/artifacts/qaplet-process-host.com` | `ec60f589d07eca4f9ced7bb5e0d7dba15094625ebbbe4b9e25aff10a8fdb9a28` |
| `36-fault-ef332b1-linux/artifacts/qaplet-process-faults.com` | `6cfb7b00f7f0e33f96e7c23c7f97af850cad6c928c91dff901da6c7113bfafdc` |
| `31-32-36-oracle-ef332b1-linux/report.json` | `8f7b6ce8dc57bd9d7ff84641ab3842857df91fa8a6fe00715a8b804c7a8e5773` |
| `31-32-36-oracle-ef332b1-windows/report.json` | `00c4a3866180a993f1e1c51a04554a64825df462eb30df68d2ecefe261a977ff` |
| `31-32-36-sdk-ef332b1-windows-pipe-policy-suite/win-x64/report.json` | `1bf69c782aa4fc841a24a93b4c6d498b2688c9d7d0c1a54d3163358ca630f673` |
| `31-32-36-util-consume-ef332b1/report.json` | `7b0f35a9a6892d6821a8fb015a99dba324afc15833e187f982a8750e6ff96cea` |
| `31-32-36-util-consume-ef332b1-windows/report.json` | `326904219cf46ae9e8451a8487ebd2495ec4ab466cf1e9e1c5687ef1fed85d7a` |
| `36-package-ef332b1-linux/report.json` | `b8819cbace1630a20e01c459359842623db6004125e7aa53e3dec636ed1c5220` |
| `36-process-ef332b1-windows/report.json` | `f7f50726593e71a7e227906d39efa491db241f317d76b1dc99a8f85f7b399aeb` |
| `36-fault-ef332b1-linux/report.json` | `8d6621d629a1ea38a4231c2a55b95110c83172ea8a649dcdc0e7525babf70ac0` |
| `36-fault-ef332b1-windows/report.json` | `0907666ff934e7f81ff78574e6d26ef2a505703a9a2cd068858c167102aaa5f1` |
| `31-32-36-tty-ef332b1-linux/report.json` | `f5cd346f606f35b32a9fd33d85b503212d5659077e5152aa24736a7a4f9390e1` |
| `31-32-36-tty-ef332b1-windows.json` | `095971c49cc932b4ca7f8cfbfca1f81021831721d2fcc44e9a64a49ab0f9338e` |

根工作区 `out/qaplet-m3/reviews/continuation-20261129/` 保留组合原件索引 `ef332b1-originals.json`（SHA-256 `3dc025144fd1da5dbf11e020712473aa966e303353dc94b816266e92efa1fd83`）、合同日志 `contracts-ef332b1-independent-store.log`、类型检查 `31-compact-types-ef332b1.json` 和 `31-36-merge-preflight.json`。第 36 票的逐组对照报告位于上述临时供应目录的 `36-oracle-ef332b1-{linux,windows}-v2/`。

现已本地接收 01–33、36 共 34/48 票。第 34、35 票继续实施，第 37、40 票可领取。其余原生宿主、实际 64 KiB 页、耐久、严格证据、旧 M2 正式欠项和发布门禁待验。
