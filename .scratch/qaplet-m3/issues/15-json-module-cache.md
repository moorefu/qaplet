# 15: JSON 模块与缓存桥接

**What to build:** CJS/ESM JSON、类型属性/default、解码及无后缀缓存桥接可用；后缀身份和单 JSON 限额正确。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** in_progress
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q10、Q33、Q34
**User stories:** US-028
**Contract coverage:** B08、B09、B22
**Acceptance coverage:** AC-M3-02、GX-05

## Acceptance criteria

- [ ] CJS require JSON与ESM带with type=json均可用，ESM仅default；缺失/错误属性、非法JSON和文件解码逐case对照Oracle。
- [ ] 无query/hash的同文件URL按Oracle桥接CJS缓存，分别覆盖两端先加载、修改/删除cache及对象身份；带后缀URL独立并占相应模块额。
- [ ] 单JSON1MiB、单源码/缓存/模块及所属JS/native总额同时约束；预检超限、实际分配失败与解码失败不混同。
- [ ] 普通失败与ESMjob固定失败按层分类，不把JSON失败一概永久负缓存，不因CJS删除回滚副作用/ESM图。
- [ ] 旧M1源码入口/URL限制不改变；导出、类型、错误通道及精确已知差异可由CLI/包外C和Oracle复验。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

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
