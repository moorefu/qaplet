# 12 第一轮完整审查修复与当前交付

2026-11-19。12仍为 `Status: ready-for-agent`、`Execution state: in_progress`，等待root新head完整两轴审查与合并验收。Q5／Q47／Q53及父规格、Design Spec和ADR0008–0012原文不变。

本地证据的MAIN为 `D:\Workspace\dairn\qaplet`；own为MAIN `.cache/worktrees/qaplet-m3-12-review-fix`。本分支从 `7459d2c113136520c24aa0aaaeb4e1cfbd729523` 创建，先合入未接收的 `9da0b677840df98faca98f145d7726f2ca808d5a`；最新集成文档 `23e7d837f7e078f80118e0c6a65637fb6d2a9c5c` 已合入。两次review-context冲突均为UNION，原Comments、全部aggregate分类与Design Spec reference保留；own `.git` 仅使用其相对注册指针。

## 修复与实际边界

- 四个Node启动变量统一由 `node_buffer_acceptance.run` 的子环境清理：`NODE_OPTIONS`、`NODE_PATH`、`NODE_EXTRA_CA_CERTS`、`NODE_ICU_DATA`。两个format runner及逐child收据记录清理名称；默认和显式环境profile保留。真实Python子进程sentinel红→绿与两个宿主的普通CLI／OS sentinel执行均留证。此静态缺陷不证明任何历史运行受到ambient污染。
- 三个文件reader共用一次实际FILE／fd close及Node条件计量的深接缝。legacy reader继续只在Node启用时转移其保留handle额度；close错误保留unknown ownership和首个cleanup原因，不提前释放或伪造零量。当前包外C source／package／Windows canonical close负例继续保留容量、cleanup不完整与destroy BUSY。
- package JSON只移除原始文件起始的单个UTF-8 BOM；原始长度和缓存存储不变。single BOM通过，double／internal BOM及invalid JSON拒绝；公开C的19／20原始字节边界验证BOM仍计入单配置额度，既有256KiB／2MiB组合资源检查保留。
- ESM在realpath后的实际目标上无条件检查扩展；unknown后缀以TypeError／ERR_UNKNOWN_FILE_EXTENSION在正文前拒绝。import／require／main分开使用实际Node请求方式，extensionless和仅起始点basename不误拒绝；CJS相对exact文件先canonicalize再判型。CJS bootstrap已typed检测的extensionless主job保留其窄来源，仍通过同一ESM目标扩展检查；`.xyz`主文件的ESM正文也拒绝。真实已识别而未实现的JSON／addon／Wasm／TS扩展在main及require正文前拒绝，未增加这些格式的支持。
- 原版Node的成功／缺失配置固定、invalid配置可重试、CJS删除不清固定配置，以及ESM parse／load修复、link／evaluation同一job失败分别执行。最终Oracle从sealed public C源码取得相同driver和目标字节，公共 `QAPLET_FORMAT_HOST` 环境桥接选择本地Node Host shim；无自定义loader或私有Node patch。driver仅以声明的 `QAPLET_FORMAT_ORACLE=1` 关闭产品独有getter不读断言，其他缓存／身份／错误字段断言相同。实际Node读取被抛对象name getter一次，Qaplet安全诊断不读：保留最初Node失败及观测，不能把该受控差异写作parity或通用豁免。两个宿主C执行后的目标文件、driver与实际Node后的字节逐一相等。

## 冻结当前输入

最终产品／fixture／recipe源为 `fb6df11aaf6860323c2391be42541ad2191833f5`；SDK只在Ubuntu从该独立快照供应，其他宿主消费同一字节。后续合并与本文件仅为journal／aggregate材料，562项recipe的own raw／当前Git blob／供应快照逐字一致。

MAIN `out/qaplet-m3/12-review-fix-sdk-fb6df11/{workflow.json,sdk-build.json}` 均PASS：

- recipe `4104eb35753dc79e531f135f16c9f1a5c4d48a0c5c43b36b3f441107510512d1`
- SDK `042c322d4d21f7bfddf27d4fe887d51a521ab103663b503c20bc0e7752944c0c`
- ZIP `d69e8ca5c60be2f4415aaaa19a784570dbd7f67de3af09df929a21dfe0791967`
- CLI `9164a7663bb2137f0d0ec67bd41268869e8f6a93c77922f5f1acdb03851bb520`
- Host `12a39fa07120ea45093fd70defe891b6b7a54db5a7a76615f84b9519c04eca92`

本轮未修改handoff的v3 engine／统一锁输入；历史53cf v3的45 engine／68 loop、1000 cycles及held原件仍保留其原source与受控范围。

## 当前实际执行

| 接缝 | 当前结果 | MAIN收据目录 |
| --- | --- | --- |
| CLI相同assertion-only原始文件，固定Node三flags及四项清理 | Linux41／Windows41 PASS | `out/qaplet-m3/12-review-final-formats-{linux,windows}` |
| 实际OS alias／权限／canonical目标格式 | Linux8 PASS；Windows2 PASS，文件symlink权限缺失明确not_run | `out/qaplet-m3/12-review-final-os-{linux,windows}` |
| 未改的独立review BOM／extension／body-observer三fixture | Windows3 PASS；旧红色原件保留 | `out/qaplet-m3/12-review-final-peer-probes-windows` |
| sealed SDK公开头／archive的包外C及受控allocator／close、actual held executor | Linux30／Windows28 PASS | `out/qaplet-m3/12-review-final-c-{linux,windows}` |
| actual原版Node配置及ESM失败mutation | 两宿主各2 PASS；同driver／目标字节audit4 PASS | `out/qaplet-m3/12-review-final-oracle-{linux,windows}`、`12-review-final-mutation-byte-audit` |
| 完整当前SDK目录，逐case显式180秒 | Linux235 PASS；Windows234 PASS＋1个optional symlink privilege blocked | `out/qaplet-m3/12-review-final-legacy-{linux,windows}-180` |
| NUL／emoji公开CLI原始字节 | 两宿主均 `6100f09f98800a`；不从foundation.decode推断 | `out/qaplet-m3/12-review-final-raw-cli-bytes` |

Windows完整目录的实际入口是own `out/12-review-final-drivers/run235_windows_files.py`，其adapter及actual-entrypoint收据绑定frozen SDK模块、实际argv和三条regular-file路由；未改SDK断言、可选blocked分类或源。包外C使用正确绝对MAIN缓存和供应Host，Windows复验Ubuntu编译的同SHA消费者。Linux的full／broken nonblocking pipe负例和Windows canonical handle负例各保留实际平台范围；没有把逻辑CLOSED、owner handoff、executor exit／join与native quiescence混作同一屏障。

own `out/12-review-check-final/workflow.json` PASS：527 tests，248 explicit skips，真实system C bootstrap PASS。原版Node最后41矩阵在两个宿主先实跑通过，三个改动reader单位亦用实际供应compiler／headers先编译通过；这些预检与最终SDK供应分开记录。

## 红色、修正与证据层

`269fbf1`中间供应PASS及其完整235目录只属于该source；其3个新CJS guard红色保留，后续actual canonical gate修正不改签旧结果。首个包外C消费的相对cache参数在supplier cwd路由失败，原blocked报告保留，最终消费使用绝对MAIN缓存。普通plain-tree compiler曾报告exit0但没有object，仅为console路由观测，未计为编译通过；正确assimilated compiler的实际object与后续source-unit收据另存。

`.hidden`相同fixture的Node0／旧6d6产品0／269产品1红色保留。早先对unknown `.xyz` main的猜测被后续实际Node运行否定，原日志和探索输入保留；最终41矩阵以拒绝及实际error字段为准，无unknown ESM执行豁免。leading-dot特殊后缀中被否定的探索也保留，未冒充最终parity。

own历史 `docs/development/node-path-url.md` CRLF preimage仅在 `raw.replace(CRLF,LF)==HEAD` 证明后规范化；14个新fixture的对应CRLF-only preimage也保留，未恢复整个树或更改旧报告。最终raw/Git/frozen核对见own `out/12-review-final-recipe-raw-handoff.json`。

新层索引位于MAIN `out/qaplet-m3/12-review-final-evidence/evidence-index.json`，在原位置绑定当前source／recipe／SDK／APE／consumer／Oracle／commands／raw／cleanup和失败／not_run范围；引用旧sealed index `be76884abb9ae2a18e009c680430243c21156f30d57a0020d2519b24b405f0b3` 与material audit，未复制旧packet／source／SDK树。20个历史path-only临时alias仍无原路径SHA证明，只保留已核对复制字节的事实。未运行的macOS、ARM64、64K及正式M3门禁继续未验；本交付不表示12已被接收，也不关闭父48票目标。
