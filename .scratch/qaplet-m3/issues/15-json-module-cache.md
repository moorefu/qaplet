# 15: JSON 模块与缓存桥接

**What to build:** CJS/ESM JSON、类型属性/default、解码及无后缀缓存桥接可用；后缀身份和单 JSON 限额正确。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q10、Q33、Q34
**User stories:** US-028
**Contract coverage:** B08、B09、B22
**Acceptance coverage:** AC-M3-02、GX-05

## Acceptance criteria

- [x] CJS require JSON与ESM带with type=json均可用，ESM仅default；缺失/错误属性、非法JSON和文件解码逐case对照Oracle。
- [x] 无query/hash的同文件URL按Oracle桥接CJS缓存，分别覆盖两端先加载、修改/删除cache及对象身份；带后缀URL独立并占相应模块额。
- [x] 单JSON1MiB、单源码/缓存/模块及所属JS/native总额同时约束；预检超限、实际分配失败与解码失败不混同。
- [x] 普通失败与ESMjob固定失败按层分类，不把JSON失败一概永久负缓存，不因CJS删除回滚副作用/ESM图。
- [x] 旧M1源码入口/URL限制不改变；导出、类型、错误通道及精确已知差异可由CLI/包外C和Oracle复验。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

原版参考索引SHA256：`666b85aa45b8339a6a5c84b653d382f8dca07601671e649bfd8576a45793e281`；root复核SHA256：`294d7e60dbfe9ba17d91a58a9540482ece1b24afcb47e863b2577b3753ba8361`。

2026-11-18：仍not_started，等待12。有限固定原版参考见 `out/qaplet-m3/15-json-exploration/index.json`，外部报告为 `qaplet-m3-15-json-cache-exploration.md`；root独立复核见 `out/qaplet-m3/15-root-verification.json`。Linux/Windows各23个有效原版进程、各112行语义观察相同；548份原件／外部报告／原版输入身份及12份f328553源码blob复核通过，全部进程实际回收、无timeout。实测覆盖双向无后缀JSON缓存桥、cache替换／删除时序、query/hash隔离、属性/default、分层失败修复及双BOM解码差异。parse／未解析缺文件可修复重试，named-export实例化／求值失败保留，与12已有参考一致；不能笼统套用固定失败。初轮helper语法错误原件保留并排除，不构成产品验收；公开C、产品限额／实际分配失败／退役及新增平台保持not_run，不改变依赖或父规格。

2026-11-27：12 本地验收后领取。首个公开 CLI 用例 `15-cjs-require-json` 从相对路径读取 JSON 并断言导出值。两个 fixture 的 SHA256 与主工作区 `out/qaplet-m3/15-baseline-json-red-4ca040a/report.json` 逐项一致；该 Windows 原件中固定 Node 退出 0，旧供应 CLI 退出 1（UNSUPPORTED）。工作树复跑中固定 Node 退出 0，旧 CLI 超时并已回收，保留在工作树 `out/qaplet-m3/15-cjs-json-red/report-baseline.json`；该复跑不用于确认语义失败。当前仅冻结首个测试，等待 Ubuntu 新供应件验证实现。

2026-11-27：CJS-only 首个可供应源码为 `54d6a7ff9293fb55119c2a56eb9701877f81b567`。随后加入 canonical URL 上的 ESM 属性验证、独立后缀 job、默认导出及无后缀缓存桥。`tests/fixtures/node-oracle/json-suite.json` 的五项固定 Windows Oracle 执行均退出 0、空 stdout/stderr、实际回收，原件位于本工作树 `out/qaplet-m3/15-cjs-json-red/esm-oracle-only.json`（SHA256 `86fb28188616bf64636b8869d933fbd8e3156d9d357c83bbacb1a655e98d487b`）。本轮未运行 Qaplet 候选件。

QuickJS 候选从已验证的同一 Bellard commit 本地镜像重放全部九项补丁，仅 `quickjs.c`、`quickjs.h` 与已批准引擎有字节差异。工作树 `out/qaplet-m3/15-json-engine-candidate-v2/report.json`（SHA256 `0c4084b77dcc2b95f7bd3e182a58099cab5b2be783bd4472f65903bdcf32beb5`）保存原始命令。其 `workspace/` 内的两份组件文件 `third_party/quickjs/{source.lock.json,patches.json}` 与 v3 `toolchains/m3-15-json-attributes-candidate.lock.json`（SHA256 `1faa9b53e505c76e5f542be313c09bd1aa3b95d50f29d1bde365ccfd7ffc19b2`）配合原缓存，v3 状态为 `selected_pending_validation`。原 pinned 文件与缓存仍通过验证。

恢复时在 Ubuntu 的独立候选 checkout 从冻结源码出发，复制上述组件文件到同路径，将候选 v3 字节放到该 checkout 的 `toolchains/qaplet.lock.json` 并提交候选组合。用 `python3 -B scripts/quickjs_source.py verify --controlled-probe --cache "$cache/quickjs" --report "$out/engine.json"` 核对引擎，再执行 `python3 -B scripts/sdk.py build --controlled-probe --source-cache "$cache/quickjs" --toolchain-cache "$cache/toolchains/cosmocc" --helper-source-cache "$cache/sources/ape-loader" --build-dir "$cache/build/sdk" --output-dir "$out/artifacts" --report "$out/sdk-build.json"`。`$cache` 为主工作区 `.cache`，`$out` 为新的报告目录。公开 CLI 消费重用 `scripts/node_oracle.py run --controlled-probe --suite tests/fixtures/node-oracle/json-suite.json --cache "$cache/node-oracle/v24.21.0" --target linux-x64 --product-command '["/absolute/output/artifacts/qaplet.com","run","--compat=node","{fixture}"]' --product-inputs /absolute/output/sdk-build.json --report /absolute/output/json-linux.json`；Windows 更换本机目标与命令路径，环境独立留证。公开 C 的低限额、实际 allocator 与 close/stop 失败、完整解码及修复分层差分、历史模式回归、与 13/14 合成核对、候选引擎验证/晋级均待执行。

2026-11-27：主工作区 `out/qaplet-m3/15-cjs-replay-54d6a7f-{linux,windows}/report.json` 保留 pinned CJS-only 的单项原件。独立受控供应 `05af5f991a6fc39b3fddc6a01102039af587dd01` 在既有引擎探针工作树，`sdk-build.json` SHA256 `55f0cc4f3de99c5e357ff512fdd1f8898747bdf48b7040935e734d1f8c33871a`，SDK ZIP SHA256 `e5dbcaa2b5fa888fddf74bebd84cb0cd42251006e57ff00222f6bad53ab3a65b`。相同 CLI 字节对照固定 Node 扩展至 Linux／Windows 各八项，全部匹配并回收。工作树原件 `out/qaplet-m3/15-repair-replay-05af5f9-linux-x64/report.json` SHA256 `a1c4db8b5000181811f308396089338e68f84911bd18a84779a4775179c9b06a`；`out/qaplet-m3/15-repair-replay-05af5f9-win-x64/report.json` SHA256 `93eab781c935848d926dac0900faa93fc17474ee817b7f1f5ddc244a33e9747f`。新增坏 UTF-8/BOM/标量、同步及 Promise 修复、固定 link/eval 拒绝和 ESM 前的 CJS cache 修改用例。

包外 C 消费者 `tests/native/sdk_node_json.c` SHA256 `8f7e36efd85d8190a4ea573b8a1ee09618ae826e09da81babd63eb39e5e45ab7`，Ubuntu 在 `/tmp` 仅铺开供应 ZIP 的公开头及两个已核 SHA 的静态库后编译。首次链接缺少 ARM64 companion，原件保留，补全同一 ZIP 的成员后同一 APE SHA256 `587fada336ccabda7d7fc1428f04b2853e5db445e2181994ad52d67fd2148a5a`；Ubuntu 与普通 Windows 各十项通过、实际回收。工作树 `out/qaplet-m3/15-public-c-05af5f9-v2/{linux,windows}/report.json` 分别 SHA256 `fbd3075e043252a63b86d689b0fd903e3ab774a61723b2d4505ca358c7808c65`、`db33c0eca850baceaa4107fa3f3a65b22d5a433eb96ce8bfedadd7cabc66d094e`。普通项覆盖默认／可配置 JSON 单字节限额、单源码／缓存／模块数／native handle 拒绝与恢复、M1 源码和 URL 限制。受控项覆盖真实 allocation refusal、已预留读取中的 stop、未知 close 的物理占有与 SDK 退役区别。正式供应的 `node-format-consume` 已接入同一源码与十项，待新 SDK 装包执行。合入已验收 `a4ba936` 后的精确新 recipe、独立 JS heap/native bytes 额度、13/14 组合及引擎晋级仍待后续供应和验证，能力索引保持 experimental。

Windows Git 的保留文件名 `nul.json` 改用 `embedded-nul.json`，原始字节不变。相同受控 CLI 再通过两端各八项。工作树 `out/qaplet-m3/15-final-cli-replay-05af5f9-{linux-x64,win-x64}/report.json` 分别 SHA256 `69659a67cb0ca5a31a9d467e46391446a2dbbbb50b781a9ff50f5bfb14c6f549`、`4f661eb65622688ae105ad7e3882bedac8bfc96529d535b45ff46a794620fc3d`。能力生成器 `--check` 与九项能力合同测试通过。

2026-11-27，封存 05af5f9 的包外 C 增至双端各十二项。1 MiB 的合法 JSON 达到单 JSON 上限且低于单源码及缓存额度，所测可用 JS heap 较低，真实内存拒绝保持 `QAPLET_MEMORY_LIMIT` 首因，未执行后续 JS；close 后同限额的新实例成功加载小 JSON。已持有 `Buffer` 使 native storage 达到上限时，JSON import 以可捕获 `RangeError`／`ERR_QAPLET_LIMIT` 拒绝；释放 backing 后同 URL 成功，已有 job 身份稳定。首次 heap fixture 的 256 KiB 低于实测剩余 550,361 字节，未建立原计划的压力前提，原件保留。最初 Ubuntu 链接误用原始 APE 工具树并受 WSLInterop 路由影响；复用供应实际记录的已验证 native compiler view 后通过，无全局设置改动。

同一包外 APE SHA256 `d9daff1adf0b6cf9af6a24fc63bcf920a2cdecf24988e6f31707d0c66f83e25e`。工作树 `out/qaplet-m3/15-public-c-05af5f9-v6/{linux,windows}/report.json` 分别 SHA256 `c924041401552a3ee5da1a01a1de3b17f2b969eb0a83c2a43500864ad6042dbf`、`4f53337ac2e72d7f4c10ffb3175536906c3822a83f7de7d5cf1809e2350e0651`，全部退出与回收。另以同一封存库运行既有 Node-format 包外 C（Ubuntu 25、Windows 22），三项引擎探针也各通过，包括新增 warm JSON cache 属性校验和恢复旧 loader API。三项 POSIX warning-drain fixture 仅在 Ubuntu 执行。工作树 `out/qaplet-m3/15-format-engine-05af5f9/{linux,windows}/report.json` 分别 SHA256 `bd52cf035c083ead818602959b828d881fc53235157f524a74a9acb607e62683`、`8965c7ab8e6504fff965bc5af95d87cf908960c28b92eeeab1f1e45aab61996e`。M1 正向源码与旧 JSON／URL 限制随十二项 C 回归已双端执行。

既有 Node-format CLI 固定 Node 对照各 41 项，加产品尚未提供格式各五项，均用 05af5f9 同一 APE 通过。原件在工作树 `out/qaplet-m3/15-format-cli-05af5f9/{linux-x64,win-x64}-{ordinary,deferred}/report.json`。该批仍是选定引擎的受控输入证据。当前等待基于最新已接受集成 head 的新供应并确认正式锁，再通过正式产物复验本票；本票直接前置为已验收的 12，13／14 的后续接受作为集成回归，独立于本票验收。

2026-11-27，新建独立 Ubuntu 探针工作树 `codex/qaplet-m3-15-engine-probe-v2`，来源为 `16c770a488d2c00e8bbe5b3a20ab89b0dc2da39e`（包含已接受的 `a4ba9369d5b472fa582c8489ca357ec82bb7d92b`）。三个选定引擎输入与 05af5f9 逐字节一致，离线 `resolve` 与 source `verify` 通过。冻结受控源码为 `551276f284743af91a24c6cd39e6493dbd6f76d9`；供应入口在本票工作树 `out/qaplet-m3/15-probe-v2-workflow/supply.sh`，SHA256 `8430347664ef82b9bff1f298e659686fb8a961e2cd6695940035eba1fbab6749`，核实当前接受提交、候选提交、工作树 clean 与报告路径未占用后执行。该 Ubuntu 供应完成且退出，记录 111 条命令。探针 `out/qaplet-m3/15-json-sdk-probe-551276f/sdk-build.json` SHA256 `22a15447e0783bfd4e2f593af88da56cae2b186d2fbb5194d9265f5690c842a0`，SDK recipe `b8bb13d28e73732343413249c490f8347488dbaae03ead1a05c756bfb75b9ab4`，SDK ZIP `52171786f0cfb0fc0cf2271ba249141f6ddd5446349df0e5ea6aba8383bc7ccf`，CLI APE `1d2d0f6be693b0a85db9fb39f4b211c94d3d93f1adafe19f3e634e80dbad4d01`。原 05af5f9 探针和集成 checkout 保持原提交。

与此供应配对的固定 Node CLI 在 Ubuntu 和 Windows 各八项匹配，全部回收。工作树 `out/qaplet-m3/15-json-cli-551276f/json-{linux-x64,win-x64}.json`，SHA256 分别 `756f36d9f334322a6f8e3c4cbe933f6c02961785e121f37ba9183ac141018887`、`66e4c124c34dcedc346902b0c24019a5a08c9130ce99b60835cb05682338376b`。双端实际 `capabilities --json` 的 JSON 模块条目同候选 matrix 一致，`out/qaplet-m3/15-json-capability-551276f/report.json` SHA256 `032c42909dd7a381cb780d50504a5cc7308de638537afbc7f9988a2b3a6a7dcc`。这些记录对应选定引擎的受控供应。

551276f 的 Ubuntu `node-format-consume` 实际拆包、验成员并在包外编译，45 项全部通过，含 JSON 12 项、旧格式和适用独立故障。探针 `out/qaplet-m3/15-json-format-consume-551276f/report.json` SHA256 `c7d01c8b6750270e6c96e49bd5419e960c3c135ae3c2548b2a61e3878c9b1989`。JSON C APE SHA256 `141c2e6bb0eb6a2111cfc5309689dc1673ed8cf8de894ebc629aec7c46e8479e`，format C APE SHA256 `9cd0ac02aba0e54846e6c84873be433a3d87e3ab166cc80b646695c31d10a2a1`。普通 Windows 消费同一对 APE，JSON 12 项加 format 22 项全部通过并回收，工作树 `out/qaplet-m3/15-json-sdk-windows-551276f/report.json` SHA256 `293305c5ab75b289ed9830cf33cf6e0a4660d2eb0e8a254857e3c17fff51b038`。12 的 Windows 专属 junction 故障测试仍沿用票 12 独立证据。

在 551276f 的精确 SDK ZIP 上重新拆包编译三项引擎探针，使用经锁清单复核的引擎头。QuickJS 属性回调、旧 loader 注册、NUL module-name 边界和原编译/失败策略均通过，Ubuntu 和 Windows 各三项执行并回收。工作树 `out/qaplet-m3/15-engine-551276f/{linux,windows}/report.json` SHA256 分别 `3c519d5d43c618a11b1386f7cac462adf366c3c6ccd30007cbb27a9ec5ae55dd`、`500e237ca393d4f887c59c745d1fa4a81d43deefb6a3ca8cb18641058edc9d7c`。实际工具链原 ZIP `f2f984d3a9790674fc0da11c1c00a32d4fe3f8dafde99af74b0c6dc24a2a16cf`、native helper set `356c58a98fd84d8cabd55006bbb6027cf617121bfe49c7abef44d82e467f209b`，供应前后已验。

仅在票 15 实施分支晋级。旧 canonical v3 lock、source lock 与补丁清单逐字节归档到各自 history，原 selected 原件保留为 `toolchains/m3-15-json-attributes-candidate.lock.json`（SHA256 `1faa9b53e505c76e5f542be313c09bd1aa3b95d50f29d1bde365ccfd7ffc19b2`）。选定 source/patches 清单复制自 551276f，canonical 相对已验 selected 仅将状态改为 `pinned`，SHA256 `cf67cb95ca00ed9d669436b115d9322b0004b4b99bc2bfc607dc532dfbb67314`，input ID 同为 `62964e93108a6c231a76eed71f42e00e778c32a846ad3e3c095542dabec82e39`。原始 Bellard Git 输入、前八项补丁及工具链等非引擎绑定逐项复核；新 patchset `c49ad44a9654531134de98ee15d7a45494caa03345078309c65c03c4e778ae0c`，patched source `960ea746e0d62fa1f163385e3575754fef6a00dd809717773c98bfab891fd555`。普通 `resolve`、`audit` 和 source verify 通过，普通入口仍拒绝 selected。原件在工作树 `out/qaplet-m3/15-pinned-input/`。等待最新已验收集成合成及新普通供应；受控成绩保留原范围，未运行的正式目标保持未验收。

随后合成已接受的 17 `a2afc4cb96260e5b3760a22163bd0daabcae210a`。冻结干净源码为 `75e066d5a92647358916bd32f25c4c09d8e160b5`，仅需从合并 matrix 重新生成两个冲突头文件，生成核验、十项能力合同与 pinned `audit` 均通过。第一次标准 wrapper 因输出必须位于其 `--repo` 自身 `out/` 拒绝，未编译，原始输出保存在 `out/qaplet-m3/15-probe-v2-workflow/initial-ordinary-wrapper.stdout`。同一提交在新的 Ubuntu detached checkout 用 `supply-pinned-v2.sh` 调用标准 `dev.py build-sdk --source-ref`，实际快照、验证和编译通过并退出。其 `out/qaplet-m3/15-ordinary-sdk-75e066d/` 中 `workflow.json` SHA256 `96c61f520ba9845f2e2564f565f543950e73e6607ca03272e4f4ed705de58ec8`、`source-snapshot.json` `8d0755a2fb7238bf90b93970fb51b66d1802a6d9c31ad273af28055c36f8a011`、`sdk-build.json` `27f5ce718e9758111b1386b9c107d3ace485a9d44be9cf9b374e98ae1789e5f7`。112 条实际 SDK 命令；recipe `e3504c1908e2c72773840057bffe094aa4162bc925dd958d6114dcc40eaf97d2`、SDK ZIP `49e4cf1edfed22947890eca24332bcfd19d875a39e1b3d73f686526cd095cc1f`，同字节 CLI APE `5a3edee850c4b38068f1552daeb4b9f680b2bd6e5ad046898c4b7690eab336c5`。

75e066d 普通 CLI 在 Ubuntu 与 Windows 重放同一个 APE，JSON 各八项、原 Node-format 对照各 41 项及产品 deferred 拒绝各五项均通过。独立复核每个 JSON fixture 与数据输入 SHA256 均逐项匹配冻结 source inventory，两端产品／Oracle 全部完成及回收。工作树 `out/qaplet-m3/15-ordinary-cli-75e066d/json-{linux-x64,win-x64}.json` SHA256 分别 `88277c883965f8275aef3324f88b9b16a9fc17b3e28fd5d67fb5d22e0cdd92ca`、`a33bb9e72c674c5df44a933382bdc19067148b89d602330596af19e554b0494e`；同目录 `format-{linux-x64,win-x64}/report.json` SHA256 分别 `1ad8ac828972a2a48df0d18ff741c9b20546eacc829fd2b0ed344364e770f5e1`、`43740c41e15eead0d9848da7cce642c2277f61a05bf81a06a189773c995c505d`，`deferred-{linux-x64,win-x64}/report.json` 分别 `53a4f2bd45303be271cdb1e170f2e5374fb843ad210bfb7faf707ac7e621fdcb`、`fd1cdb310b73c4f079a8111d663db68a52954dfa81edd18cdc79fbae80236b9f`。

普通 pinned SDK 的 Ubuntu `node-format-consume` 45 项全部通过，含 JSON 12 项和独立 warning-drain。报告 `out/qaplet-m3/15-ordinary-format-consume-75e066d/report.json` SHA256 `524adea34ed9e53b2d8ea3e5b10beafad384d05468e23d0b24b72337aa0ec00c`，99 条命令。包外 C 输入与冻结源码及 SDK ZIP 各自核 SHA256，`host-node-json.c` 为 `4c3f0289d3da94d8bb8e2712d9651cf3afe4f51293a47749fe2529d74252d6e9`，`host-node-format.c` 为 `7514d1a64d96eabef0a3fce20df52c82ca4887627b96910065e9eda82ce8dd2d`，`qaplet.h` 为 `4c5ad248549fb69e3ae0f7ad72772134a1c1aeb4b6833d4ea8391df5b449eb82`。Ubuntu 编译的 JSON C APE `a7cc9d07e5f55eeb0cb2c37a20048db0add0c3291cdb4f303006a50b5bdfc082`、format C APE `42a438786652762c7da99b9b6f578c17d76f6bc8cc72c4fb17358464abe58e66` 逐字节供 Windows 消费。Windows JSON 12 项和 format 22 项全部通过、回收，`out/qaplet-m3/15-ordinary-sdk-windows-75e066d/report.json` SHA256 `878bcd5befa4b293abf3429941f2fcc32b0d06aa3d47c68f3de31c134b3a4f4a`。旧 M1 正向和原 JSON／URL 限制随公开 C 在两端实跑。该普通证据覆盖 Linux/Windows x64；其它正式目标和 64 KiB 继续在父门禁处理。本票等待独立审查与接收。

2026-11-27：`ff7c129` 独立审查后，用原 75e066d 普通产物重放新增测试。Windows 新增 deferred 属性用例失败，旧五项通过。工作树 `out/qaplet-m3/15-review-red-formats-75e066d/report.json` SHA256 `302a746922260cbab3e5528e2206fca99cf5b74dacdcaa143c5a56e459064a5d`。固定 Node 与原 Qaplet 的三种实际格式结果另保留在主工作区 `out/qaplet-m3/reviews/15-ff7c129/direct-format-order-windows/report.json`，SHA256 `4bd9309de0bdb2d8bb1cf9530fa11e8af972b6230ad9ccb3ed5c81753af41637`。修复按 canonical 格式优先拒绝本项目 deferred 文件，然后验证适用格式的属性。

同一新版包外 C APE 链接原 75e066d SDK，在 Ubuntu 与普通 Windows 各执行并回收十三个受控模式。两个平台的 CJS STOP 都先暴露 raw source 未退役；ESM 两种 STOP 和三种 allocation refusal 已通过。CJS 读与 close 联合注入得 `EIO/open`，ESM bridge 读、stream、短读仍落入不含实际字段的 `TypeError`。原件 `out/qaplet-m3/15-review-red-c-final-75e066d/{linux,windows}/report.json` 分别 SHA256 `e45855137d86a02d93126f5d4108a351b7f9a5b2c30386cf257a9fc6e5536402`、`eed17cf248345da10f729c731aee567d4a470d2706ec5e50115606a1de800dbf`。短读用受控时序使真实文件变短并调用实际读取；分开验证注入的读 errno、次级 close 历史与实际物理占有。纯 JS 的 3 MiB typed array 以公开 engine bytes 留下续接证据。CJS 发布前检查 STOP 并退役原件；共同的读取接缝保留原操作、错误域及路径，独立记录 close 清理历史。

修复源码、包外 C fixture 在 Ubuntu 已分别编译 x86_64/AArch64 对象，`out/qaplet-m3/15-review-object-check-final/report.json` SHA256 `23e2a9e99873531f16ad6c6e89275693f69601a224147fc987a48969875c7519`。本批仅确认旧产物红本与修复源可编译，新普通 SDK/CLI 的动态复验待供应。引擎、输入锁及原 75e066d/551276f 证据保持原范围。

修复提交 `6179ce947d54feac005b32b52d646bbeed3f298d` 上合成已验收票 13 `d19d581a3c74d874d71a485f95fa7069a235caf9`。保留 ESM 的 package specifier 固定选择和 URL alias，两者命中时均重新判定 import 属性；新增 `15-json-package-import` 公开用例，验证 cold/warm 缺属性、合法属性、相对 URL 和 CJS 缓存对象身份。原 13 以 JSON 代表 deferred 的公开 C 用例改用 native addon 文件，继续验证解析与拒绝执行边界。

首次普通合成供应 `b411fb3` 在 Ubuntu 已实际退出。首个编译 `runtime.c` 发现共用的私有模块头间接引入需要 Cosmopolitan 特性的错误身份实现；将 source error 的结构和声明保留在模块头，平台实现只供调用它的源文件。失败原件位于独立 b411fb3 checkout `out/qaplet-m3/15-ordinary-sdk-b411fb3/sdk-build.json`，SHA256 `cf440be66bbcd78cd50cc1168f851ab5acbfed5ffb487168628cd7ff1686aebf`。定向对象编译另发现并纠正 CJS 合成时多余的结束括号。

修复后 `runtime.c`、CJS／ESM 加载器、模块存储、package resolver、同步文件和两份包外 C 共八份源码分别编译双目标对象通过。工作树 `out/qaplet-m3/15-review-composed-object-check-final/report.json` SHA256 `68e1065fc4c9fed4abb54c87ac7c5d9e8e2af89fe7207d2be4bf45604f6b3081`。

复验绑定干净源码 `86db599acf78291ebd7a0fabd45118307e5f33ea`。Ubuntu 独立 checkout `qaplet-m3-15-ordinary-86db599` 用已有 `supply-pinned-v2.sh` 完成普通 `dev.py build-sdk --source-ref`，113 条 SDK 命令。该 checkout 的 `out/qaplet-m3/15-ordinary-sdk-86db599/` 中 `workflow.json` SHA256 `93abcfd7b7569c28f2b8593ea951354960e27f501da5da56282989f7dd059a2e`、`sdk-build.json` `4e263a650475a913134254daa541ea9f057379d39b3d290a0651929183312326`，recipe `06725e62f7f998e52eb0e6cc7e2bb2a08a072f728698b4f11426c26ea8fac6e2`、ZIP `856ab004b4c8c3806fc021a5f7e8b1bb653a8e6f117bc089a2ec956d0619ca9d`、CLI APE `7ebad84c5bffd4483978f5cf6fc69f6e75cae43a61c59d33da3923820a3548e9`。

同一 CLI 在 Ubuntu／普通 Windows 各对照固定 Node 九项 JSON（含 package alias）、41 项既有格式，同时各通过六项本项目 deferred 拒绝。真实 OS 文件权限和 alias 在 Ubuntu 八项、Windows 七项实际通过，Windows 四项文件 symlink 受实际权限限制保持未执行。票 13 的十项普通 package 对照、28／24 项适用复核（Windows 两项 POSIX 专属跳过）和 cache mutation 双端通过。Windows 首次并行 cache collector 在已回收的产品进程之后读取 `done` 遇到共享拒绝，原 fixture 与 stdout/stderr 保留；同一产品／Oracle 和 driver 在新目录独立复跑通过。全部报告在本票工作树 `out/qaplet-m3/15-ordinary-cli-86db599/`。

Ubuntu 以公开 ZIP 编译并运行 55 项 format/JSON 和 21 项 package C，报告 SHA256 `745c0cec74bb63e61c8e96c82483bd7e86555f6b702c587bedfd99c41cbc3210`、`be190868e7506c1aaac724e4e99c2c6a9281da59541eaac6e062f8f5606d260e`。同字节 Windows 通过 65 项（JSON 22、格式 22、package 21），`out/qaplet-m3/15-ordinary-sdk-windows-86db599-confirmed/report.json` SHA256 `af8d3cfa9605b2789c7ea1cc7db48b5acc85be7d80d40092b27c55a0b2774fbc`；首次 collector 的 JSON 文本比较误用小写，实际均退出 0，原件仍保留。CJS STOP、带后缀及无后缀 ESM STOP 均未执行续接且读取资源退役。真实短读、受控 stream 拒绝可恢复。受控 read/close 组合保持读取首因与独立的未知 close 历史和物理责任。

工作树 `out/qaplet-m3/15-review-composed-86db599-selected.json` SHA256 `2da30dd413ad2fbcb856aabdcdf52b187f962d8a158fb203873fbf9b6cb0bedd`，复核源快照、JSON CLI 逐项冻结 fixture/input、退出与回收、包外 C 三个关键 ZIP 输入和双端相同 APE。旧 75e066d 普通及 551276f 引擎受控证据各自保留。能力生成核验、11 项能力合同与 Ubuntu 17 项 Oracle 合同（两项依配置跳过）通过。动态证据对应 Ubuntu／Windows x86_64，其他正式目标、64 KiB 和后续组合留在父门禁。

复审 `60a7824` 的 Windows 独立观察见主工作区 `out/qaplet-m3/reviews/15-60a7824/unknown-extension-order-windows/report.json`，SHA256 `6d0631d1939210b2674e77ce1ce34883aae48a5fecb55a513d36db5cedd89d44`。新增普通 CLI fixture 各用一个空文件和一个正文明确抛错的 `.xyz`，检查缺省、JSON 和未知 attribute 均以 `TypeError/ERR_UNKNOWN_FILE_EXTENSION` 拒绝且正文未执行。旧 86db599 Windows CLI 重放失败，固定 Node 成功，工作树 `out/qaplet-m3/15-unknown-extension-red-86db599-win-x64/report.json` SHA256 `76f0164dce460d531c8a901f39d7dc958c3aa1ce2b358874e77723f731564516`。修复复用 ESM 编译前的 canonical 扩展判定，在发布 alias 和验证属性前显式拒绝未知及已识别 deferred；JSON 和支持的 JS 路径随后验证相应属性。

旧 86db599 在 Ubuntu 重放相同 `.xyz` fixture 也得到产品退出 1／Node 退出 0，`out/qaplet-m3/15-unknown-extension-red-86db599-linux-x64/report.json` SHA256 `cfe86915952321215ff4b7cfb7a4c1a51d21450457405b45abf79dd358ff9cb9`。修复版四份定向对象双目标编译通过。

普通修复供应绑定 `672ccbb69f1f3b2a5d0aab20924d595ec164c61b`。Ubuntu 独立 checkout `qaplet-m3-15-ordinary-672ccbb` 运行既有 pinned `dev.py build-sdk --source-ref`，工作流和 SDK 供应均已退出并通过。其 `out/qaplet-m3/15-ordinary-sdk-672ccbb/` 中 `workflow.json` SHA256 `3649da85a84c086173593d4705f06d63deb794d9b4846bec1d5e2a5b2c0edb9a`、`sdk-build.json` `c97d9f3f28ace35cfe38110c027c15891138c6485a0c228744caa05a6c4e8c5c`、recipe `2649dfd77111044b0c202c96365aa47f865fbd4277d92f3fb056792fae168a34`、SDK ZIP `416771b00d0978c623371404b2819d79fe5282771986fe2147e208416682b0aa`、CLI APE `05d51bd30fc8f85a910d838fab836e32ed80f482dfbff3513b2b5e5ec46f1b85`。

相同 CLI APE 在 Ubuntu 和 Windows 各通过新增用例独立复跑、普通格式 42 项、已识别 deferred 拒绝六项、JSON 九项。真实 OS 权限和 canonical 路径在 Ubuntu 八项、Windows 七项通过，Windows 四项文件 symlink 因权限仍为未执行。复查助手从冻结 source inventory 校验测试和两个 `.xyz` 字节，单项产品与固定 Node 都退出 0、空 stderr/stdout、按限定等待实际回收。工作树 `out/qaplet-m3/15-unknown-extension-replay-672ccbb/report.json` SHA256 `294b41c2cebca54db249b592258de4e6608e0992ba7dbe0a64173dba15263996`。较广的包外 C、受控 IO、票 13 包解析和引擎 probe 成绩继续绑定原各自产物；本批记录扩展顺序修复的最新 CLI 定向证据。

2026-11-27：以 `222700a8ea8e1ce18f33097ca422efd46b04430b` 无快进合入，完成声明的 Linux／Windows x86_64 本地范围。固定产品 `672ccbb69f1f3b2a5d0aab20924d595ec164c61b` 的 CLI 与包外 C 双端证据已核对。Windows 四项文件符号链接仍为 `not_run`，正式门禁继续开放。见[第 15 票合入验收](../validation-15-merge.md)。
