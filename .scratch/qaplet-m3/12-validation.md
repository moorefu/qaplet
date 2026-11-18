# 12 实施验证聚合

本文件是 aggregate，不是 Standards／Spec 审查材料或接收结论。Status 保持
ready-for-agent，Execution 保持 in_progress，等待 root 独立审查。以下 `out/` 均指主工作区；
own 指 `.cache/worktrees/qaplet-m3-12/`。未运行的平台和差异不外推为支持。

## 固定输入与供应

最终产品／夹具源码为 `6d6bd8f30b8a888dbe025bbf5112a9d61489ccf0`；之后仅合入主分支
`3f030f8` 的文档并编写本聚合。普通供应在
`out/qaplet-m3/12-final-sdk-6d6bd8f/`，Ubuntu dev.py 冻结 checkout，供应前后源码清单核对通过。

| 身份 | SHA-256 |
| --- | --- |
| SDK recipe | `5cce7e42a2250d75fbdd0cb657441061c5f783028d8f9b95091827fa5a05339b` |
| SDK | `7e061af9384d00e39897844003d846f999360b62cbb67220fb59bed7cfd00056` |
| SDK ZIP | `2c6891a9ec7d21ec52d9ab258ef120f7ef5bf56bee127a2f0fdbf81814929175` |
| pinned 统一锁 | `1cef3333461933712d6dde16ace7ca0736667d648d014a09605cd1a3efa17db7` |

QuickJS upstream 仍为 `2833510432045f72915919cef680ba59e5153b16`；v3 第五 patch 的
patchset 为 `282cdbfd305c811238ac5f2bafc5960dfb4348f33f7972dff48a75040ec3d10a`，
109 文件 source inventory 为 `808f3262849f9cd5351a41f4a839d6524941580ff2ae10381ff20981297abb8a`。
input_id `ec399c55a061f9ec09b18a8bc682f38ebb77b6fcb054cc634c82eacb000dc0a5` 在 selected→pinned
之间不变；selected 候选、旧 v1/v2 输入、缓存、提交和报告均保留原范围。详细晋级依据见
[v3 输入记录](12-input-promotion-v3.md)。无 Node/npm 运行时依赖。

## 实际执行

| 接缝 | Linux x86_64 | Windows x64 | 原件目录，均在 out/qaplet-m3/ |
| --- | --- | --- | --- |
| 普通相同文件 CLI／固定 Node24.21.0 | 25/25 | 25/25 | `12-final-cli-6d6-{linux,windows}` |
| 普通 sealed SDK 包外公开 C | 28/28 | 26/26 | `12-final-c-6d6-{linux,windows}` |
| 实际 OS alias／权限 | 6/6 | junction 2/2 | `12-final-os-6d6-{linux,windows}` |
| 普通完整 SDK／CLI 目录 | 235/235 | 234 pass；1 optional blocked | Linux `12-final-legacy-6d6-linux-regular-180`；Windows `12-final-legacy-6d6-windows-files-180` |

Windows C 消费 Ubuntu 编译的同字节制品，提取并核对同一 ZIP；没有 Windows 编译。
完整目录保留全部 API 期待。Windows 的外部 adapter 只将子进程三路 stdio 改为真实普通
文件，实际 entrypoint／adapter／命令／raw 日志由 `adapter-receipt.json`、
`actual-entrypoint.json` 绑定；没有改 frozen SDK 或原报告。唯一 optional blocked 是
`qaplet-host.module-symlinks` 的 WinError1314；普通报告中所有 required 项通过。

own `out/12-final-check-6d6bd8f/workflow.json` 的原生文件系统完整检查通过：525 tests，
248 项因显式证据入口未提供而 skip；bootstrap 通过，不构成完整 M0/Core 门禁。
相关能力合同 7/7 另有定向通过。静态能力 JSON 为196227 bytes，既有196608上限不变。

## 行为与资源边界

判型覆盖 mjs/cjs、最近 package own type、typeless JS、精确五绑定 FunctionBody 与 EOF，
以及运行时异常不重新选择格式。相同文件覆盖 UTF-8 replacement、BOM/shebang、NUL、
相对／绝对 exact ESM、动态 import/TLA、import.meta、realpath query/hash 独立身份、
parse/load 修复重试和 named-link/evaluation 失败保持。配置存在／缺失保持固定；JSON
语法失败可修复，CJS cache 删除不改变配置或 ESM job 身份。

公开 C 同时验证 package256KiB／256 scopes／2MiB、source4MiB／32MiB、module256、
resolver1024／1MiB 和 native16MiB 的默认／实例限制、拒绝恢复、峰值及关闭查询。
用户实际持有 Buffer 时，已知 native quota 拒绝可被 await 捕获；相同未处理拒绝结束
应用并保持 RESOURCE_LIMIT。真实 malloc/calloc 拒绝仍 sticky MEMORY_LIMIT，stop 不改首因。
v3 Promise 候选在发布前计入 engine heap，reject/handled/drain 不临时申请 native 记录。

格式警告覆盖 scope-once、node_modules／缺失配置、错误品牌／数据属性、provisional CJS
cache 重入、监听器抛错、正文前偏序及有限 IO admission。异常结束仅完成已请求打印的
原生写入，不运行排队 JS；POSIX 满管道 stop／deadline 和断管首因／cleanup 诊断通过。
独立 held Work executor 仍保持实际数据责任：CLOSED 后 quiesce(0) 未完成、destroy BUSY，
实际释放后才可销毁。FILE／Win32 canonical close 故障保留 unknown ownership；这些负向
没有被标为 native quiescent。

## 受控证据与限制

精确 `53cf1f56` 的 v3 fresh 双宿主 engine45/45、loop68/68、每 profile1000生命周期、
held executor 和 Unicode raw 回归只属于该冻结源码／同一 v3 输入。其 sealed index 及
root2783文件复核被引用；新 guard／warning 源码另由 `1d95ae86` matching controlled
供应（CLI25各宿主、C28/26）验证，最终6d6再执行以上普通验收，没有继承 v2 成绩。
受控 ASan、FIFO/handled/GC 保留与实际退役、零余量拒绝及128轮 owner cycles 均另行留证。
可哈希入口为 own `out/12-engine-candidates-v3-asan-retained/{commands.json,inputs.json}`、
`out/12-engine-v3-owner-cycles/{commands.json,input.json}`、
`out/12-engine-input-v3/{probe-source-byte-bridge.json,promotion-v3.json}`、
`out/12-held-native-buffer-v2-red/report.json`、`out/12-v3-actual-malloc-prototype-v3/report.json`
及 `out/12-v3-guard-provenance-prototype/report.json`。驱动位于 own `out/12-engine-design/`
的 `probe_v3_engine_retained.py`、`probe_v3_owner_cycles.py`、`probe_v3_actual_malloc_v3.py`、
`probe_v3_guard_provenance.py`；脚本、输入、binary、raw 和来源均由 owned child index 绑定。

`12-final-captured-url-6d6-{linux,windows}` 是明确的受控差异：修改
URL.prototype.href 后，内部 captured loader URL 的 Qaplet exit0／Node exit1。
不宣称默认 parity 或 public user-URL getter 豁免；差异由独立 Spec 判断，未获父级 waiver。
实际 Windows 文件 symlink、POSIX permission／满断管在 Windows 的对应范围仍 not_run。
其他宿主、ARM64／64K、全 M3 耐久门禁未由本票运行。13 package search、14 interop、15 JSON
module 仍属后续票。

## 保留的红色与消费层修正

- v1 handled module phantom rejection、v2 已知 quota 的24B tracker 拒绝、错误旧 Unicode
  consumer 和解码假红均保留。持有 Buffer 的 v2 配对是 caught PASS／unhandled MEMORY_LIMIT
  红；没有表述为“双红”或实际 calloc NULL。
- `bd0b644` 普通供应本身 PASS，但本地能力证据追加合同失败。6d6仅压缩本票重复 metadata，
  保留 case IDs／源路径／大小上限，再完整重供和检查；旧检查红未改写。
- `12-final-legacy-6d6-linux` 的60秒 CJS 超时保留。精确独立1024循环58.5165秒完成，完整
  重跑显式使用180秒每例上限；不把重跑视为60秒性能成绩。
- Windows 原始及只改 outer stdin 的完整报告仍保留 node-file UNSUPPORTED。精确 mixed
  argv 在三路文件下通过；frozen foundation.command 的同步 stdout/stderr 管道及继承 stdin
  各自属于不适用输入。最终 external adapter 只修正消费进程路由。
- root 的原 CRLF raw 审计失败和 preimage 保留；仅将已证明的 node-path-url.md 归一化为
  现有 Git blob LF。最终524 recipe raw字节与供应一致，Git blob 未变。

最终 neutral 索引位于 `out/qaplet-m3/12-final-evidence/evidence-index.json`：当前供应、
consumer/raw、源码和 /mnt／已保留 /tmp 别名就地绑定；历史 sealed index／root receipt
按 hash 引用，不复制历史源码树。root supplier／SDK members／engine members 的审计仅是
字节核对，不替代运行结论。此处无 CI、推送、PR 或独立 review 通过声明。

索引 SHA `be76884abb9ae2a18e009c680430243c21156f30d57a0020d2519b24b405f0b3`；
owned child SHA `e9d0a21c25bcfb8f0946942a02abf3b76e75e9c3f07d6cc1503401ce8356011b`。
16640 项当前／保留文件、7235 项 owned 输出及8722 retained aliases 已就地摘要；四份既有
sealed index 及其 root 复核仍保持原 scope。当前实际 loader／packer／native helpers 和 v3
关键受控 probe 另有显式身份入口，不把历史路径清单当作新增执行成绩。
