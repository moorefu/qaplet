# 19 owner callback exception 策略收拢 — repair candidate validation

本记录是新的修整候选事实，不接收本票、不勾选验收框。Status仍ready-for-agent，Execution仍in_progress；根任务须对新的完整base/head重新固定、verify并派发fresh独立两轴，再由fresh merger接收。原[19-validation](19-validation.md)及两次原Comments保留自己的source与证据身份。

## 实现与回归接缝

固定产品source `4ca040ad805c15220aaaa04c67b82f1990bc9807`。私有 `qaplet_execution_capture_callback_exception` 位于owner execution.c，并在runtime_internal.h声明；借用已取得的exception。先执行 `qaplet_execution_check`，它仍可发布Core/stop首因；随后依次短路application exit及既有execution error，再capture与module classification。GetException、JSValue释放、Promise/value及交付bookkeeping仍留在caller。

js_async、js_io、Node checkpoint及work四个适配器调用同一helper；owner execution.c旧模式pending-job pump还有第五个逐字同策略调用，同样收拢。其余不同的错误策略保留原位。公开API/ABI、engine/patch/input/profile/clock/policy均无新增变化。此次是行为保持的维护，使用已确认Q5/Q47/Q53公开CLI、sealed SDK包外纯C和固定Node既有合同作refactoring回归，未新增绑定helper实现的测试。

旧M1/M2 pending-job、Work/IO/Process callback普通错误与后续恢复由完整235 catalog覆盖，包括state、Promise first-error/handled checkpoint、events-scheduling、m2-timers-jobs/errors、m2-work-js-checkpoints、m2-stdio-js-errors及m2-process-js-terminal等既存case。accepted16的CLI13/C21直接覆盖tick/microtask普通throw、handled rejection、停用及ledger；accepted26的CLI与common C6覆盖文件/IO交付。accepted12仅重跑format CLI41检查classification及运行时错误不重试，未改模块loader/URL/cache策略，故不再编译四条format C链。Windows26专属native8未在本次重复运行，原5da结果不晋级为4ca。

## 新的固定供应

路径相对MAIN `out/qaplet-m3/`。未修改MAIN dev.py在Ubuntu22.04按完整SHA独立检出并构建 `19-review-fix-sdk-4ca040a`，主物理.cache保持原处。所有Windows执行消费相同供应SDK/APE字节。

| 身份 | 固定值 / SHA256 |
| --- | --- |
| source | `4ca040ad805c15220aaaa04c67b82f1990bc9807` |
| recipe | `c4962e4b51d8d98ac52349b72e7f05b10bc4380e5359ed147d364bdeb6e9377b` |
| SDK component Merkle | `edaaa414687f97c1c6c2c21c16faff30608a6f09bdb9d18475b55589bb2a34dc` |
| ZIP | `f1748e6efd19be7c891493197ec0642ec0abb82508155cac05a0fbd15d9cb46c` |
| CLI | `9e7400cb1efc75760c34a9d6c0251b1c1509daa70e7ff6cce85c32783acdbc9c` |
| Host | `d543254beb68a4f0fde84205c1ee9a0fc8d234c1951c1eba912c87347ba495c5` |
| engine input | `405c79cb37a0753a4ac7daa6bc7004002fc365d6d2724f36fa4293df696d8637` |
| eight-patch manifest | `9f2280ac432f2ba5d1ae9f09d50793de847f5488dd87a7f16ef2969a98278143` |

`19-review-fix-static/input-correspondence.json`逐字核对旧5da与新4ca的26项engine lock/8patch/header/norm/ADR输入；新的producer自身保留18项actual compiled engine inputs，含完整quickjs.c/h。原405输入M0 causal17与引擎probe继续保持旧source grade，本次未执行新的独立engine probe、standalone45 profile或M0 causal/full。完整235覆盖其既存适用case，不据此声明M0正式成绩。

## 实际新结果

| 固定既有合同 | Ubuntu x86_64 | Windows x86_64 |
| --- | --- | --- |
| exit CLI / fixed Node | 28 PASS | 28 PASS |
| exit公开C | 26 PASS | 26 PASS |
| controlled app weak / Core weak | 8+5 expected storage red | 8+5 expected storage red |
| accepted16 checkpoint CLI / C | 13+21 PASS | 13+21 PASS |
| accepted12 format CLI | 41 PASS | 41 PASS |
| accepted26 files CLI | 14 ordinary+2 product-only PASS | 17 ordinary+2 product-only PASS |
| accepted26 files common C | 6 PASS | 6 PASS |
| SDK legacy catalog | 235 PASS | 234 PASS，1既有optional symlink权限blocked |

一次native-fs check为527 tests、248显式平台skip，system-C bootstrap PASS。全部编译后才顺序执行public CLI/Windows supplied C/235；原50ms M3合同随两host catalog实际通过，limit/profile/clock/assertion未变，不承诺任意竞争负载下50ms必过。

九条实际新C链是exit5、checkpoint2、files2。observer在临时目录退休前记录公开source/header、x86+ARM archive、实际两CPU .o、单次link与repack并保留objects；controlled三条额外shim/header/object独立标识，普通consumer只含公开qaplet.h。ARM仅compile/link/repack，无ARM执行。weak8/Coreweak5各host均由未改公开C断言观测retained pure-JS backing后的实际red，属于受控敏感性，不是普通平台或cleanup成功。

Windows checkpoint/files沿用external stream-v2：完整ZIP及561 members逐项核验，实际物化449项运行closure，保留8棵fixture树、11份boundary source及全部JSON ancestors；不是full unzip。固定Node24.21.0与三flags保持原值；四NODE_OPTIONS/NODE_PATH/NODE_EXTRA_CA_CERTS/NODE_ICU_DATA的sentinel/clear实际记录，compile-cache环境未改。Windows executable SHA `ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32`。

SDK产品/fixture在供应前已冻结；20份旧外部adapter先作有身份的副本。首次filesCLI前的静态预检发现该未执行副本仍指向旧supplier/output，保留unused原件，另以 `run_files_public_v2.py`参数化路径并在其首次component执行前冻结，见 `frozen-files-cli-v2.json`。仅外部路由路径/事实scope标签调整，cases/flags/fixtures/assertions/结果不变；没有把未执行副本记作产品失败或旧成绩当新成绩。

## 原件、关闭与合入边界

唯一新的layered入口 `19-review-fix-evidence/index.json`，SHA256 `28bc8136dd57abbe6eaf23920de827a48f13175252ceb6cddf06eeac8d4ba5ad`。current closure 13464 files/722861780B，在全部actual执行退出后两遍逐项SHA/len核验；19个outer command stages实际exit0/reaped。链接旧sealed index-v2/index-v1/closure-v2的原路径与核验摘要，不递归复制旧SDK/source/indexes，不改写其grade。显式whitelist排除整个未来audit/review subtree，source/.git元数据与索引自身目录也明确排除；未采用其他actor执行。

全部命令argv/cwd/source/SDK/consumer/Oracle、regular-file stdio、bounded wait/kill-wait及实际退出记录在commands与各raw report。managed CLOSED、owner handoff、executor实际release/exit/join、native quiescence与OS进程reap分别判断；held-executor仍charged/BUSY直到真实屏障，weak red不签cleanup。缺少旧producer显式reaped字段的原始元数据保持原缺口，不用模板补齐。

native check按入口要求输出在ownWT/out；25项584049B原件逐字复制到MAIN `19-review-fix-native-check-retained`，原报告实际路径字段未重写，映射见 `19-review-fix-static/native-retention-map.json`。初建worktree隐藏.git修改前的实际raw preimage另留ownWT/out/qaplet-m3/19-review-fix-bootstrap原件。root对已closed GNU.map所做NTFS透明压缩另有Windows/Ubuntu字节证明，逻辑输入/输出未变。

最终已显式运行 `git merge --no-ff ed8db32feda74e8f0675df5013f2186e70439294`（latest accepted MAIN，结果Already up to date），见commands/latest-accepted-main-merge。未采用未接收13/17/18功能。macOS/BSD、ARM执行、实际64KiB、正式M3耐久/platform/release/CI仍not_run；本次factual journal HEAD不另获产品grade。父spec/design/coverage/ADRs/GLOSSARY原字节保持，待根fresh FULL两轴与fresh merger。
