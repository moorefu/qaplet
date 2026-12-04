# 44 · 新输入的旧阶段连续性

2026-11-29 实测 Ubuntu 22.04 WSL2 与 Windows x86_64，两个宿主均为原生 x86_64、4096 字节页。Ubuntu 构建 M0 独立探针和包外混合 C 夹具。Windows 直接消费同字节 APE。另在实际 Linux ARM64 64 KiB 完整系统来宾运行 M0、普通旧 SDK 和混合资源补验。Linux ARM64、macOS x64、macOS ARM64 的原生执行仍为 `not_run`，旧模式 64 KiB 专项矩阵尚有未执行的组。正式验收与发布门禁保持未通过。

## 固定供应

| 输入 | 身份 |
| --- | --- |
| #42 产品源码 | `e559ef433e78275b27721786c6f25191239d3f6b` |
| SDK recipe | `54658bc72ced0b44a0125c9a69a3614170cfbbf697ce86ebe89f661a57219746` |
| SDK 集合 | `381194f2e381d16c7720afbca6817451fb175e2ede94948562ba08c57b35bbbd` |
| SDK ZIP | `d6a39c63b25f22f53b069f5b6047cf9495a72ac8353e1509aa6ed0f6696a5a7b` |
| 原始 QuickJS | Bellard `2833510432045f72915919cef680ba59e5153b16`，Git tree `b2763aa1a9395672adc131322f17d7fad7383053`，版本 `2026-06-04` |
| 含补丁引擎 | 源树 `42e1af81e081e92270ff49d6a7e35291c0b096ad8fdaf9dbb9277e2c3fe9a717`，兼容身份 `03e4e79e29ab27b37b322267dd67dfd584354b25e2e04dcb6b1e42f4abc47d6a` |
| 原件选择 | [#42 handoff](../../out/qaplet-m3/42-relocated-c-e559ef4/handoff.json)，SHA-256 `3508f82a089dc674586a5b30084b1f53035b0c229d11a80ea37e20c3399afc5c` |

本次[交接索引](../../out/qaplet-m3/44-continuity-e559ef4/handoff.json) SHA-256 为 `c7e0d468a1e0285633d2b580bcf8d3e207d59bbd51d04307a9fa553ba5eb35b3`。索引复核了冻结快照中 1,205 个 recipe 文件、14 个有序补丁、SDK ZIP、四个主要 APE 和 1,254 份命令原始输出的摘要。补丁列表从 M0 的 ARM64 指针保真及 M1 的模块名 NUL 拒绝延续到 M3 的存储、模块编译、终止和拒绝追踪边界。CLI、SDK、原 Host、构建报告、实际 argv、夹具、loader、Node 下载签名与原始输出均指向实际原件。

## 当前结果

| 实际检查 | Ubuntu x86_64 | Windows x86_64 |
| --- | --- | --- |
| M0 Hello/QuickJS APE 加载、指针/对象、ESM 和 jobs | 17/17 | 17/17 |
| 历史普通公开 SDK/CLI/示例目录的 229 个 case ID | 229/229 | 初次 227 通过、1 失败、1 可选阻断。定向重跑补齐失败项在已验 D 盘 fixture 上的结果，共 228 实际通过、1 可选阻断 |
| 包外公开 C 混合资源与真实终端 | 6/6 | 6/6 |
| 同一 SDK 的独立受控故障夹具 | 6/6 | 6/6 |
| 固定 Node v24.21.0 legacy file-entry 差分 | 2 一致；1 既定差异 | 2 一致；1 既定差异 |

M0 构建 recipe `44e151120514e6b8579088d911af133d2f4495aff5495242ea8087c2814b5111` 来自同一冻结快照。构建及独立启动消费保存于 [M0 producer](../../out/qaplet-m3/44-continuity-e559ef4/m0-build/build-info.json)、[Ubuntu](../../out/qaplet-m3/44-continuity-e559ef4/m0-ubuntu/report.json) 和 [Windows](../../out/qaplet-m3/44-continuity-e559ef4/m0-windows/report.json)。这些探针独立链接当期 QuickJS，验证 ESM 和 jobs、异常、语法失败、未结算 Promise 和 job budget。当前 Linux 走固定官方 x86_64 ELF Loader，Windows 走 PE CreateProcess。

普通目录用历史 SDK4 公开用例的 ID 作覆盖清单。当前报告是新执行。M1 覆盖冻结头文件 ABI、短结构和尾部字段、精确有符号/无符号 64 位值、UTF-8/NUL、重复求值和异常后的复用、固定模块身份和缓存失败、owner/重入和含宿主等待的累计期限。M2 覆盖事件/可靠完成、工作队列、定时器、进程及流、聚合额度拒绝、stop 首因和实际 close/quiesce/destroy。两端旧模式均实际跑过独立公开 Host 的 1,000 次 create/close/destroy 和既有 1,000＋100 次 M2 process/JS 合同。后者的工作负载维持其公开用例范围。独立 C9 全资源矩阵及长测没有从该普通目录推导成绩。[Ubuntu 原始报告](../../out/qaplet-m3/44-continuity-e559ef4/ubuntu-sdk-final/report.json) · [Windows 原始报告](../../out/qaplet-m3/44-continuity-e559ef4/windows-sdk/report.json)

Windows 可选 symlink fixture 的原调用返回 `winerror=1314`，该行为留为 `blocked`。最初冻结 ESM `module-identity` 失败于 C 盘供应目录。对照组用同一 Host 测 Windows、正斜杠、Cosmopolitan drive 三种拼写。交叉组对 SDK4、`23fe288`、`e559ef4` 三组 Host 都使用同一个 D 盘目录或同一个 C 盘目录。三组均通过 D 盘 fixture，均在同一个 C 盘 fixture 中违反同时核对加载次数和 `import.meta.main` 的断言。三份模块 fixture 摘要相同。目录条件在历史供应也复现，具体文件系统原因尚未查明。随后在 D 盘从当前 ZIP 提取并核对 151 个 `sdk/modules` 成员，再以原始 Host 重跑身份、缓存失败、NUL 和别名四组，全部通过。[最初路径对照](../../out/qaplet-m3/44-continuity-e559ef4/windows-module-paths/report.json) · [共享目录交叉对照](../../out/qaplet-m3/44-continuity-e559ef4/windows-module-shared-fixtures/report.json) · [当期包内 fixture 重跑](../../out/qaplet-m3/44-continuity-e559ef4/windows-relocated-recheck/report.json)

包外混合夹具从封装 SDK 的公开头和双架构 archive 编译。常规 C Host SHA-256 为 `2b12bf821b19990748a58a48ddf87322d45a316d9d538129c7f3cec9a00bb36a`，受控 C Host 为 `c1e3b17cceabc1d23de58255808260117f8ff1c8ae602c84d87ab06665130c66`。每端实测独立六组常规、六组受控用例。每端四例按合同保留 `native_cleanup_complete=false`，包括直到退出仍持有的执行者和所有权不确定句柄的失败；另外八例见证已达到相应物理清理屏障。Linux PTY 和 Windows ConPTY 原始读回验证进入、修改与恢复顺序。Windows 另外记录子进程回收、pseudoconsole/handles 关闭和读者退出。所有原始 `mixed-waits.ndjson` 复核 `[0,5,5]` 有限活跃等待申请。编译目录仍保留链接输入。[Ubuntu 包外构建和执行](../../out/qaplet-m3/44-continuity-e559ef4/ubuntu-mixed/report.json) · [Windows 同字节重放](../../out/qaplet-m3/44-continuity-e559ef4/windows-mixed/report.json)

固定 Oracle 使用同一 `.mjs` 语言 fixture、锁定三 flags 和签名下载收据。两端普通 ESM 断言与未捕获 TypeError 的对照一致，缺少 Node console 的既定 legacy 差异在两端仍出现并保留真实 `mismatch`。Qaplet ABI、owner、C 回调、预算与物理清理由公开 SDK 单独断言。旧模式这些回归未加载 npm 包。[Ubuntu Oracle 原件](../../out/qaplet-m3/44-continuity-e559ef4/oracle-legacy-linux-x64/) · [Windows Oracle 原件](../../out/qaplet-m3/44-continuity-e559ef4/oracle-legacy-win-x64/)

原始普通目录整体仍为 `fail`，包括额外的 M3 相邻用例。`sdk.py` 的 `--m3-execfile-*` 路由在冻结 `tests/native/sdk_host.c` 落到参数退出 2，实际用例走既有独立 execFile fixture 的范围由 #37 自行记录。Windows 的 Node file/runtime/CJS 首次失败分别保留，使用 D 盘精确 fixture、独立常规文件 stdio 和适合 CJS 的 180 秒外层界限，三例重跑均 exit 0。Ubuntu 首次路径翻译和缺 loader 的原出错日志也保留。Node 新增用例的这些结果未计入 229 行旧模式目录。

## 实际 ARM64 64 KiB 补验

九次独立完整系统执行使用锁定 Ubuntu `6.8.0-147-generic-64k`，探针报告 `aarch64`，两个页大小 API 均为 `65536`，`smaps` 为 64 KiB。QEMU 使用 TCG，所有执行自然结束，保留串口/协议、payload 传输前后摘要、实际命令和清理记录。生产源码、recipe、SDK ZIP 和两份包外混合消费者沿用上面固定的供应。

| 补验组 | 结果 | 回读收据 SHA-256 |
| --- | --- | --- |
| [M0 加载、QuickJS 和 jobs 独立探针](../../out/qaplet-m3/44-legacy-64k-e559ef4/m0-probes/verified.json) | 17/17 | `c98f9b669a77df33d361b72f02bad135064a8589b7528285da6ce998f643d4ad` |
| [历史普通公开 SDK、CLI 和示例](../../out/qaplet-m3/44-legacy-64k-e559ef4/verified-legacy.json) | 229/229，含 1,000 次 SDK 生命周期、独立 1,000 次旧进程生命周期及 100 次旧进程混合 | `a6cc048352f08000414036a2a2fbc54055761f8cab89983f83e267e8f576bcde` |
| [包外 C 混合、真实终端及受控故障](../../out/qaplet-m3/44-legacy-64k-e559ef4/verified-special-mixed.json) | 12/12，五组真实终端复原，四组按预期保留物理责任 | `d2712fad2f3b2e9b7c0e05884b53ebf43e93c0908596b742ff17fdd10035cf63` |
| [独立旧 C9 公开 SDK 循环](../../out/qaplet-m3/44-legacy-64k-e559ef4/c9/verified.json) | 1,000 次生命周期与 100 次混合，实际用时 3.856 秒与 4.650 秒 | `fd7baa298d55e37b0119bc3137a67cef1f9760153d28ada2b2d69f6c8af804ea` |

普通目录按原历史用例 ID 切成六批。每批的 SDK 文件与封存产品一致，读取器核对命令、退出码、原始 stdout/stderr、有限期限和 payload 文件。两个长用例沿用权威目录规定的 60 秒和 300 秒上限。首轮命令把 300 秒误传给全局开关，来宾入口在启动前拒绝。重跑由用例显式设置已有上限并保留全部断言。

混合组沿用历史专项目录的 12 项命令。回读校验实际子进程 READY、存活/归属、三次 quiesce 等待、完整终端复原字段和预期退役结果。首次只读校验因归档 junction 导致路径拼写不同而拒绝。复核使用相同目标路径和字节摘要，原运行未更改。部分已关闭来宾的 initramfs 原件移至已授权归档路径，原 WSL 路径可直接读回同字节。

独立 C9 消费者由 Ubuntu 按旧夹具重新链接当期 SDK 的公开头和两个架构的归档。只读核验记录实际编译和链接输入、ARM Loader、两条命令及公开生命周期屏障，关闭与实测资源基线与普通目录循环分开记录。

其余历史专项中的独立故障、TTY、CLI 信号、backend 和 ABI 尚未在当期产品的 64 KiB 全矩阵中覆盖。该补验与当前 Node 模式第 45 票独立，三种原生目标仍待执行。

## 历史验收及独立欠项

| 阶段 | 原有范围 |
| --- | --- |
| M0 | 原 [M0 完整 Core 与两轴验收](../qaplet-m0/final-review-validation.md) 保留最终重核合并 `fc1d718a` 及其原 manifest。M1 又以自己固定的配方独立完成 M0 Full 235 项、六目标、断网双构建与拒绝例 |
| M1 | [原始正式 Full](../qaplet-m1/final-review-validation.md) `41542426189` 绑定产品 `43193d6e9163aaccece5e3c30d96bcbabd3cd260` 与 recipe `2489d34a07b5a86c1efa5c899c6b2f9ffe6173ef5dd89aed2b56ca02948f64ff`，包含五原生、实际 64 KiB 与独立 M0 Full |
| M2 #24 | [原生合同矩阵](../qaplet-m2/24-native-matrix-validation.md) 的 SDK4 原样保留。Linux/Windows 本地通过，其余三个原生平台未运行，正式 Cross 待验 |
| M2 #25 | [实际 64 KiB](../qaplet-m2/25-actual64k-validation.md) 保留 SDK4 上真实 `aarch64`/65,536 字节页的锁定 full-system TCG guest 及原报告。正式 CI/Cross/Full 和最终两轴工作仍待验 |
| M2 #26 / #27 | [原 Linux/Windows 长测](../qaplet-m2/26-full-soak-validation.md) 分别保留 SDK4 10,000 次混合和一小时本地结果。Full 及最终验收待验，[严格 M2 判定](../qaplet-m2/issues/27-strict-m2-evidence-gate.md) 仍 `not_started` |

M2 三份记录中的 SDK4 原产品为 `8a0badb36c03baed79f74b88f651e7e095ea0dc4`、recipe `4a59fdcf6cc545e87fd11033dcafafe4afb064537652ef6d8cce435d26996136`，均按原供件和平台解释。本票未新增资源接缝。现有 B20 错误/首因、B21 公开 ABI/能力和 B22 额度，以及 stop/close/物理退役均沿用 API 的原公开检查。当前记录可按各自原件与范围进入 #47 读取。必需正式目标和验收依然有缺口。
