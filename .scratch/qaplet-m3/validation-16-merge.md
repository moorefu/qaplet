# 16 根合入验收

Classification: aggregate。2026-11-19，fresh merger接收本票已审声明范围；Execution state为completed，Status保持ready-for-agent。父M3与未运行的正式门禁不由此关闭。

## 固定范围与合并

完整候选 `8061f78b9e842701c64593d980533b2cd454e80f`、产品 `2f923e574702f81110866d8c820af931a410aa37`，以 `4b22c12a9faec48bcb8110c0511c8a12ce691b6f` 无快进合入。合前MAIN `d207b5ab73db43639ffebb7a471f66d95e90c9f6` 相对共同基线 `7462c13ad4fa2ffb3ae5a9c8d91942e6a17bab24` 仅issue16 Comments、根审查聚合与context三文件变化；候选相对产品仅两份journal。唯一冲突是issue16追加Comments，完整保留候选交接段与根独立审查段。无产品冲突，没有手工拼接生成头。

[完整审查聚合](review-16.md)保持原字节。fresh Standards为0 hard violations／0 actionable heuristics，Spec为0 findings；固定完整8 commits、59 paths、57非journal变更，而非最后修复delta。两轴报告SHA分别为 `f463410348c72c834db45de3dd1a6dffaa61503d326a4e28df70c585fac696d2`、`ab25d5b8782afdb8a3c1ec45756964693e67bbab3c4c9e2ae24ffad6019b1fcc`。固定packet目录 `out/qaplet-m3/reviews/16-nexttick-7462-8061/` 再次分别verify通过；packet SHA分别为 `020a660e63e972f420c112f89b06f5a6de1aa62d9410edb28b735aedbe3ca10c`、`51e4e916717ad9d79e0122cdcdb62f4e80e25c14c31555e8b44a8ee5ea8d202e`。两轴为静态审查，不新增产品执行成绩。

## 主字节与证据身份

新收据目录 `out/qaplet-m3/16-merge-2f923e5/`。`byte-audit.json`核对682项MAIN raw／index／合并Git／候选Git／产品Git／冻结recipe逐字一致，1,227项冻结源对应产品Git；503 SDK组件、532分发文件、531 ZIP成员的SHA／size相符。唯一新增文档 `docs/development/node-checkpoints.md` checkout为CRLF：先保存确切preimage、SHA和长度，证明raw.replace(CRLF,LF)精确等于MAIN/index/候选/产品/冻结recipe后，仅该路径规范化。原件与证明在 `checkout-preimages/` 和 `checkout-eol-proof.json`；没有全树restore或autocrlf设置变更。

父spec／design及全部ADR共14份Git保持规划 `679061c1dff297346d023bd5a374b682a89fecb2` 原文，合前／合后raw保持各自原字节；原有历史Markdown换行未改。coverage保持合前MAIN原字节，沿用既有Execution tracking delta，不称为整份规划原文。72份根aggregate在合并验收时原字节保留，随后仅implementation按授权追加本票验收事实，旧内容原字节前缀保留。完整候选[16-validation](16-validation.md)与所有根审查聚合保留。central context由109项逐项保留并加入16-validation与本验收为aggregate，最终111项唯一分类；issue16仍为Spec reference，不复制短期raw contexts。

正式handoff SHA `3c24b1057129e18415bcf6a8460cb6a314c25cfcb98bc314902533fce2293ae5`、当前v2索引SHA `acf061cd41f7f045b3beb8440d7ad0f54df1cc54088e9fa52adf3ec01a95b30d` 与preliminary-v2 SHA `3ac56191c11c27d435b228813ff2d9e869f31f9a66aa4f00751e771c2d8aca06` 再核对。独立既有 `16-handoff-audit/layer-index-byte-proof.json` 对当前12,857项／1,101,203,580字节及历史25,108项／2,158,917,149字节的完整重哈希证明保留；本次核对其原件与sealed指针，不重复扫描这些大库存。v1误含audit live目录的旧索引保留superseded身份，未改写为v2。

普通供应recipe `2dcd0daf02d855535033a3e5c30667c4267ee8265b19cfd3273547f0e3e96377`，SDK `19291696bf887c8234b0e4d220963346ac9dcacc68a6995901ba742109cb7992`，ZIP `092d602909250579c26f5f873f0837cc8c3d015e6911b648ea55296f0bb311ec`，CLI `ddd7d05e4742a30f32945b2c1851f54ece4438b82cb52ee977fe6854f3749862`，Host `d5e8e5812d5b9e9b8573dd007a6c3a302423b67405e03588685b3767f7eaf9eb`。沿用已接收12的canonical input ec399c55、patchset282cdbfd和engine source808f3262，没有新增引擎输入晋级。

## 适用主入口与原执行范围

`validation/validation.json`记录11条MAIN Ubuntu命令全部通过：普通dev.py preflight、context、Abort／files／path-url／process／events／Buffer嵌入、URL输入闭包、能力／类型生成及七项capability合同。实际Ubuntu-22.04、Linux x86_64、4KiB、uid1000、主物理 `.cache/` 与常规文件stdio已记录。受限WSL不可见发行版的实际失败stdout／stderr／退出码单独保留；用户上下文实际Ubuntu执行通过，不把受限失败外推为系统无WSL。仅此次子进程传入core.autocrlf=input，682项产品输入另以raw逐字核对。没有把sdk-build.json误传为其他recipe receipt schema。

未重建SDK、重跑完整check／engine／loop／其他profile或全目录SDK。当前2f923来源已有Linux／Windows各CLI13、包外C21、Abort14通过，formats Linux33／Windows35，SDK Linux235／Windows234加一项optional symlink privilege blocked；Ubuntu完整527 tests／248条件skip及C bootstrap、三个SDK package合同通过。这些实际进程均已reaped，成绩保持原source／recipe／平台身份，不称为MAIN重执行。固定Node三flags、四环境哨兵剔除、同fixture与同字节sealed纯C边界保持。

8条消费者link链含Abort GC双对象及其他单对象，在实际执行者退出前保存compile／link／repack对象；默认Host26个x86对象／52个CPU对象绑定属于producer退出后的观察，另三默认binary各单对象。原library events.o临时SHA仍UNKNOWN，实际sealed archive member的只读提取是独立身份，不是重编译或原临时对象SHA。ARM仅编译／重打包，无ARM执行。Windows Abort v1 host metadata schema失败原件保留，v2只改变metadata适配并在独立目录实际14通过。

## 接收边界与frontier

接收nextTick／queueMicrotask、CJS／ESM及普通回调顺序、可续接TICKS/JOBS/REPORT、合计slice quotas和不可跨driver重置的累计账本、Host／Abort真实交付与预算／错误／能力／实际资源责任。实际allocator NULL布尔事实与已知quota拒绝、OS错误分别留证，不依赖私有分配序号／全文消息。managed CLOSED、owner handoff、执行者实际exit／join、native quiescence保持独立；held worker未退出时仍charged／BUSY，unknown cleanup不签发零资源或清理成功。

01–12、16及26已接收各自声明范围；13／19仍in_progress，14／15仍not_started。16新解锁17／18／22／23／27／28，各已满足06／09／26的适用前置，均只解锁、未领取。完整timer阶段由17、精确活跃／总deadline由18、强exit／退出钩子由19／20、异常监听恢复由21承担；不因此完成它们。父M3、正式五原生宿主、实际64KiB、耐久、严格证据、旧M2与发布欠项均未晋级。未运行CI、push、PR、设置变更、工作树清理或关闭父spec。
