# 19 强终止传播 — candidate validation

本记录提交给根任务 fresh Standards／Spec 全轴审查与 fresh merger；本票仍 ready-for-agent／in_progress，验收框未勾选。产品验证固定于 `5da9ce3e14384cfb288400edf20ccfcaa36e2eaa`。最新集成 `c1030f3861253de1c1e509ec2ec46c8bc2e32652` 已由 merge `401953c40b952dc758d9aec604bda7e6246182f0` 合入；相对供应源码仅三份13审查文档变化，产品、fixture、recipe 输入未变。后续事实文档 HEAD 不另获产品 grade。

## 实现与合同接缝

0006 为 Node profile 的 QuickJS Runtime 增加不可复位的 APPLICATION／CORE typed termination，独立于普通 exception／Promise rejection，在 call/native/class-return/job/unwind 边界传播。0007 保持原 interrupt cadence，热轮询只读取已发布原因；0008 在真正 interrupt handler 返回后同步原因，堵住短 early-return／重入覆盖 Core 首因的路径。未安装 handler 的旧单 Context 行为不改，无 libc exit／_Exit。

SDK central first-cause 唯一提交点完成 snapshot cause/error/lifecycle 后 release 发布私有 atomic mirror，engine handler acquire 只读；初始化早于 engine，镜像单调不清除。原 owner、Host pre/post、interrupt 与文件完整时钟／stop 检查仍负责确认原因，request_stop 本身不等同确认。公开结构布局不变，镜像内存计入现有 Runtime sizeof charge。普通异常仍走原路径，不把 NULL／强终止记为普通 rejection。

process.exit 先同步 exit emission，成功后才提交应用 EXIT；listener throw 保持普通可捕获分支，嵌套 exit 与 exitCode 变更分别遵循实际 Oracle。捕获 genuine Number.isSafeInteger 等初始化函数，安全整数、Int32 读回、null／undefined／无参数、invalid setter 保留旧值均独立覆盖。CLI 在清理后转换外部退出码；嵌入宿主与第二 Runtime 继续存活。

与 accepted16 组合保留已完成 root_settled 历史，真实 ESM／TLA pending 不假置完成；tick/job stage 在 typed terminal 后停止用户 dispatch，shutdown 丢弃队列不发用户 exit hooks。managed CLOSED／engine retirement／held native executor release／真实 exit+join／native quiescence 仍是不同事实，负清理路径保留 BUSY／false。

## 固定普通供应

所有路径相对 MAIN `out/qaplet-m3/`。供应由未修改 MAIN dev.py 在 Ubuntu22.04 构建，物理缓存位于 MAIN/.cache；Windows 消费同一 APE 字节。

| 身份 | SHA256 / fixed value |
| --- | --- |
| source | `5da9ce3e14384cfb288400edf20ccfcaa36e2eaa` |
| recipe | `33abf7dce31f9a633e281d7e3399508f5ddd19ea524156fe814ccf7e61a7040b` |
| SDK component Merkle | `af43d9e24c5a2af8a2ed2c6b945c474bba48df3da1cd04d264645a7a0d31ddfd` |
| ZIP | `010f8fdce32df5ca7e58c21610797e399ef4bda4ef24a5feabdfcc8e608a63d0` |
| CLI | `d4145e390c376b526b2bd8e76d822bab99bb94eaaf87b6bb9b1d18d5b1e15d86` |
| Host | `e54f5ecc3fecbdad5c0528ffe2ef6ad34f2a0c1b1c5062b639ee31f8fbd1db8a` |
| engine input | `405c79cb37a0753a4ac7daa6bc7004002fc365d6d2724f36fa4293df696d8637` |
| eight-patch manifest | `9f2280ac432f2ba5d1ae9f09d50793de847f5488dd87a7f16ef2969a98278143` |
| patched109 inventory | `5dcc17fa5b0671e4d68c6333b8938176ef67b594ae9a508590e1845a35063e1f` |

原始 Bellard commit 为 `2833510432045f72915919cef680ba59e5153b16`。Git5da9 的 third_party/quickjs/source.lock.json 保留 pristine109、patched109 清单和8个 patch 身份；19-input-poll-return 实际从原 Git objects 离线重建、逐 patch check/apply 后全109核验。普通 producer 保留18项实际编译引擎输入，不声称另有不可变完整109目录。旧缓存与补丁原件未改写。

## 当前普通源的实际结果

| 检查 | Ubuntu x86_64 | Windows x86_64 |
| --- | --- | --- |
| 强 exit 公开 CLI／固定 Node | 28 PASS | 28 PASS |
| 包外纯 C strong／Core／物理责任 | 26 PASS | 26 PASS |
| same-ABI app weak8 / Core-handler weak5 | 8+5 实际 storage 断言红 | 8+5 实际 storage 断言红 |
| SDK legacy235 | 235 PASS | 234 PASS，1既有可选symlink权限受限 |
| registered engine45 / loop68 | 45+68 PASS | 45+68 PASS |
| accepted12 format CLI | 41 PASS | 41 PASS |
| accepted12 format C | 33 PASS | 35 PASS |
| accepted26 files CLI | 14普通+2产品专属 PASS | 17普通+2产品专属 PASS |
| accepted26 files C | 6 common PASS | 6 common+8既有Windows专属实际 native PASS |
| accepted16 checkpoint CLI / C | 13+21 PASS | 13+21 PASS |
| 原50ms whole M3公开合同 | PASS | PASS |

完整本地 check 当前源527 tests、248显式平台 skips，system-C bootstrap PASS，25项原件按 retention-map 字节相等保留。M0 新405c引擎输入因果检查：两个fatAPE build/audit 与17个实际 Ubuntu startup/eval/ESM/jobs PASS；不是全M0或ARM执行成绩。

C26 包括纯 JS catch/finally 全局根 backing 观测、actual allocator NULL、已知 heap-cap、Host300ms sleep／200ms deadline、外线程 request_stop 后真实 pthread_join 再 Host return、Core first cause、第二 Runtime、pending ESM/root history、持有 native executor 的 CLOSED 与真实 release/exit/join/quiescence。weak8／weak5 从相同普通 archive 与相同布局只弱化传播，实际保留约3.14MiB backing 并触发原纯C断言红；受控机制敏感性不是普通平台／清理成功，不以拒绝后续 Host callback 代替纯 JS 续行观察。

13条实际 C 单链接链为 exit5、format4、files2、checkpoint2；每条绑定包外公开源／header／x86+ARM archive → 临时目录退出前实际 retained CPU .o → 单次实际 link → repack → 两宿主实际执行。weak adapter 额外 engine header/object 独立标为 controlled，纯 C consumer object 仅包含公开 SDK header。ARM 只编译／打包，无ARM运行声明。

固定原版 Node24.21.0、三 flags `--require-module --no-addons --unhandled-rejections=throw`。四 ambient NODE_OPTIONS/NODE_PATH/NODE_EXTRA_CA_CERTS/NODE_ICU_DATA 均设置 sentinel 后清除并记录。28-case exit 与13-case checkpoint 原报告以同一 executable SHA 绑定原 archive；Q5／Q47／Q53 assertion-only CLI，无 console/stdout Node API扩围。

Windows 三项既有 C consumer 使用外部 stream-v2 route：完整ZIP SHA/len与561 member全部验证，按 SDK builder AST 的8棵 fixture树及辅助／祖先 package manifests闭包物化449项，完整清单保留。是外部物化 route，不是全量extract；原 source/fixture/assertion/result 不改。file-extra v1外部 reader错把 windows-os 的四条真实NT观察stdout当失败，原native exit0/raw不改，v2仅机械读取原C成功marker；其余7项同样actual exit0，无重跑。section／resize-section／unmap 的 uncertain3 仍 native_cleanup_complete=false／BUSY，进程reap不提升为quiescence。

## 证据入口与限制

唯一当前入口：`19-final-evidence/index-v2.json`，SHA256 `dcc3c0bf9a228860431fb4bd3fbdf8a4cdc76c4b81c67e7f9a3a61a18b1efef0`（1225B）。链接 immutable v1 index `28af51fdbd556109d67d452157d906f1b724d1b6f4a45a1b70c0a5d930723e0e`、closure-v2 与 current-bindings。原件 current16360项／857519115B、preliminary25167项／2314351911B 均在封口时重新逐项 SHA/len 核验。只引用原路径，不递归复制旧SDK／源码／packets；全部独立 audit/review 树（含19-handoff-audit）排除，不采用其他agent执行。

全部 implementer-started producer、compiler、consumer、Node 与M0都有最终实际退出结果，无 live session。每次命令原日志的 regular stdio、bounded wait/reap 与 native cleanup 字段仍为实际事实依据。

旧 e081/41c7/7599/044/be51/808/18ede/544f 分别保持其 source 与失败／controlled scope。808真实50ms退化、7真实interrupt early-return反例、18ede残余native-return开销驱动修复，未重签为新普通成绩。当前普通最小50ms诊断在与编译重叠时实际 deadline51.151ms，5000ms pending60.079；保留原件。之后严格顺序重放相同已编译字节／原50ms/5000ms参数实际 pending46.058/46.419，whole M3及235/45/68合同通过，不声称任意竞争负载都低于50ms。forward-only real-clock控制不改clock/profile，不以调用次数作公开conformance。

早期第一次 patch/assert-before-write 与被同prefix改正重跑覆盖的初次compiler日志只有tool transcript，未虚构sealed原件。macOS/BSD、ARM实际执行、真实64KiB页、全M0、全M3耐久／release／CI均未运行；后票义务不被本票成绩代替。原 parent/spec/design/coverage/ADRs/GLOSSARY bytes未改。
