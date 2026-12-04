# 13 审查修整：当前验证交接

本记录仅交接实现与实际证据，等待 fresh 完整两轴复审及 root 接收。Status 保持 ready-for-agent，Execution 保持 in_progress，AC 全部保持未勾选；不解锁14／15或声明完整M3／发布完成。

## 源码与修整

供应源码 `bfd3e296311f0009a0d5fd479d1b42bada62519f`。已在所有执行退出后合入最新集成 `ed8db32feda74e8f0675df5013f2186e70439294`，合并头为 `b0c79123193570bf74195ea5b7d4354a1699dd50`；增加的只是跟踪／审查文档。884项recipe输入在Git、实际修整checkout及实际冻结供应树逐字相等，见 current-binding/after-final-integration-merge-recipe-equality.json。后续本journal提交不改供应配方。

成功ESM包选择按完整caller URL／specifier／实例固定import profile分别持有，独立于canonical URL job；各字符串分字段比较，无分隔符碰撞。逻辑选择与URL alias均计入resolver count/bytes和Native，直到close，miss／普通package解析失败不发布成功选择。CJS source／cache仍按实际引用独立退役。相对／绝对CJS lookup、legacy main和bare subpath在文件／扩展／目录探测之前由共享私有module-store按本机路径词法归一化，再做realpath。旧模式及ESM exact规则保持各自入口。

目标遍历使用具名私有result enum；Windows native spelling转换归共享module-store所有，移除迭代遍历未使用的depth传递。没有新增公开API、引擎patch、默认预算或ESM reset。

## red → green 与资源

P1公开CLI的旧2b供应实际失败，固定Node成功；32f初次修整供应通过相同P1 driver。P2先有误用隐式.cjs扩展的setup原件，不作产品成绩；修正为已声明.js搜索后的32f产品失败、Node成功。最终bfd相同driver在两host的产品／Node均通过。旧attempt与供应保留各自身份。

新增sealed public C验证低resolver额度下的原namespace、caught quota后的OPEN／无核心首因、CJS source与module实际下降而ESM选择仍保留，以及实际calloc NULL的FAILED／首因。held worker在实际释放前仍要求WAIT_TIMEOUT／BUSY及未退役工作资源，释放后才quiesce／destroy。新增三case使package C为19项；既有esm-held的公开额度由3改4，用于容纳新增的真实logical选择责任，未断言私有字段、分配ordinal或全文错误消息。

| 当前实际执行组 | Linux x86_64 | Windows x86_64 |
| --- | --- | --- |
| 13 sealed public C | 19/19 | 19/19，同供应APE |
| 两条review回归，产品与固定Node | 4/4 | 4/4 |
| 普通package CLI／实际OS／cache文件变更 | 10／7／2全pass | 10／6／2全pass；optional file-symlink privilege blocked |
| accepted12格式 C | 33/33 | 35/35 |
| accepted26文件 C | 6/6 | 6/6 |
| capabilities C | 19/19 | 20/20 |
| accepted16 checkpoint C／公开CLI | 21／13全pass | 21／13全pass |
| 08 Path/URL普通／controlled hardening | 16／1全pass | 16／1全pass |
| 默认Host完整SDK目录 | 235/235 | required全pass；234 pass＋1 optional blocked |

格式普通／deferred／controlled／实际OS／配置变更、既有独立review fixture及原版Node cache／legacy driver也均通过，保留各自原scope。四个NODE环境变量显式清理，原版24.21.0两exe重新与原归档member逐字核对，三flags固定。普通产品／Node使用三路实际regular stdio及bounded实际wait/reap；specialized C外部observer另记录423个direct child的实际wait。正常退役与受控unknown-close／OS／故障成绩不合并。

Ubuntu native-fs入口从实际修整checkout、共享MAIN物理.cache执行：527 tests，248显式skip，bootstrap pass；不是远程CI／M0 Full。native原始报告保留在ownWT/out，root保留副本仅逐字复制，retention-map逐文件绑定，未改报告内路径。

## 当前身份与索引

SDK位于主仓库 `out/qaplet-m3/13-review-fix-sdk-final`。recipe SHA `d5fe555764ad5dffbec15b2e9c065205f71f77cc35c14a2a94a46b5dc0d612c5`；SDK SHA `9ba8b303ef42f44e1174497ae7018264f3c1e9806465e5021b4daaf7da56c6d5`；ZIP SHA `44e2cac1178a186b44342c119387028a46bd0c756b5cd475453ed6dd3e69944c`；CLI SHA `a40c22e72ed14369bd7c9bbef73f620f219bbc7692c819c4509e822b8f9cf5fd`；Host SHA `259e67dab27a139ff49422e745174c68fbe9f5a6d146bd143702e452338ea917`。884 recipe／699 SDK组件／727 ZIP成员，精确关系与26组报告见 current-binding/validation-summary.json。

最终索引 `out/qaplet-m3/13-review-fix-evidence/evidence-index.json`，SHA `8847370748800ae3ed271fdd7d65c83e73b7d212028bb6facd18c69019accd68`：23047 current文件，另有3419 preliminary文件和5个sealed-parent指针；排除整个audit子树，不复制／递归跟随历史SDK、源码或packet。旧review fixture只按本次实际使用的两个fixture目录保留完整引用闭包。preliminary索引SHA `5795a2a64deb73da3d6608379bb8e9f2ca84f275b66667549f86bfc7d3a91f66`，sealed-parent索引SHA `ae8904da4e4abff2838a1792292f619a5fb7865e6fab3c20b8e5c3538044f7dd`。

原始命令／日志由supplier-final、final-{linux,windows}-entrypoints、实际frozen SDK脚本与各consumer-chains.json绑定。默认Host为26对象／52个双CPU对象；specialized consumer为14条真实compile/link/repack链／28对象，均在临时清理前保存。当前library events.o两CPU通过外部只读pre-exit观察与sealed archive member逐字匹配，补充report在 current-binding/observed-library-events-binding.json；历史供应被覆盖的events临时SHA仍UNKNOWN，不重构。

Windows optional file-symlink、ARM执行、macOS／其他host、全平台／全M3及发布均无成功外推。own隐藏.git仅用r+b改为已验证同目标的relative指针，当前字节已保存；原absolute raw preimage未保存，不事后重建冒称原件。该元数据不在884产品配方内。所有当前自有供应／consumer／Node／native进程已实际退出并reap，无CI、push、PR、设置或清理动作。
