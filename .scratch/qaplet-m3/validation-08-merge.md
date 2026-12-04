# 08 根合入验收

Execution state: completed，仅本票声明的双平台 Path、WHATWG URL/URLSearchParams、所选 file helpers、来源/类型/有限预算/错误及适用资源责任。Status 保持 ready-for-agent；父 M3 和正式五平台、实际 64K、耐久、严格证据、旧 M2 与发布门禁继续未完成。

2026-11-18，fresh merger 从干净集成 `8f9ab84b22a00fa9dd311ee8c3ca4203a78eb232` 将完整候选 `866c6e196c4a4519bcdaf59722e68871a81b1e60` 以 `004525c7bad09ac39b011305f0b9e5f4ad0f4d46` 无快进合入。无冲突，无产品修改或手工生成头拼接。集成和候选的共同基线为 b658fbc；合入后相对候选仅多出根收齐两个完整复审报告后追加的 [review-08.md](review-08.md)，该文件保持 8f9 原始字节。原始08和修复工作树均未改动或清理。

完整新 Standards 0 硬性违规／0 可行动启发式发现，Spec 0；原 P3 重复 globals 和 P2 Unicode CLI 回归均关闭。两份原报告 SHA256 分别为 `70234a21c17c209baa8ae280d6d2d41aab34a03cdfb28035e1cb75b17aa8d07b`、`54f477c63be58e95948abae482654183c93a97474e7dd1207e11f352f2261a15`。合入阶段再次 verify 两个完整 axis packet，通过；未派发自审或借用旧头结论。原两轮正文、反例、失败与全部版本化 raw 保留。

| 身份 | 值 |
| --- | --- |
| 实际 Ubuntu 供应源码 | `95aca890ecea71c9477e86ca624a0cc311e494f4` |
| 457 项 recipe | `bcc7be4a26a26cb023cc8615cd95e0446cd231de9bd4d00c92689be3ba731c27` |
| SDK content | `a73ba42baf2a4e0b3f5625e75484d93edb124e7908d7a5a4d69ba5c3eb9af8fa` |
| SDK ZIP | `35003bf8af0e7fe205b08fc4e26a2415a12de2d881a4808d34e4bf704fd3dc4a` |
| CLI APE | `f7f52542a3fa802a94e138e023ddd5c546070d95f8d6ec1358e7918396cd38c0` |
| neutral final index | `c01cccbf073280abbca50b3f154d612217f2fcff4810ff750a64f6d1fd92a192` |

新主收据目录 `out/qaplet-m3/08-merge-95aca89/`。`premerge.json` 封存原集成 856 份 tracked raw 摘要；`handoff.json` 核对主 raw、merged Git、候选 Git、实际95 Git 与冻结 source 的全部457项路径/摘要/大小，966项冻结快照与95 Git逐字相同，329分发文件和300 SDK成员及ZIP成员通过。主 checkout 新增 `docs/development/node-path-url.md` 的21处 CRLF 经逐字证明仅换行不同后恢复供应LF，原5531字节保存在 `crlf-preimages/`，原SHA `71b88c7e0be52ac6b64cf22dd3d0b07b32e4e00f9bf5e2a15efe1a9829cbc7ff`，目标5510字节/SHA `7868b80b5eda0e260b969fab3ea8d183eea38d78a0b23bf92af6a8aa41365c00`；没有全局Git设置、宽泛restore或改写历史文件。初次审计错误假设 ZIP 去掉 sdk/ 前缀的失败助手另存为 audit-v1-zip-layout-failed.py；实际ZIP布局修正后通过，未改SDK。

`index-verification.json` 独立重新读取13,332次身份引用、9,366唯一文件、109 canonical 引擎文件、19份新报告与27份旧报告，以及五个原临时SDK上下文，每份300成员；零未解析。五份旧SDK均对各自原 e916 producer/manifest 验证，不对95 manifest冒充一致。原路径别名、source/recipe/SDK/archive/CLI/header/consumer/raw各保留实际范围。最终 `final.json` 再核验文档提交后的 recipe/index/Git、原件与保护字节，记录实际验收提交与各收据摘要。

父规格/设计及全部ADR与规划 `679061c1dff297346d023bd5a374b682a89fecb2` Git原字节相同，原checkout字节未变。833项未变集成raw在合后首先完整核对；验收仅修改本票状态、README frontier、实施记录和central分类并新增本聚合，其余已接收组件/聚合保持原字节。review-08、validation-08、validation-08-review-fix持续为aggregate，新增本聚合也是aggregate，本票作为Spec reference；路径唯一。

主 Ubuntu-22.04 普通用户在实际主 checkout、物理主 `.cache/` 上执行十项检查：dev.py preflight/context、Path/URL嵌入、URL bundle/原包/SRI/来源/adapter闭包、匹配供应完整包/manifest和457严格有序recipe、process/events/Buffer嵌入、能力/类型一致性及七项 capability contracts，全通过。`validation.json` 留下每条实际argv、退出码、常规文件stdio摘要与宿主上下文；单进程 core.autocrlf=input 只用于已证实历史Markdown换行语义。无新SDK构建或更广runtime重复，合入SHA和验收文档SHA不冒充SDK供应源码。

实际新95双宿主CLI各2项及329分发/300 SDK/457有序recipe守卫通过；实际旧e916两端Path/URL共16文件（Linux适用15）、Buffer/codec各31、受控intrinsics各1、Path/URL C各8、Buffer C各1、Process29 Linux／32 Windows、CJS各4且1024循环、capabilities19 Linux／20 Windows保留原执行身份。CLI、M1/M2 APE、公开头、双架构库和C fixtures与e916字节相同；派生元数据/manifest和含 __FILE__ 路径的 aggregate Host 不同，旧Host运行不重签。8e完整检查、95预检各保留实际源码。Linux开发Acorn重生成精确原Windows CRLF pin拒绝仍是拒绝，不改变pin；Windows重生成与普通Ubuntu离线SDK构建分别通过。

CLOSED、owner handoff、实际executor退出/join及native quiescence是不同屏障。重新核对原e916 sealed host-m3-cjs.c：11-package-c在1024循环前执行 retirement()，真实worker由条件变量保持；CLOSED仅验证engine/module/source释放，零等待quiesce仍非QUIESCENT、destroy为BUSY，释放后实际quiescence和退出才允许销毁。两宿主原常规文件stdio报告均为11-package-c通过，不以计数归零、提前free或逻辑完成冒充物理退出。Q5/Q47/Q53的公开CLI/纯C与受控probe边界保留。

当前frontier为12与26，直接前置分别08＋11、08＋09均已接收；两票仍not_started且未领取。NaN sign/payload已知partial及其他架构not_run不变，没有父M3/正式平台/64K/soak/release完成声明。无CI、push、PR、环境/输入锁变更或任何原工作树清理。

## 已接收实施工作树清理

2026-11-18：原08及复审修复工作树均在干净、头部已合入主线且任务原件逐字保留后移除；分支04438ce／866c6e1、固定SDK／输入／raw／两轴packet均保留。两树out／cache共931文件（14,769,289字节）已复制并在删除后重核；两个封存索引中56项已删除原路径的引用有精确保留别名。只排除可再生Python缓存；12／26活动树和其他用户工作树未动。前置保留清单 `out/qaplet-m3/08-worktree-retention.json`，删除后收据 `out/qaplet-m3/08-worktree-cleanup.json`（SHA256 `2b7a6fd0e292e29038b5058197b7be365718292b41e1d721e329512b30d47665`）。这是工作区保留／清理事实，不是新增Runtime清理或正式M3成绩。
