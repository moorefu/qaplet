# 19 根合入验收

Classification: aggregate。2026-11-19，fresh merger接收ticket 19声明的本地纵向范围，Execution completed，Status仍ready-for-agent。local_complete=true；父M3、formal_complete及release_ready不由本票完成。

## 固定审查与合并

完整base／merge-base `ed8db32feda74e8f0675df5013f2186e70439294`，候选 `4f68b5aae56d4bf3dab91951646e448520ed6e34`，产品 `4ca040ad805c15220aaaa04c67b82f1990bc9807`。从干净MAIN `10437430590b64e149d069a2f63b678bccb21fc4`，以 `0080c2d955ed32efdd51f561ddc924ab7d4f1c19` 正常无快进合入。MAIN相对共同基线仅三份根journal/context变化；候选相对产品仅两份journal。唯一issue19 Comments冲突保留完整候选journal、根旧审查与根新复审段，没有产品冲突或生成头手工拼接。

[完整修整复审](review-19-repair.md)原字节保持，Standards 0 documented breaches／0 remaining heuristics，Spec 0 findings；完整18 commits、74 nonjournal文件、八个有序engine补丁与actual compiled quickjs.c/h均已审，不是最后helper delta。两轴只静态审查及查看原source-bound证据，无新增执行成绩。fresh merger分别再次verify `out/qaplet-m3/reviews/19-exit-ed8-4f68/{standards,spec}` PASS；packet SHA分别 `f6b8baf6ef96f167fa290f3cb8cfad071a4cfe792b83d37656dda2abdfb3f605`、`1b3936cc2ea4a49eb64753c21dd0ee678fe643bbcb5f3ca75340b2ecc211558c`；完整diff SHA `a873c21969fccbc81c68ba4cae1f1a4444c96b75876b4ee8d789a6094599aa86`。报告原件SHA分别 `1b876b865acebaba4c5c9faf48740193f5fce5fa5e72e797fe22cfd5daed318a`、`a3ea852e6c9f8f13dbab0e15d9f60ff8ee74c8d5a78fa01a2cdb9610c96d3d40`。

## MAIN、固定供应与保留原件

新收据目录 `out/qaplet-m3/19-merge-4ca040a/`。`byte-audit.json`核对716项MAIN raw／index／候选／产品／冻结recipe逐字一致，1,285份冻结源对应产品Git，981份非journal index与完整候选一致；533 SDK组件、562分发文件、561 ZIP成员实际读取核验。合并Git与最终验收Git的相同产品输入由`postcommit.json`记录。没有重建SDK或新增产品执行，不将这些静态核验写作运行成绩。

普通recipe `c4962e4b51d8d98ac52349b72e7f05b10bc4380e5359ed147d364bdeb6e9377b`；SDK `edaaa414687f97c1c6c2c21c16faff30608a6f09bdb9d18475b55589bb2a34dc`；ZIP `f1748e6efd19be7c891493197ec0642ec0abb82508155cac05a0fbd15d9cb46c`；CLI `9e7400cb1efc75760c34a9d6c0251b1c1509daa70e7ff6cce85c32783acdbc9c`；Host `d543254beb68a4f0fde84205c1ee9a0fc8d234c1951c1eba912c87347ba495c5`。旧5da与新4ca均716项recipe；此前728是额外输入union，不是删去12份recipe。

canonical锁显式晋级为pinned input `405c79cb37a0753a4ac7daa6bc7004002fc365d6d2724f36fa4293df696d8637`，锁SHA `7c56e1475c92330f19e072086072a79cf9ca84952f4524f9385ef75883defc8f`。八补丁manifest SHA `9f2280ac432f2ba5d1ae9f09d50793de847f5488dd87a7f16ef2969a98278143`，patched QuickJS item SHA `5dcc17fa5b0671e4d68c6333b8938176ef67b594ae9a508590e1845a35063e1f`与whole canonical input ID分开。`bindings-audit.json`独立核对8 patch、上下游各109条inventory摘要及18份actual compiled输入，包括完整quickjs.c/h与patched inventory对应；不声明保留完整109文件树，不用mutable .cache充当旧source。Nightly libc source映射仍unproven。

9条当前C链（exit5／checkpoint2／files2）的实际两CPU对象及controlled extras共24个retained对象、9个published images、两份sealed archive的64个成员重新核验。Windows实际9个C images同字节；119条raw command引用出现包含重复引用，非119独立运行。默认Host的实际多对象compile/link/repack列表保留原producer结构；没有将其flatten为单对象。旧events.o临时对象身份缺失仍UNKNOWN，sealed成员实际身份是独立事实，未重构旧临时SHA。ARM仅compile/link/repack，无ARM执行。

唯一当前layered index SHA `28bc8136dd57abbe6eaf23920de827a48f13175252ceb6cddf06eeac8d4ba5ad`及其七个sealed指针重新核对。独立既有mechanical receipt SHA `105eea5498e218cba0a9c5162d9eaa9387a63b46aadaa2c4bcd17c45ce804aaf`确认当前13,464文件／722,861,780B完整SHA/size重放；source-body-reuse-proof SHA `e999ec06952b8b2883b776b3537510444aa0e87187f084f8e70643e898149997`保持。此次重核sealed proof和适用当前组件，不重复扫描历史多GB库存，不递归复制旧SDK/source/packet。native check保留的25份／584,049B仍用原ownWT路径字段及retention mapping。

父spec／design及全部12 ADR保持规划 `679061c1dff297346d023bd5a374b682a89fecb2` Git字节与合前raw；coverage保留合前既有Execution tracking delta，不称整份规划原文。77份根aggregate合并时raw保持，随后仅implementation授权追加本次事实且旧raw前缀保留；所有旧review/validation原件不改。central context原114项分类与顺序逐项保留，追加7份候选journal和本验收为aggregate、issue19为Spec reference，共123项唯一分类。未来ticket reference继续用Comments之前的requirements prefix，不将整份完成journal放进common。

本次716项产品输入无需EOL规范化。Ubuntu入口前另逐文件证明167份checkout差异都精确为CRLF→LF（含160份合前历史文件及7份新journal）；仅本次父子进程设置core.autocrlf=input，无全局／仓库设置或历史文件重写。合前自有可变journal preimage及冲突原件保存在新收据目录。初次journal resolver的过强完整prefix断言在写入前失败，修正为逐段核对后完整保留双方内容；从未提交冲突标记。合并diff whitespace检查指出九条原patch空白context行，保留已审／供应patch原字节，没有为了检查重写补丁。

## 适用MAIN入口与既有执行范围

`validation/validation.json`记录12条MAIN Ubuntu命令全部PASS：`dev.py preflight`、`dev.py context`、`input_lock.py audit`；Abort／files／path-url／process与exit／events／Buffer嵌入`--check`，URL bundle闭包，`capabilities.py --check`覆盖能力／类型／version，以及`unittest discover -s tests/contracts -p test_capabilities.py -v`七合同。实际Ubuntu-22.04、Linux x86_64、4KiB、uid1000及主物理`.cache/`已记录；每条命令实际三常规文件stdio、有限wait、实际reap，外层WSL亦显式wait/reap。未在Windows编译，未新增supplier、SDK全目录重跑、完整native check或45／68／M0重跑。

4ca原source-bound已运行范围保持：[repair validation](19-review-fix-validation.md)中两宿主CLI exit28／checkpoint13／format41，files Linux14／Windows17另各2 product-only；公开C exit26／checkpoint21／files6；App weak8／Core weak5均为expected storage red。legacy SDK Linux235／Windows234加1既有optional symlink privilege blocked；native 527 tests／248显式required-evidence skips及system-C bootstrap PASS。原50ms合同两宿主实际通过，不外推任意竞争负载。四条format C及八个Windows额外files未在当前修整source重跑；旧5da成绩不升级。旧405输入M0 causal17与engine probe保留旧source身份，不是新4ca M0或正式44成绩。

产品／fixtures在供应前冻结；旧adapter已拥有副本。首次files CLI前发现未用副本仍指向旧供应，保留unused原件，再冻结路由v2后才执行该component；cases/assertions/flags/Node环境/监督策略未改，不虚称所有adapter早于SDK冻结。旧minimal 50ms并行编译失败及隔离same-byte PENDING诊断均保留。缺失旧inner reaped字段仍缺失；冻结Popen.wait源码和外层显式reap是不同事实。

managed CLOSED、owner handoff、实际executor exit／join、native quiescence分别核对。held executor未真正退出时work/data容量仍charged，WAIT_TIMEOUT／BUSY保持到实际release、exit/join和native quiescence；raw cleanup false／uncertain不写成零资源或cleanup success。weak expected failures只证敏感性。allocator实际NULL布尔事实、已知quota拒绝及OS ENOMEM保持独立。

## 本地接收与后续frontier

接收专门强终止传播、纯JS不续行敏感性、多Runtime宿主存活、Core-first callback exception所有权、公开正负预算／错误／能力／物理资源合同。仅本票Execution completed并勾选AC，Status仍ready-for-agent。01–12、16、19及26已接收各自声明范围；13／17／18仍in_progress，14／15仍not_started。20的直接依赖19已满足，但仍等17，原DAG没有变化。

父M3、正式五原生／实际64KiB／耐久／严格证据／旧M2与发布门禁均未完成；macOS/BSD及ARM运行保持not_run。没有push、PR、remote CI、设置变更、删除／清理工作树或关闭父规格。最终验收提交与干净MAIN状态、各收据SHA由新`postcommit.json`记录。
