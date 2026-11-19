# 12 根合入验收

Classification: aggregate。2026-11-19，fresh merger接收本票已审声明范围；Status保持ready-for-agent，Execution state为completed。父M3和未运行的正式门禁不由此关闭。

## 固定范围与合并

完整候选 `94ab619945e805228ebe86c5095f0817f022ecf0`、产品 `1b9d1dfdc3782585981750d4db18f6abe96db676`，以 `f7360e99ac952fa7482d400bc96132109f72d7f5` 无快进合入。共同基线 `cdba1bf335f79a0d27cbc68800bb4f8161326b24` 是合前MAIN与候选祖先；合前MAIN `c50e9642fa7daced00dc5092404cf393381ca25f` 相对该基线只有issue12、最终根聚合和context三份文档变化。只有issue12 journal和context冲突，保留完整候选journal、根第四轮复审comment及双方唯一路径分类；无产品冲突，没有手工拼接生成头。

[完整第四轮复审聚合](review-12-windows-errors.md)保持原字节。fresh Standards 0 documented breaches／0 actionable Fowler smells，Spec 0 findings；两轴覆盖完整29提交／169个非journal变更文件，包括原12、所有修复、已接收26组合和83处说明压缩，并非最后delta。原packet目录 `out/qaplet-m3/reviews/12-format-url-1b9d1df-94ab619/` 再次分别verify通过。Standards／Spec原报告SHA分别为 `3d32d9224006c16b497bb49fd6f95389680c43c92c4157d24bbecc8c6744dd98`、`5fc639a50e8683c43d657ef423fc84d727f3ca248c495209920da41255e0b983`；packet SHA分别为 `b9113420a0145d3fa9b0e61a6ced8199a3c27d9f9af8d5b1f138dc5122469ee4`、`5dbf32ae88fabfc2e6f9a56e55be92c97963d02b0406dedfe6c8ba8644219cde`。

## 主字节与证据身份

新收据目录 `out/qaplet-m3/12-merge-1b9d1df/`。`byte-audit.json`重核647项MAIN raw／index／合并Git／候选Git／产品Git／冻结recipe相同，1,189冻结源与产品Git相同；472 SDK组件、501分发文件和500 ZIP成员SHA／size相符。14份父spec／design／全部ADR在合前、合后raw／Git均保持规划 `679061c1dff297346d023bd5a374b682a89fecb2` 原字节；coverage相对合前MAIN未改，既有Execution追踪delta继续保留，不称为规划原文。18份根review聚合原字节保留，context按唯一路径分类，本验收仅为aggregate。

checkout有24个候选新增recipe路径出现CRLF：一份module-format文档及23个非常规扩展／extensionless fixture。每个实际preimage原字节与SHA已保存于 `checkout-preimages/`，`checkout-eol-proof.json`证明raw.replace(CRLF,LF)逐字等于MAIN Git、候选、产品及冻结recipe后，只将这些路径转LF。没有语义产品提交、全树restore或autocrlf设置变更；其他历史文档换行保留。

当前索引 `12-windows-errors-final-evidence/evidence-index.json` SHA `f381078a3d9efa3e0e03df1e7d161e930888b8ce6e47916b380c92e79b1fe96d` 的11,237文件／328,487,859字节重新核对，三个sealed父指针和superseded provisional索引也重新核对。独立neutral binding SHA `4cfd782e357ef49d222a1a254afbcfe95422bd1ca2e8f65d8c56732f24a66830` 保持：11,242物理唯一文件、六条compile／single-link／repack链、十二个CPU对象、六个实际Windows APE及十四份C／CLI记录。原索引230022 review anchor由neutral receipt限定到实际cdba派发基线；旧“六binaries”措辞保留在被替代指针，不改写任何执行成绩或文件身份。

普通SDK recipe `d161190474a330cf02379d878adf7ba77489c18b52c6515ac649e18e835d2e69`，SDK `2987cedd4f21abbcf0c4f9c45d5a8867386178b18a72ec7202257729906c65d4`，ZIP `dd8a9fc812c26c3d9c645eb8bf42588eb0acb61d4d667670ca08d94069abda9f`，CLI `7bf861f5cb1860a2205b693b74d43cca2790265fb1d812c8b5c371aff8e23649`，Host `a5077286899f636c53d5c91ebf02fc462ab4239d304ce9cf0919e5e0dac54abd`。新版本化引擎patchset `282cdbfd305c811238ac5f2bafc5960dfb4348f33f7972dff48a75040ec3d10a`、source `808f3262849f9cd5351a41f4a839d6524941580ff2ae10381ff20981297abb8a`、canonical input `ec399c55a061f9ec09b18a8bc682f38ebb77b6fcb054cc634c82eacb000dc0a5` 随本票接收；包含精确CJS FunctionBody、未注册ESM候选及Node opt-in Promise候选存储。旧MAIN输入与旧成绩保留历史范围。

## 适用主入口与已执行范围

`validation/validation.json`记录MAIN Ubuntu-22.04、Linux x86_64、4K、uid1000、主物理cache及实际常规文件stdio。十二条命令通过：普通dev.py preflight、context、files／path-url／process／events／Buffer生成检查、URL输入闭包、能力／类型一致性、七项capability合同、十六项input-lock合同及两项recipe-comparison合同。只在该进程传入core.autocrlf=input；647产品输入另以原始字节证明，不把sdk-build.json传给--recipe-receipt。受限WSL不可见发行版的失败原始stdio和返回码单独保留；获准用户上下文实际Ubuntu通过，不将受限观测解释为系统无WSL。

没有重建SDK、重复完整check或engine／loop／其他产品profile。当前1b已有SDK全目录Linux235通过、Windows234通过＋一个可选symlink权限blocked；完整本地527项／248条件skip与C bootstrap通过。当前12包外C为Linux33／Windows35，26包外C为6／14，另有公开CLI、真实ACL／sharing、mutation和raw NUL／emoji验证。既有目录包含实际1000 lifecycle；这些成绩保持原生产者，不称为MAIN重新执行。历史53cf的engine45／loop68也只保留自己的输入身份。ARM对象只证明编译／重打包，没有ARM执行。

旧7b source／recipe的CJS quota恢复与Unicode SDK literal失败及11,299封存文件继续保留；不改为当前1b成绩。其他历史失败、UNKNOWN对象／路径和受控探针保留自己的身份与限度。

## 接收边界与frontier

接收本票文件判型、完整URL身份、分层缓存、编译来源、预算／错误／能力和实际资源责任。Windows源打开错误先捕获Win32 provenance，再分别归一Node身份与保留native errno；OS ENOMEM是可恢复文件错误，真实allocator NULL仍fatal。owner GC重检保留live CJS／Buffer aliases；source actual handle不包含尚未打开的私有pending容量。managed CLOSED、owner handoff、实际executor exit／join及native quiescence保持独立；unknown close继续保留资源／BUSY，不签发清理成功。

01–12及26已接收各自声明范围，13–25未由此完成。新frontier为13／14／15／16／19，仅解锁不领取；其余状态沿原DAG。父M3、正式五原生宿主、实际64K、耐久、严格证据、旧M2欠项与发布仍未完成。未运行CI、push、PR、设置变更或任何工作树清理。
