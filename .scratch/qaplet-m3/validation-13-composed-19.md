# 13 + 已接收19：组合验证交接（native仍有缺口）

本记录是有边界的实现交接，不接收13。Status保持ready-for-agent、Execution保持in_progress，AC全部未勾选；14／15不据此解锁，完整M3／正式平台／发布未完成。原bfd修整与旧证据保留自己的输入身份。

## 源码与合并

组合产品源码 `d585a2d7c51752fbcdaa7a139dc43f96b0fff183`：从13修整头5def正常合入已接收19的 `8ea4374e29a95d3339c9cd5de28a65d6209da97b`。保留13与19的全部capability case／entry、SDK consumer／fixture闭包及双方完整journal；从组合matrix重新生成capability headers。modules.c仅增加19的成功application exit异常捕获guard；runtime_internal.h同时保留13选择数据和19的atomic／application exit状态。具名target result enum、module-store所有的Windows native spelling转换及无效depth移除保持原修整。

所有当前source-fed执行退出后，正常合入最新已接收 `586d27561f29ee1a7743960a36de345958a50712`，头为 `00c36290abb3e06c9dcd4be6a005ac6fbb0fc5dc`；仅三份14领取文档变化，未采用未接收14／17／18产品。918项recipe在Git raw、实际修整checkout及冻结供应树逐字相等，组合／独占路径和所有变更matrix值的保留证明位于主仓库out/qaplet-m3/13-compose-19-static与13-compose-19-binding。后续本journal不改变配方。

## 新供应身份

供应通过ownWT的source-aligned dev.py、`--repo ownWT`及固定完整source-ref在Ubuntu执行，复用MAIN物理.cache。SDK原件位于ownWT/out/qaplet-m3/13-compose-19-sdk-v3，不递归复制SDK／源码；Windows消费同一字节。

| 身份 | 固定值／SHA256 |
| --- | --- |
| product source | d585a2d7c51752fbcdaa7a139dc43f96b0fff183 |
| canonical input | 405c79cb37a0753a4ac7daa6bc7004002fc365d6d2724f36fa4293df696d8637 |
| recipe | 4ed6fc457a3344edf017f13677e32f522bb418fb8bee41dd60b180922ca7fb76 |
| SDK component Merkle | cdd0ea0b3d35fcf053d951a68a309bebfe809637733905a6bee4a2a8fcefc80d |
| ZIP | 5fb8d0de1d055a9c0712f01ea6ab6de7d520cdb063af66c4b0fb2a5ca9d7cd7b |
| CLI | f43cb15a765b3c1e5863519aae890617b273a64127d413a2be421d1b9d683b8b |
| Host | 312d4802e00cc363183cbe75b23591d6e7361d2b869a957763887742bcab7566 |

918 recipe／729 SDK组件／757 ZIP成员全量核验；ZIP名唯一、安全相对路径、每成员SHA／长度及实际fixture闭包完整。固定Node24.21.0两exe重新与原归档member逐字核对，三flags固定、四NODE环境变量按原driver清理，compile-cache环境未改。

## 实际当前成绩

| 当前合同 | Linux x86_64 | Windows x86_64 |
| --- | --- | --- |
| 13 sealed public C | 19 PASS | 19 PASS，同供应字节 |
| P1／P2公开产品与原版Node | 4 PASS | 4 PASS |
| package普通CLI／实际OS／cache文件变化 | 10／7／2 PASS | 10／6／2 PASS；optional file-symlink privilege blocked |
| accepted12 format C | 33 PASS | 35 PASS |
| accepted26 files C | 6 PASS | 6 PASS |
| capabilities C | 19 PASS | 20 PASS |
| accepted16 checkpoint C／CLI | 21／13 PASS | 21／13 PASS |
| 08 Path/URL普通／controlled hardening | 16／1 PASS | 16／1 PASS |
| accepted19普通exit C／CLI | 26／28 PASS | 26／28 PASS |
| 默认Host完整SDK目录，隔离执行且50ms合同未变 | 235 PASS | 234 PASS＋1既有optional blocked；required全部PASS |

format普通／deferred／controlled／实际OS／配置变更、原版Node cache／legacy及既有独立fixture也通过，各原scope保留。公开C包括新逻辑选择计费、原namespace、caught quota后的OPEN、CJS source／module实际退役、held executor在真正release前仍WAIT_TIMEOUT／BUSY，以及actual NULL首因。普通退役与controlled unknown-close／OS／故障不合并；OS进程reap不代替native quiescence。

当前16条成功specialized compile/link/repack链、32个双CPU对象在临时清理前保存，12组consumer外部observer记录514个direct child的真实wait。新supplier记录33条library compile、4组实际APE link/repack，default Host明确为26对象／52 CPU对象。外部pre-exit观察保留actual library events.o两CPU原路径字节，ELF CPU、compile开始后／archive之前的时间及sealed member逐字对应；旧被覆盖tmp身份仍UNKNOWN，不重构。

## 未解决的native检查

完整native-fs检查实际失败两次，原件均保留，不能记为green。两次各527 tests、248 skip、1 failure，分别66.568s及66.635s；make在unittest处停止，system-C bootstrap **尚未执行**。首次为actions valid reuse拒绝“stale or in the future”，第二次为另一local valid reuse得到not_run。三份相关CI源码与已接收19逐字相同；原始测试／native cleanup移除了当时临时fixture，缺少确切elapsed／第二次refusal数据，未证明是clock跳变。

随后只诊断现有公开CI metadata CLI，不执行synthetic fixture为产品。DrvFS诊断到300s界限后group kill＋实际wait，已知两个child PID消失，无completed结果；partial fixture／原ZIP仍原位保留。native临时source诊断首次缺少原make预建out/check而产生16 setup errors（simple7通过）；修正这项原环境前提的新v2使用完全相同源码／fixtures／flags／真实clock／assertions，原两method的23 subcases全部通过，且在原assertion之后／原cleanup之前保存逐字原件。此为focused metadata结果，**不是完整native／bootstrap成绩，也不证明原失败原因**。

新的完整native外部before-cleanup observer仅准备，未执行。它只在原python -m unittest parent保存完成fixture，原cleanup仍运行，metadata CLI／产品children不启用hook；不改clock／断言。协调agent不可用，未取得新的显式隔离窗口。恢复时须将sealed prepared inputs复制到NEW namespace，按届时HEAD冻结wrapper并协调窗口；不得写入本次已封闭原件。若原拒绝再现，此observer用于保留确切原fixture／result，不能把旧失败改为通过。

## 原件、失败分层与索引

主仓库out/qaplet-m3/13-compose-19-binding/validation-summary.json明确status=partial。两次native原件仍在ownWT/out，对应native-initial-retained／native-repeat-retained各15文件只作逐字副本，retention-map不改报告原路径。初始两个supplier路由／跨repo preflight在compiler之前失败；第一个exit observer在两次成功compile/link/repack后、runtime case_count=0时因缺少metadata字段失败。原失败aggregate保持fail，baseline对象真实保留、丢失fault tmp身份UNKNOWN；新v3解析实际-I参数，仅重编exit2并取得完整当前grade。未改SDK source／fixture／assertion／结果。

唯一新layered索引为主仓库out/qaplet-m3/13-compose-19-evidence/evidence-index.json，SHA `688bbcf33b78f98efa6a11dac9f5810ac72de6905cf5eb43c286d9e2955de97b`，status=partial：26781 current、5166 preliminary、27显式fixture文件及4个sealed parent。fresh SHA／长度重放31978记录全部通过；完整audit／review packet子树、.git与无关namespace不进入索引，也不递归复制旧SDK／源码／索引。旧bfd、2b、32f、accepted19 weak／M0／engine／profile成绩只作各自历史身份。

所有当前supplier／consumer／Node／catalogue／native进程均实际退出并回收；没有新的live产品进程。macOS／BSD、ARM执行、实际64KiB、正式全平台／耐久／完整M3／发布仍not_run。无CI dispatch、push、PR、设置或工作树／cache清理；当前仍等待native缺口处理及fresh完整两轴，不能自接收。


## 2026-11-20客户端更新：新observed native context

根任务恢复并显式释放一次隔离窗口后，从实际HEAD `152ddc5409a45d6e039409ea4bb90d2944f93d69` 执行原ownWT native-fs完整入口。新namespace为out/qaplet-m3/13-compose-19-native-observed-resume-20261120；旧prepared／partial索引均不改写。实际UTC为2026-11-19T16:37:07.551768至16:39:38.708467，PID392、exit0、actual wait/reap且无timeout。目录客户端日期不回写旧时间。

这次**instrumented context**原完整make check为527 tests／248 skip／124.340s，实际system-C bootstrap PASS。额外PYTHONPATH目录及QAPLET_CI_REUSE_OBSERVER_OUTPUT明确留证，原PYTHONPATH suffix保留；hook只在原python -m unittest parent，于原assertions之后、原cleanup之前保存完成fixture，metadata CLI／产品／bootstrap children不启用hook。23份完成fixture的2465文件逐字核验，observer errors=0；7 reused_previous、16 not_run且全部new_product_executions=0。未改source／fixture／assertions／真实clock／future tolerance，也未重跑SDK、235或C pipeline。

两次旧uninstrumented 527／248skip／1failure仍为FAIL，其当时bootstrap仍未执行；不得改记为本次成绩。124.340s与旧66.568／66.635s不同，post-assertion retention改变inter-case wall timing，因此本次PASS不能证明旧问题消失。七个成功original_finished_at均六位小数；action valid原件为2026-11-19T16:37:40.420175+00:00，local valid为2026-11-19T16:38:32.217774+00:00。两个明确stale原件仍以原公共reason拒绝；retention delta不是verifier精确elapsed，未据此提出clock原因。根因仍UNRESOLVED，fresh diagnoser负责后续最小快速red loop，本actor不再测试／修复／重试。13仍非review-ready／非接收。

小handoff manifest为新namespace/handoff-manifest.json，SHA f71a50e893a31cfd4dcb15f9669e236d8e30a867e2e5b577d4c0ab955645353c；new-only layer位于out/qaplet-m3/13-compose-19-native-observed-resume-20261120-extension/extension-index.json，SHA `680e52adcb3bab6f419da158b52211cb85fbb128cf0c3776b5d9c35ac14e7277`。2506个新文件独立SHA／长度第二遍重放通过，只链接旧688b partial index及be1f postcommit两个immutable parent，不重hash／复制旧SKU。25份实际native报告／日志有逐字retention-map，原报告路径不重写。原有预算／lifetime／held executor／actual NULL negative tests与918配方保持不变。所有本次进程已实际结束回收；等待根因处置后再完整13复审。
