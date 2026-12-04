# 26 根合入验收

Classification: aggregate。2026-11-19，fresh merger接收本票已审声明范围；Status保持ready-for-agent，Execution state为completed。父M3和其他票不由此验收关闭。

## 固定范围与合并

主集成原头 `2400e9a1e11d9b58bf56f603f9b30cd7f812ae98` 相对共同基线 `bc71a449e0322d546914763bd7c94b086b17e1e6` 仅有根admission聚合、26 journal和context变更。候选 `d4a75bbabc6e7a64527a61e8337957afaf7d7d00` 为完整26及修复44提交／72个非journal变更文件；产品为 `f5d39f422943abf54d0d67ebab41fbdac2df042d`。以 `be09b92aadfe7362e7a394bcf833853965a3bfd8` 无快进合入。没有产品冲突：只对26 journal及context冲突作机械并集，保留完整候选journal和根最后复审comment。根[最终独立复审聚合](review-26-admission.md)原字节保持，Standards 0 documented breaches／0 actionable smells，Spec 0 actionable findings；既有两个packet再次verify均pass，没有以合并diff替代完整复审。

原Standards/Spec报告SHA256分别为 `15592cc1a79587ffb678ef0bd389f7aed59dfac7ed6b2263d56f617f85411aff`、`f6403812d629040d08e4ffd94d5381dad56bb70f202e94a17b67edf8b664dd08`。packet分别为 `8df8a6c1ad308d0690825e3f6245efae17411ec8d1473374f086ad3d7ee238d7`、`3127225fb6c82e5c635863f184c6af8416f57398937b2c3ec1cce53fe8c657e8`，原目录 `out/qaplet-m3/reviews/26-sync-files-f5d39f4-d4a75bb/` 保留。

## 主字节与材料核对

新收据位于主 `out/qaplet-m3/26-merge-f5d39f4/`。`byte-audit.json`重核515项主raw／合并Git／候选Git／产品Git／冻结recipe完全相同，1,035冻结源、348 SDK组件、377分发文件及376 ZIP成员保持实际SDK02报告身份。14份父spec/design/ADR在合前／合后raw与Git均保持规划679061c原字节；coverage未改，本来已有的Execution追踪行继续保留。根聚合原字节和唯一context分类保持，新增本验收文档仅为aggregate，最终97条无重复。

合并checkout只有新 `docs/development/node-files.md` 的27个CRLF产生raw差异；原9,247字节SHA `3a2310c2e4afe9dd39d4a527d710f3ba617288a325a5cba8676011499ceea05a` 已留 `node-files-preimage.md`。逐字证明raw.replace(CRLF,LF)==HEAD Git==frozen 9,220字节、SHA `37ba15949d11812d2aa8dad08ae2c5f886eb80a3299b4f7a001f0de4f76f7b06` 后，仅该checkout路径转LF。没有改变Git产品内容、历史原件或全树换行。

当前admission索引11,033个文件共1,144,605,641字节重新核对SHA/size；旧sealed指针、handoff字节／供应／consumer／材料／metadata clarification收据、两轴packet/diff/commit/report身份均重核。历史5,557 current02／6,287 owned intermediates／95,338 sealed-platform继续以原封存层和先前逐成员审计为依据；本次不声称重跑全部历史逐成员审计。clarification修正的95,338按结构字段取值，旧prose的93,538不改写。

## 适用主入口

`validation02/validation.json`记录主Ubuntu-22.04、Linux x86_64、4K页、普通uid1000、物理主cache及实际常规文件stdio。十条定向命令全通过：普通dev.py preflight、context、files/path-url/process/events/Buffer嵌入、URL输入闭包、能力与类型一致性、七项capability合同。单进程core.autocrlf=input不改仓库或全局设置；515产品输入仍以原始字节核对。

初次将sdk-build.json误传给只接受比较receipt的--recipe-receipt，preflight以reason='changed_inputs'失败。该调用、失败报告和日志保留在此目录根，成功重跑另置validation02；没有伪造比较receipt或修改产品入口。SDK recipe匹配由独立515字节核对证明。

没有重建供应、重复完整check或runtime profiles。已有native-fs check03为525通过／248外证skip并通过bootstrap，保留其实际生产者。当前供应CLI实际Linux15／Windows17，包外C Linux6／Windows14，另有各自隔离／numeric检查；fresh Spec另执行Windows CLI12／包外C14。既有每份报告保持自己的source/recipe/consumer/Oracle/helper范围，未改为合并头执行成绩。历史held-executor原件仅保留历史身份。

## 接收边界与frontier

普通SDK02：recipe `a98a64cd72d71926d980b8c55608d3560b648bd145257599f9bd866daa2fcac5`，SDK `c54fec007e46561e2afe6f5ba56c2f5f11194d4a9e775f168d5195eb61202fe5`，CLI `bfb1dc94afc5eeea54de7f75c231d3c69f7ce4ad687d2cbebb3cdfcee36a9f8f`，Host `5d183a445b269e66a95d0b75cdc69271e4f50e864916aae5a1ef7ba734c9912c`。Windows消费同一Ubuntu字节，未签发其他架构／正式平台支持。

接收逻辑fd／同步文件／首次预算／错误首因／实际资源责任范围。共享native_reserved_handles是本票已审容量接缝，可供未来12使用，不表示12已合入；预留容量不计作实际native handle或peak。FILEMAP|TEMPORARY在破坏性OPEN前预留，成功后只按实际资源计量，未知view/section/file责任继续保留non-QUIESCENT/BUSY。managed CLOSED、owner handoff、实际执行者退出/join与native quiescence仍为独立屏障。348原compiler tmp输入路径缺失原因UNKNOWN；留存字节不能证明原路径存在、未知对象SHA或Runtime清理成功。

01–11及26已接收各自声明范围，12继续in_progress；26单独不解锁任何后续票，仍需16。父M3、正式五原生平台、实际64K、耐久、严格证据、旧M2及发布门禁未完成。未运行CI、push、PR、设置变更或任何工作树清理，12工作树未修改。
