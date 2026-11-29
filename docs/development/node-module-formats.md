# Node 文件格式与模块身份

Node 模式在真实 canonical 文件上选择格式：`.mjs` 为 ESM，`.cjs` 为 CJS，
`.js` 使用最近 package scope 的 own `type` 字段。无标记 `.js` 首先编译原始
FunctionBody；仅 typed syntax rejection 才检查不注册、不解析依赖、不执行的 ESM
语法候选。运行时抛错、分配失败和执行额度耗尽都不重选格式。五个 CJS 参数为真实
函数绑定，原始正文必须恰好结束；源码不拼接进字符串 wrapper。

present typeless package 中检测为 ESM 的 `.js` 在正文前发出一次
`MODULE_TYPELESS_PACKAGE_JSON` Warning；相同 package 的后续文件不重复，缺失配置和
`node_modules` 内文件不发出此警告。显式 commonjs `.js`／`.cjs` 的 ESM 语法在原
SyntaxError 前同步发出 uncoded Warning。监听器可观察 provisional CJS cache；加载失败
仍移除失败条目。同步监听器抛错替代该编译错误；typeless 异步加载的监听器抛错则结束
应用，子模块正文和后续 Promise jobs 不执行。警告沿用已有 listener／text／operation／
native 额度，确定性 admission 拒绝不执行模块正文，也不把可恢复额度错误升级为内存失败。

异常应用结束前，只完成已调用默认 printer 的有界 IO 操作；不交付其他事件、Promise jobs
或 JS completion。原生等待保留当前同步执行期限及 stop 检查。真实 IO 完成、owner 交接和
executor 实际 join 分别记录；buffer 按原 IO ledger 退役，其他持有的 native 工作仍阻止
quiescence／destroy。应用异常保持首因，打印时的真实 IO 错误保留在 cleanup 诊断。

`node_module_store` 将格式选择、不可变 package 配置和 captured URL 服务藏在一个
私有接口后。成功和缺失配置都保留到实例关闭，JSON 语法失败可修复后重试；继承的
`Object.prototype.type` 不参与配置读取。单配置 256 KiB、256 个已观察配置路径、
累计配置 2 MiB 与共享 native storage 16 MiB 同时生效。解析结果不通过淘汰改变。
这些配置路径额度与 resolver 的 1024 项／1 MiB 额度不同。package JSON 仅移除文件起始的单个UTF-8 BOM再解析；原始BOM字节仍计入单文件及累计配置额度，双BOM、内部BOM和无效JSON不被修复。

文件 ESM 使用 exact relative／absolute 请求与真实路径后的完整 file URL；非空 query
和 fragment 是独立 job 身份并各占模块额度。动态 import、TLA 及 `import.meta` 的
url/main/filename/dirname 使用同一 registry。parse／load 失败允许同 URL 修复；
已接受的 named link／evaluation 失败保持同一 job。执行失败不会通过读取用户错误
的 name/message 分类。默认未处理 rejection 仍报告，内部同步 runner Promise 的已消费
结果不会产生第二个无主 rejection。旧模式没有开启此 Node 策略。

ESM加载在realpath之后检查实际目标扩展；未知扩展以TypeError／ERR_UNKNOWN_FILE_EXTENSION拒绝，正文不执行。extensionless目标仍参与package type判型；CJS require对extensionless及未注册扩展使用语法判定fallback，不把ESM import的扩展拒绝规则施加到CJS请求。主文件先按实际目标和package scope选择启动路径，再执行相应格式规则。ESM把仅有起始点的basename视为extensionless；CJS入口／require的文件名.js/.mjs/.cjs后缀判型与其分开。非module scope的CLI主文件经CJS bootstrap语法检测成为ESM时，仅该实际主job接收typed来源，ESM目标扩展检查仍无条件执行；unknown后缀主文件也在正文前拒绝，extensionless主文件可继续正常加载。相对require的exact文件在canonicalization后判型；native addon、Wasm和TypeScript后缀保持ERR_QAPLET_UNSUPPORTED，在任何正文前拒绝。

Node JSON 通过 CJS `require` 或带 `with {type:'json'}` 的 ESM import 加载。ESM 每次请求均验证属性，命中已有 job 时也执行。ESM 仅导出 `default`，无后缀 URL 与已加载 CJS 缓存共享对象，query 和 fragment 使用独立 job。JSON 原始字节同时受单 JSON 1 MiB、单源码和源码缓存额度限制。解析后的对象由引擎持有，已读原始字节在解析后退役。Node 源码的 UTF-8 替换规则也用于 JSON，CJS 匹配固定原版去除一个文件起始 BOM，ESM 最多去除两个。规范化 URL 与 JSON 属性的候选引擎证据见[票 15](../../.scratch/qaplet-m3/issues/15-json-module-cache.md)。

Node Promise 在发布前把候选队列链接随自身存储计入 engine heap；拒绝、handled 移除和
barrier drain 不再申请 native 记录，也不使用隐藏的固定候选数额度。真实未处理的候选
按 FIFO 保留到 checkpoint，已处理的候选立即解除其 engine-owned root；GC 保留尚未
处理的原因，stop／close 在锁外仅释放引擎引用，不执行 JS。旧模式继续使用原 native
tracker。内部同步 module runner 的已消费结果同时从候选队列退役。

Node 源码使用 UTF-8 maximal-subpart replacement，与严格路径 UTF-8 分开；源码原始
字节仍占 source ledger。单源码 4 MiB、源码缓存 32 MiB、模块 256 及执行／引擎／native
额度共同约束。`qaplet_get_node_module_snapshot` 提供配置和 resolver 的公开 POD 当前量／峰值；
静态和实例 capabilities 及生成的 ImportMeta 类型来自同一 matrix。

私有 URL 服务边界执行实际 GC，退役其临时 encoder backing 的 storage metadata。
这不淘汰固定配置或模块 job；用户仍持有的 Buffer 不会因此消失。native 已满时，
可预检的 import 拒绝仍可由 await 捕获；相同的真实未处理拒绝仍使应用失败。

Windows libc 对实际 directory junction 返回 ENOLINK 时，私有 canonicalization 通过
metadata-only CreateFile 和 GetFinalPathNameByHandleW 查询目标。输入、转换临时存储和
native handle 受已有额度／stop admission 约束。CloseHandle 失败保留 unknown ownership
与 Win32 错误；CLOSED 不宣称实际句柄释放，quiesce 和 destroy 仍反映未退役责任。
公开 URL/file helper 对用户 URL 对象的语义 getter 行为保持原合同。

有一项明确的受控 profile 差异：应用把 `URL.prototype.href` 改为抛错 getter 后，
Qaplet 已捕获服务的内部 loader URL 仍可加载；固定 Node 24.21.0 在内部 URL.parse
读取该 getter 而失败。`12-owned-loader-url-hardening` 单独记录 Linux/Windows 范围，
不宣称此 case 的普通 Oracle parity；原来的双方执行报告和 Node 错误原件保留。

测试入口为 `scripts/node_format_acceptance.py`（相同 assertion-only 文件）、
`scripts/node_format_os_acceptance.py`（真实 OS alias／权限）及 sealed SDK 的
`scripts/sdk.py node-format-consume`（包外公开 C）。受控 allocator、FILE／Win32 close
和编译器探针分别留证。Windows 消费 Ubuntu 生成的相同 APE／SDK，不在 Windows 构建。
未运行的平台和文件 symlink privilege 保持未验证。Package search 见票 13，通用 CJS/ESM
interop 见票 14。JSON 主线通过 `tests/fixtures/node-oracle/json-suite.json` 及
`scripts/sdk.py node-format-consume` 的公开 C 用例验证。

`scripts/node_format_oracle_mutation.py` 从公开C消费者的实际源码取得相同driver与目标模块字节；显式公共环境桥接 `QAPLET_FORMAT_HOST` 选择原版Node的本地Host shim，原版三flags和四项环境清理保持不变，无自定义loader。成功／缺失配置固定、无效配置重试、CJS删除不清配置，以及parse／load修复和link／evaluation job固定分别实跑。repair driver的 `QAPLET_FORMAT_ORACLE=1` 只关闭产品独有的用户getter不读断言：原版Node读取所抛对象的name getter，Qaplet的安全typed诊断不读取；此受控差异不签发该getter case的parity，其余缓存和错误字段断言保持相同。

模块 source open、stat 和读取在后续操作前捕获对应 errno／Win32 值。真实 access denied 为 Node EPERM，sharing violation 为 EBUSY，两者都可能有 libc errno 13。ESM／CJS 与同步 FS 共用 Node errno 身份表。`synchronous_files.last_native_error` 继续记录独立的 shim errno，`last_raw_native_error` 同步记录捕获的 Win32 原值或实际观察到的 errno。读出短于原先文件长度或出现额外字节时以 `EIO`／`read` 拒绝。前序读取错误保留为 JS 原因，close 失败另进 cleanup 诊断并持续占用未知 handle。Package 元数据继续遵循配置错误身份，realpath 失败与 source open 分开。真实 Windows ACL 夹具和已恢复读取由公开 CLI 对照，受控读写顺序和 Win32 拒绝使用独立证据。

locked libc 的 realpath 输入／输出最多1023字节，调用方提供 PATH_MAX1024结果缓冲保持此合同，Windows junction／UNC 后备转换仍沿原路径预算。缓冲先按 Native 额度预检，再由原分配器取得；额度拒绝可恢复，实际 NULL 保留核心首因。OS 单独返回 ENOMEM 为可恢复文件错误，不据此认定分配失败。历史名 `12-c-allocation-realpath` 的新执行验证这一 OS 错误来源，旧成绩保持旧source身份。

13 的私有 package resolver 共享上述不可变配置所有者；成功与缺失配置不因 CJS 删除而改变，语法／OS读取失败不发布配置，语义 exports 错误保留已接受原始字节。条件对象依次检查 own key，区分 null、未匹配与无效目标的数组回退。目标与外部 imports 的 exact finalization、相对 require 的 .js/.json/.node 及目录搜索、bare legacy-main 回退分别处理。源码判型和 CJS／ESM job 所有者不被 resolver 合并。JSON 目标沿 canonical 文件加载，命中固定 ESM 解析结果时仍验证 import attributes。原生 addon 等 deferred 格式可以解析文件位置，加载在正文前明确拒绝。

`node:module.createRequire` 接受绝对本机文件名及真正 file URL 对象／字符串；目录尾分隔符创建 `noop.js` 合成 parent。公开 parent 文件名与私有规范 lookup base 分开保留。`require.resolve` 提供 `paths?: string[]`，`resolve.paths` 返回本地 node_modules 搜索路径或内建的 null；全局 NODE_PATH／home 搜索不在所声明子集中。固定 node/import/require/module-sync/default profile 不提供 node-addons、preserve-symlinks、自定义 conditions、loader hooks、隐式网络安装或原生 addon。输入类型与 getter 抛出值保留各自通道，不从任意错误属性推断核心失败。

固定 metadata 不能淘汰；已成功选择的CJS canonical resolver alias固定到close，独立于可变CJS对象／缓存项；未证明重算稳定的正alias不淘汰。配置256作用域／2MiB、单文件256KiB、resolver1024项／1MiB仍是16MiB Native总额的子额；临时目标遍历及外部重定向记录也实际计入 Native，JSON树／keys／合成parent等由真实engine堆计量。遍历使用迭代记录，无另设的64层resolver额度。关闭托管模块不会证明仍持有的工作执行者已退出；公开C负向用例在实际join前继续要求WAIT_TIMEOUT／BUSY。

13 的入口为 `node_package_acceptance.py`、`node_package_os_acceptance.py` 与 sealed SDK `node-package-consume`。CLI只断言公开结果，权限修复由受约束的外部观察者完成；配置读取失败在同一实例重试成功。原版Node变更测试使用完全相同driver字节及显式环境选择的本地Host shim。纯C消费者保存实际fixture写入历史并通过公开POD验证预算、保留、首因与退役；named calloc真实NULL故障与OS/额度窗口分开。开发red与旧供应成绩保持各自source/recipe范围，未执行的平台或缺少file-symlink权限不签发成功。

CJS logical caller-directory／request／固定选项组成无碰撞的长度帧key；已加载cache快径不重新stat已删除源码。legacy正解析保留已选canonical路径，exports/imports在执行cache删除后重新finalize，不能共用永久成功／失败结论。`node_package_cache_mutation.py`在CJS bootstrap完成后的同进程窗口验证这些层；Node bootstrap临时stat缓存的开发观察保留原窗口，不把该结果外推到后续checkpoint。

所有成功且已对外可见的CJS canonical／legacy别名独立于可变CJS对象持有到实例关闭；删除cache／children并GC不会使它可淘汰。此固定路径仍占resolver count/bytes和Native；满额拒绝新增别名，既有路径可复用，避免新增优先级文件改变已选路径。miss／普通失败不写成功alias；CJS source／cache对象仍独立按实际引用退休。`legacy-pressure-driver.mjs`以公开C有限resolver额度和真实写文件验证此边界，原版Node用同driver及仅completion Host桥接；原版无Qaplet有限额度，不签发quota parity。

ESM 的成功包选择另按调用者完整 URL／specifier／实例固定 import profile 保留，独立于 canonical URL job 与 CJS cache；各字段分开比较，合法路径标点不会碰撞。逻辑选择和 URL alias 都占 resolver count/bytes 及 Native，固定至 close；满额拒绝新选择仍允许原 namespace 复用。CJS source／cache 退役不释放此选择。相对／绝对 CJS lookup、legacy main 及 bare subpath 在任何文件／扩展／目录探测前先按本机路径词法归一化，再做 realpath；旧模式不改写为此 Node 搜索规则。目录默认入口按 `index.js`、`index.json`、`index.node` 顺序探测，显式文件和显式 main 保持精确匹配优先。`node_package_review_regression.py` 通过公开 CLI 与同字节 Oracle 验证这些入口、exports 完整 URL 身份和 CommonJS imports 转发的精确 URL 路径；sealed C 的 esm-selection／held／fault 分别验证有限预算、source 退役、OPEN／首因及实际执行者退出前的负向屏障。

包解析 runner 的 `--oracle` 使用主工作区 `.cache/node-oracle/v24.21.0/executables/TARGET/` 中的可执行文件。若使用另外保存的副本，通过 `--oracle-cache` 指定含固定归档的缓存。各 runner 核验锁、归档成员字节与实际 Node profile 后才启动 fixture，使用[共用 Oracle supervisor](node-oracle.md)限制时间与保留输出，并记录实际进程退出及继承 writer 的退役。
