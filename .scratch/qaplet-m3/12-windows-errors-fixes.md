# 12 第三轮 Windows 源错误与消费者登记修复

Status继续 ready-for-agent，Execution继续 in_progress；这是fresh实施交付，不是独立review接收。父规格／设计／ADR及accepted26原验收保持原范围。

## 固定产品与供应

从主集成 `cdba1bf335f79a0d27cbc68800bb4f8161326b24` 创建独立 `codex/qaplet-m3-12-windows-errors`，机械合入候选 `f5bbd07aaa97611b6c756febffbb907333466ebb`，保留两侧issue Comments及aggregate context union。

最终普通产品／fixture／recipe源码 `1b9d1dfdc3782585981750d4db18f6abe96db676`；Ubuntu22.04供应 `out/qaplet-m3/12-windows-errors-sdk-1b9d1df/`，实际主工作区物理缓存，独立固定提交快照，供应期间不编辑源。recipe `d161190474a330cf02379d878adf7ba77489c18b52c6515ac649e18e835d2e69`；SDK `2987cedd4f21abbcf0c4f9c45d5a8867386178b18a72ec7202257729906c65d4`；ZIP `dd8a9fc812c26c3d9c645eb8bf42588eb0acb61d4d667670ca08d94069abda9f`；CLI `7bf861f5cb1860a2205b693b74d43cca2790265fb1d812c8b5c371aff8e23649`；Host `a5077286899f636c53d5c91ebf02fc462ab4239d304ce9cf0919e5e0dac54abd`；v3输入 `ec399c55a061f9ec09b18a8bc682f38ebb77b6fcb054cc634c82eacb000dc0a5`。引擎／patchset／输入锁未改。

根独立原件核对 `out/qaplet-m3/12-root-supplier-1b9d1df.json`：647 recipe Git／frozen／own raw、1189 snapshot、501 distribution、472 SDK及500 ZIP成员通过。25个继承CRLF路径仅在 `raw.replace(CRLF,LF)==Git==frozen==recipe` 时规范本worktree；原字节与摘要先留在 `12-root-raw-eol-7b5150d*`，桥接为 `12-windows-errors-normalization.json`。Git暂存刷新没有产生语义diff。

## 实现与因果

实际 module source open 在失败OS调用当下、任何计量／free／fdopen前保存 errno 和 Win32值；调用前清理stale last-error，仅失败结果使用捕获值。真实ReadData拒绝 errno13/raw5 映射 Node EPERM/-4048；共享冲突同errno13/raw32映射 EBUSY/-4082，不能用 errno13 统一推断。ESM、CJS及package opener共用捕获；ESM/CJS Node身份表与accepted26同步FS共用。package错误仍保持Oracle ERR_INVALID_PACKAGE_CONFIG而不补造OS字段；Native历史独立保留真实errno，不把OS拒绝变成core首因。

真实Win32探索为 `out/qaplet-m3/12-windows-error-native-exploration/index.json`（sealed，root核对 `12-windows-native-root-verification.json`）；它证明失败点来源及locked libc反汇编合同，不是产品公开验收。其外部推论说明没有作为共同审查原文。

locked libc realpath原本最多1023字节＋NUL，NULL输出分支最后malloc；改由已计费Native PATH_MAX1024调用方缓冲承接同一结果，不改变Windows junction／UNC后备路径。Native不足时沿既有CJS语义在owner无mutex处GC后单次重检；额度仍可恢复RangeError/ERR_QAPLET_LIMIT，真正calloc/malloc NULL仍sticky MEMORY_LIMIT。OS realpath单独返回ENOMEM为可捕获／可重试的Error，不再仅凭errno判分配失败。既有case ID `12-c-allocation-realpath`保留，但新执行与stdout明确是受控OS ENOMEM恢复；不重新解释旧成绩。

SDK的16个consumer descriptor提供module、fixture arguments和output policy，parser／专门dispatcher／输出guard／最终dispatch从同一登记取得；19个operation顺序、case IDs、artifact名、编译输入／flags／fixture参数保持。`12-windows-errors-final-routing-static.json`只证明静态顺序与13个专门run_supplied参数形状；当前实际专门route为formats/files，不把其余专门consumer写成新运行。

## 当前实际验证

所有新报告前缀 `out/qaplet-m3/12-windows-errors-final-*`，外部drivers为 `12-windows-errors-final-drivers/`；消费脚本／SDK／缓存均按实际绝对来源绑定。Windows消费Ubuntu同字节，不在Windows编译。原版Node24.21.0固定三flags；公开对照清除并记录四项NODE环境变量，父进程sentinel实际覆盖。公开JS仅CLI assertion-only；包外C只使用sealed package公开头／archive，无私有字段、分配ordinal或全文消息断言。

| 当前范围 | Linux x64 | Windows x64 |
| --- | --- | --- |
| 12普通格式／deferred拒绝／owned-loader受控差异 | 41／6／1通过 | 41／6／1通过 |
| 12真实OS alias／权限 | 8通过 | 7通过（ACL ESM/CJS/package、两种恢复及junction） |
| 先前独立Spec原夹具 | 11通过 | 11通过 |
| 12包外C | 33通过 | 35通过（新增named Win32 5／32／8） |
| 26普通CLI | 15通过（14＋单独filemap） | 17通过 |
| 26独立product-only隔离／扩展 | 2通过 | 2通过 |
| 26包外C | 6通过 | 14通过 |
| SDK既有全目录 | 235通过 | 234通过＋1 optional symlink privilege blocked |

两宿主raw CLI NUL／emoji实际stdout均 `6100f09f98800a`。真实Windows sharing另外4个原版／产品进程断言EBUSY字段及native handle实际关闭后的恢复，全通过；ACL均finally恢复并实际reread。真实Linux EACCES/-13与Windows realpath controlled named fixture分开，不用junction名称冒充真实OS故障。

`final-c-linux/consumer-chains.json`四链与 `final-files-c-linux/consumer-chains.json`两链保留当次编译产生的12个实际x86_64／aarch64对象：源码／头／archive→各单独compile对象→特定link→repack→同字节实际执行。ARM对象仅编译／重打包，没有ARM运行。`final-files-c-windows-14/report.json`是完整14项Windows C，aux `final-files-c-windows/report.json`另有6项route执行，不重复汇总。mutation实际Node／public C相同driver与变更后目标字节的4行校验通过，见 `final-mutation-byte-audit-final/report.json`。

最终本地 `check --native-fs` 527 tests、248原条件skip及C bootstrap通过；原路径保留在本worktree out，逐字transport及映射在 `12-windows-errors-final-check-transport*`。全目录因dispatcher变更运行，包含原目录实际1000 lifecycle；不外推正式耐久、全engine／loop或未跑平台。

## 保留的失败与分层索引

真实ACL／sharing旧产品44c红色保留在 `12-windows-errors-red-os-final/` 与 `12-windows-errors-red-sharing/`。初始7b普通供应及其全部原件封存在 `12-windows-errors-interim-7b-index.json`，SHA `70657754d674f487c71364b416ba9f414e3d3c172dc7b836e825cd0a546e9935`，11299文件：原full catalog两宿主Native预算恢复失败，以及实施者默认GBK读取SDK脚本导致两处catalog Unicode字面量被误写，均保持7b source身份。1b以明确UTF8从原Git恢复两行，并修复GC重检；新供应全目录转绿。没有修改fixture或foundation NUL／编码算法来掩盖失败。

初始MAINout check路径guard、interim Windowsfiles driver host/fixture错误及其程序preimage、最终Linuxfilemap手工相对loader在/tmp cwd找不到的routing失败均保留；成功绝对路径重跑在 `final-files-filemap-linux-absolute/`。相对loader失败发生于Popen前，无产品child成绩；观察文件明确区分工具返回与实际raw child stdio。

新分层索引为 `out/qaplet-m3/12-windows-errors-final-evidence/evidence-index.json`，逐项固定当前1b资料，指向sealed7b及旧combined父索引而不递归改写／复制旧成绩。历史9394／fb6／44c源、SDK、packet、report、对象缺失与UNKNOWN原因均保持身份；本轮不重建旧tmp对象并声称原对象SHA。

Managed CLOSED、owner handoff、实际executor exit/join与native quiescence分别判定；unknown close仍cleanup false／BUSY并保留资源。Windows可选文件symlink、macOS／ARM64／实际64K、正式M3总门禁／耐久仍未签发。未触发CI、push、PR或全局设置。下一步由root独立核对新层索引／供应／consumer链，固定最终文档HEAD，生成完整新鲜Standards／Spec材料；12尚未接收。
