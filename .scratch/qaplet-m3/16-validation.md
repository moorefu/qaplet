# 16 · Node nextTick 与可续接检查点交接事实

本记录固定本票完整声明范围的实现与当前实际证据，供 root 独立审计、fresh Standards/Spec 与 merger 使用；不是独立审查结论。Status 保持 ready-for-agent、Execution 保持 in_progress，原要求／验收条款与父 spec/design/ADR 未修改。

## 固定身份

领取基线为 e025f2b14dc85e9f58b9da23b750d593e4740e5d，已含 accepted12／26；最终合入的集成基线为 7462c13ad4fa2ffb3ae5a9c8d91942e6a17bab24。分支 `codex/qaplet-m3-16`，独立 worktree 在主仓库 `.cache/worktrees/qaplet-m3-16`。产品／fixture／recipe 提交为 `2f923e574702f81110866d8c820af931a410aa37`；此后的票据 Comments 与本记录不进入该 SDK recipe，也不把后续文档 HEAD 冒充已构建源码。

| 原件 | SHA-256 |
| --- | --- |
| SDK recipe | `2dcd0daf02d855535033a3e5c30667c4267ee8265b19cfd3273547f0e3e96377` |
| SDK 组件集合 | `19291696bf887c8234b0e4d220963346ac9dcacc68a6995901ba742109cb7992` |
| ZIP | `092d602909250579c26f5f873f0837cc8c3d015e6911b648ea55296f0bb311ec` |
| CLI APE | `ddd7d05e4742a30f32945b2c1851f54ece4438b82cb52ee977fe6854f3749862` |
| 默认 C Host APE | `d5e8e5812d5b9e9b8573dd007a6c3a302423b67405e03588685b3767f7eaf9eb` |
| canonical v3 input | `ec399c55a061f9ec09b18a8bc682f38ebb77b6fcb054cc634c82eacb000dc0a5` |
| patched engine source | `808f3262849f9cd5351a41f4a839d6524941580ff2ae10381ff20981297abb8a` |

普通供应原件在 `out/qaplet-m3/16-final-sdk-2f923e5/`，含 `sdk-build.json`、`source-snapshot.json`、`workflow.json`。沿用 accepted12 的固定引擎输入，没有新 engine patch 或未验输入晋级。所有 SDK／APE 与包外 C 编译在 Ubuntu-22.04 使用 MAIN 物理 `.cache/`；Windows只消费同字节 APE／ZIP。

## 实现接缝与边界

私有 `src/node_checkpoints.{h,c}` 收拢 callback/argument FIFO 根、实际 entry origin、TICKS/JOBS/REPORT、quota 续接与 immediate cutoff。CJS 根／普通外部回调先清 ticks；真实 ESM 根先清引擎 jobs。jobs 期间新 ticks 等整个 job drain 完成；queueMicrotask 是 JS_EnqueueJob trampoline，不是第三队列。Node 固定模式走此路径，旧 M1/M2 的四类轮转／计量合同保持。

每推进片段合计最多256 ticks/jobs、32交付、256KiB I/O，可由公开配置收紧；超出 Node slice 最大值的配置在创建前拒绝。剩余额度在内层继续传递，暂停后先续同一 stage/ledger/cutoff，再考虑新 ready 交付。同步 Host 返回与手动 Abort 不制造外部检查点；实际 native Abort、work/process/I/O、业务事件与 timers 的 owner JS 路径打开真正交付检查点。

根 TLA 仍 pending、当前检查点完成、累计 root 账本保留与已完成 owner handoff 可退役分别处理；不将所有旧工作数据绑至整个根完成。quota暂停仍持有当前 handoff。CJS 的任意 Promise exports 不是根 evaluation Promise；仅实际 ESM eval Promise进入根等待。CJS 导出拒绝仍按完整 REPORT，nextTick 中补加 catch 可处理，未处理则应用失败。

默认 uncaught tick／queueMicrotask throw 立即停止后续用户 ticks/jobs/ready，结果是普通 Node 应用异常，core 可保持OPEN且无永久首因；其他Runtime继续可用。Promise reaction throw形成rejection，仍允许同检查点补加处理。stop/FAILED/CLOSED不领取后续工作，queued根在Context存活时释放，native物理所有权仍由原路径取消／退出／join／quiesce。

nextTick 记录与参数槽按实际Native持有计入总额，JS对象／engine jobs仍在引擎堆中计费。已知Native预检拒绝是RangeError/ERR_QAPLET_LIMIT；两个命名allocator-family probe必须先观测真实NULL布尔事实，再签永久Memory首因，不依赖分配序号。能力／可调用类型来自同一矩阵生成与校验，声明保持partial，不把本轮局部宿主执行改成全平台verified。

Node完整timer/immediate阶段由17、精确活跃／总deadline由18、强exit及退出钩子由19/20、异常监听恢复由21组合；当前基本有限dispatch/内存／首因责任已经生效，不延后给38/39。

## 当前实跑

| 当前2f923来源 | Ubuntu22.04 WSL2 x86_64 / 4KiB | Windows x86_64 |
| --- | --- | --- |
| 同字节固定Node CLI／文件断言 | 13通过 | 13通过 |
| sealed包外纯C检查点 | 21通过 | 21通过 |
| 既有Abort/EventTarget定向 | 14通过 | 14通过 |
| 既有文件判型／资源定向 | 33通过 | 35通过 |
| SDK完整既有目录 | 235通过 | 234通过＋1 optional symlink privilege blocked |

CLI均用原版Node v24.21.0三个锁定flags，实际归档member字节核对，四个Node环境变量显式设置哨兵后剔除；无console/stdout占位。C21覆盖小/大quota同序、双队列递归、默认uncaught停止与独立core事实、同检查点handled rejection、CJS导出Promise root/IDLE事实、跨driver root/delivery累计账本、exact-limit与首个超额、事件FIFO/饱和与独立stop、root pending的work容量复用、已知Native拒绝恢复、实际NULL及17-byte原生推进对应单次64KiB逻辑交付。

held-stop／held-exception使用真实worker门禁：输入被复制后修改原JS buffer；close时执行者仍被持有，engine已释放但Native仍CLEANING，quiesce未完成与destroy BUSY；释放门禁后worker仍可读原17／写保留输出，再由实际退出／join与QUIESCENT完成释放。受控门禁、allocator-family与GC probe单独标注；formats里的unknown-close负例证明保留/BUSY，不将其签为清理成功。

最终 `check --native-fs` 为527 tests、248原条件skip及系统C bootstrap通过；实际SDK package三项合同在供应原件/当前native报告下全部执行通过。原check目录在worktree out，逐字transport见 `16-final-2f923e5-native-check-transport/`，报告原路径未改写。工作区359份既有Markdown的raw CRLF均逐份严格等于HEAD／冻结source的CRLF归一值，没有批量改写；仅自有gitdir指针改为跨OS相对路径，见working-source proof。

## 原件、失败与所有权证明

当前分层索引为 [evidence-index-v2.json](../../out/qaplet-m3/16-final-evidence/evidence-index-v2.json)，SHA `acf061cd41f7f045b3beb8440d7ad0f54df1cc54088e9fa52adf3ec01a95b30d`，固定12857项当前原件；preliminary层固定25108项自有旧候选／TDD／routing资料，并指向accepted12与两份原只读探索sealed parents。没有递归复制或改签旧SDK/source/packet。

三个Linux专门消费者的 `consumer-chains.json` 固定8个实际link组，含当次x86_64/ARM对象在消费者执行／退出前的复制：source/header/archive→actual compile object→特定single或multi-object link→repack→实际Linux与同字节Windows执行。ARM对象只证明编译／重打包，不是ARM执行。

默认Host/CLI/examples另有4个真实link组的after-producer-exit持久对象绑定。默认构建先把 `src/events.c` 的 `events.o` 入archive，再被Host同名compile覆盖，因此原library临时path的SHA明确UNKNOWN；不得拿后来的Host对象SHA代替。两个实际sealed archive的events.o member由锁定ar只读提取并单独定身份，未冒充原临时对象。原binder拒绝与后续按命令时序区分的记录均保留。

保留的红／失败包括missing API、native Abort漏checkpoint、uncaught后真实forbidden effect、CJS Promise exports误当TLA，以及早期loader/ARM archive路由、allocator未观察NULL、hidden gitfile写模式、外部driver host schema问题。d329的Abort旧4MiB在JS前失败，accepted12/候选同public factory A/B均Memory/NULL+rollback complete；8/12/16MiB可创建且同峰7324542。仅该probe改有限12MiB后仍由原无限保留数组触真正engine refusal，产品默认不变。Windows旧逻辑I/O的Host状态在CRT offset0覆盖前26字节的raw失败也保留；最终consumer先fstat实际65536及原句柄，再fseek结尾写自己的状态，两平台仍逐字验完整payload+marker，没有adapter挪删字节。

Windows Abort首个adapter把host传string，首C命令exit0后报告构造TypeError、cases为空；原 `16-final-2f923e5-abort-c-windows/` 仍是routing失败。最终真正14项通过在 `16-final-2f923e5-abort-c-windows-v2/`，不是覆盖原件。

未签发macOS/BSD/ARM/实际64KiB、正式M3耐久／全门禁／发布；未触发CI、push、PR、全局设置或工作树清理。下一步由root按固定base/head做独立审计、完整fresh双轴与merger接收。

索引v1曾误将独立 `16-handoff-audit` 目录当时5份中性proof descriptor列入preliminary清单。v1保留原字节／身份；正式v2已排除整个独立审计目录，只对具体当时文件快照负责，不宣称增长目录后续完整库存，也不将审计材料当owned execution层。
