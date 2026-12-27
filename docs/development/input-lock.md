# 统一 v3 构建输入锁

## M3.1 与 M3.2 的固定来源

重发的 5.1.0 固定在提交 `3b5cef4ad7a0c6b5e7517491d97eaeae9565278c` 和资产 `880037446`。归档使用原始 Unix 权限及包内工具别名。原版资产 `877709509` 独有的 44 项权限修复和派生链接仅适用于[旧归档](../../toolchains/history/m31-877709509-cosmocc.lock.json)。原始 ZIP 不改写。归档或配方不符时拒绝使用缓存。

组件清单分别记录 `bin/ape-aarch64.elf` 的链接文本和 `bin/ape-arm64.elf` 的文件内容。分发时保留 aarch64 文件名，按目标文件核验原版加载器。64 KiB 路径继续绑定另行构建的加载器。Apple Silicon 的 SYSLIB 11、四项 pthread TLS 接口与源码绑定独立于 ZIP 权限策略。

统一入口为 `toolchains/qaplet.lock.json`。主线 `a751acd9` 的基线 C 已 `pinned`，固定 QuickJS `1cbb32a0b5d235b04cfffb55889958b4ea147fed`。B 在 `ebf883f3` 保留。锁内 `selection.cosmocc` 只取两种来源之一。历史 Actions 使用 `run`，含仓库、工作流、Run、Artifact 和 HEAD。正式发行包使用 `release`，含仓库、tag、commit、Release ID、asset ID、名称、字节数和 SHA-256。两者都绑定原始 ZIP、组件清单和 acquisition 原件。tag、Workflow HEAD、GitHub digest 各有其证明范围。两组的完整 libc 源码映射均为 unproven，签名证明均为 false。

依照[固定来源决策](../adr/0013-cosmocc-release-candidates.md)，后续优先选明确批准的 Release。Nightly 只用于定向调查，不能自动晋级或回退。新 Release 在 Ubuntu 上用 `nightly_toolchain.py select-release` 显式传入原件、元数据、独立批准的 SHA 和 tag commit，仅向 `out/` 新路径写候选。重新检查 loader 和 helper 绑定、必要配方后使用原迁移入口。旧锁、回滚提交和实测见[升级记录](../reviews/qaplet-cosmopolitan-5.1.0-upgrade.md)。

### 本分支 QuickJS C2 候选校验

[C2 候选锁](../../toolchains/quickjs-05ea3cca-c2.lock.json) 与本分支的 [v3 输入锁](../../toolchains/qaplet.lock.json) 字节一致。状态为 `selected_pending_validation`，选用 Bellard QuickJS `05ea3cca30c3219fa6fa279ddddad37bb1b6c40f`，VERSION 仍为 `2026-06-04`。按[清单](../../third_party/quickjs/patches.json)应用 16 个补丁，其中第 16 个保留 Proxy 拒绝严格赋值时的 TypeError。旧的 `quickjs-05ea3cca.lock.json` 仅含前 15 个补丁。

仅在准备好锁定 cosmocc 归档与物理缓存的 Ubuntu 候选检出执行。授权摘要限下列子进程使用，不能从待验锁动态取值。更换任何锁定输入需重新核准。使用新的输出目录，WSL 下以 Bash 启动 APE。

```sh
(
  set -e
  cmp toolchains/qaplet.lock.json toolchains/quickjs-05ea3cca-c2.lock.json
  export QAPLET_VALIDATION_LOCK_SHA256=35cceacc486d6a292d39d3f9f17dc1ec6cb4861f91d6c97565773a693d7238cb
  python3 scripts/input_lock.py audit --purpose build --report out/c2-audit.json
  python3 scripts/quickjs_source.py fetch --report out/c2-quickjs.json
  python3 scripts/ape_helpers.py fetch --report out/c2-helpers.json
  python3 scripts/dev.py check-fast --profile engine
  python3 scripts/dev.py check
  python3 scripts/dev.py build-sdk --source-ref "$(git rev-parse HEAD)" --output-dir out/c2-sdk
  bash out/c2-sdk/artifacts/qaplet.com run --compat=node tests/fixtures/quickjs-refresh.mjs
)
```

以上验证的范围为 `validation_scope=candidate`。跨平台资格与发行校验仍须另行执行。主线 C 的普通构建和发行流程不得传入候选授权。普通工作流不能自行批准候选。下文独立资格分支在核实外部授权后，才将其传给后续步骤。离线步骤只转交既有环境。若在 Actions 中执行，`InputLock` 还要求独立批准的完整分支引用与事件逐字匹配。历史 cosmocc 分支不提供本候选的授权。

#### 一次性资格分支

[验证器](../../scripts/quickjs_qualification.py)专用于产品提交 `82f50a93f6bd11da6335287102e7c337bf737713`。其直接上级基线为 `1a2dded2e07cc84502cd9ed6aa8c10b1025e2584`。四十位授权提交必须以产品提交为唯一父提交。验证分支名由 `codex/c2-r9-`、产品 SHA、锁 SHA-256 和授权提交 SHA 组成，后三段用短横线分隔。

Push 不授予任何验证权限。只在指定仓库和维护者推送的完整分支引用精确匹配本次 SHA 时，plan 的独立步骤先标记预检路由。下一步要求有效的 GITHUB_RUN_ID 和首次 GITHUB_RUN_ATTEMPT，验证提交树、未授权构建的实际拒绝和准入合同，成功时在 c2-preflight.json 记录 run_id 和 attempt。预检失败时 plan 失败。两种结果均跳过产品作业，不读取不存在的产品计划。其他 Push、Tag 和普通 PR 继续走原计划，不继承本次资格。

维护者必须先独立复审该提交，再对完整引用手动选择 ci.yml 的 qualification、65536 和 auto。plan 从受信事件读取所选候选与摘要，并核对操作者、提交、工作流、真实 Git 树、锁和 Actions 中的唯一首次手动运行。每个作业重验本次授权，并用 `GITHUB_ENV` 将已核准的 `QAPLET_VALIDATION_REF` 与 `QAPLET_VALIDATION_LOCK_SHA256` 传给该作业的后续步骤。Linux 离线外部 SDK 同时透传原事件和引用。任何一个身份变化都需要新的独立复审。

本分支只用于验证。保留正式锁，禁止将此授权提交合入主线、用于发布或自动晋级。回退时停止使用该完整引用，继续使用原基线和原锁。历史运行及其失败记录留存。


### 05ea3cca 补丁核查

按清单顺序审查。两个以 `0010` 开头的文件用途不同，不能按文件名重新排序。
已对照候选上游的 `quickjs.c`、`quickjs.h` 和 Qaplet 调用点核查原有 15 项。
本次没有可整体撤下的补丁。下表列出下一次升级时需要上游实现或替代的行为。

| 顺序 | 清单项 | 保留依据 |
|---|---|---|
| 1 | 0001 | 上游在 Apple ARM64 仍用 47 位装箱。APE 同一 ARM64 切片须统一 JSValue 布局，保留完整指针 |
| 2 | 0002 | 静态、动态模块名在转 C 字符串前检查 NUL。一般 JS 字符串和属性名仍可含 NUL |
| 3 | 0003 | `node_buffer.c` 需要引擎在调整大小、转移和释放存储时通知所有者 |
| 4 | 0004 | `node_module_store.c` 需要 FunctionBody 原生语法和独立编译结果，`modules.c` 还需要可选的 Node 加载策略 |
| 5 | 0005 | 后续拒绝事件使用 Promise 内的候选队列。只有拒绝回调不能提供同等持有与回收时机 |
| 6 | 0006 | `execution.c` 与 `node_process.c` 区分普通异常、应用退出和不可逆的 Runtime 终止 |
| 7 | 0007 | 在上项增加的轮询点读取已有终止标志，保持原中断频率，避免每次都调用宿主 |
| 8 | 0008 | 实际调用宿主中断后须立即检查终止原因，包含直接返回路径 |
| 9 | 0009 | `modules.c` 在查找模块缓存前校验导入属性，需要扩展的规范化入口 |
| 10 | 0010 guarded-sync-module | 同步求值先检查完整静态依赖图、顶层 await 和重入，不能抢跑作业队列 |
| 11 | 0011 | `require` 命名空间保留活绑定、缓存身份和合成标志，不改变普通 import |
| 12 | 0010 node-rejection-events | `execution.c` 需要取出真实 Promise 与原因，迟到处理器不能延长已报告对象寿命 |
| 13 | 0012 | `node_checkpoints.c` 需要固定批次边界，监听器抛错后仅丢弃当前批次余项 |
| 14 | 0013 | `runtime.c` 按 Node 模式安装栈捕获，依据当前帧和函数身份截断 |
| 15 | 0014 | `modules.c` 按 atom 设置 CJS 命名导出，避免嵌入 NUL 的属性名截断 |
| 16 | 0015 新增 | Proxy 拒绝严格赋值须抛 TypeError。非严格赋值和 Reflect.set 保持原语义，由 quickjs-refresh.mjs 验证 |

本次上游的 Promise、Iterator、TypedArray 变化另由
[引擎回归](../../tests/fixtures/quickjs-refresh.mjs) 验证。
每次重选都需用锁中原始清单逐字验证输入，依次应用补丁并核验补后清单。
旧 QJB 回放只覆盖经过实测的应用及模块格式，不能推导跨版本 QuickJS 私有字节码兼容。

### v0.1.0-alpha.1 读取回归

两个历史回归在一次性目录内运行校验和与预览读取器。子进程不继承候选授权。它们使用 v0.1.0-alpha.1 实际发布树的 `pinned` 锁，SHA-256 为 `d5a03e5fd7f716d68c83ce3ac3ad2a02fe6117fd30ff2c81c5bd3f584932ac16`。原矩阵和声明的冻结摘要保留。原锁逐项校验从当前检出复用的相同输入。测试仍使用合成收据和文件，不证明发行资格，也不改变 v0.3.0-alpha.1。

[历史归档](../../tests/fixtures/runtime-preview-alpha1/inputs.zip) 包含 10 个有差异的原件，即锁、7 个绑定输入及 2 个旧声明生成模块。使用 Git 从标签对应的提交独立重建，核对 ZIP 和各成员。不得将当前清单改写为历史锁。

```sh
mkdir -p out
git archive --format=zip -9 --output=out/alpha1-inputs.zip \
  f2b9896f3e3cde7f19ecba5392b320e6e784e74a -- \
  toolchains/qaplet.lock.json third_party/quickjs/patches.json third_party/quickjs/source.lock.json \
  scripts/ape_helpers.py scripts/evidence.py scripts/quickjs_source.py scripts/startup_loaders.py \
  scripts/workflow_support.py scripts/capabilities.py scripts/node_files_types.py
echo 'ff2f3eee372123125adc02fa8b6f9333081be9552b2229c199b15481be0061e2  out/alpha1-inputs.zip' | sha256sum -c -
cmp out/alpha1-inputs.zip tests/fixtures/runtime-preview-alpha1/inputs.zip
```

M4.5 已扩展当前 URL 导出和 Buffer。预览读取器仍执行原始能力生成器。
[声明输入](../../tests/fixtures/runtime-preview-alpha1/declaration-inputs.zip)
补齐该生成器引用的其余声明模块、Buffer 生成脚本、JS 源码及对应头文件。
这两份只读归档分别固定摘要。当前能力验证继续读取当前流程的源码和声明。

```sh
git archive --format=zip -9 --output=out/alpha1-declarations.zip \
  f2b9896f3e3cde7f19ecba5392b320e6e784e74a -- \
  scripts/node_abort_types.py scripts/node_buffer_types.py scripts/node_path_url_types.py \
  scripts/node_readline_types.py scripts/node_stream_types.py scripts/node_timers_types.py \
  scripts/node_util_types.py scripts/node_buffer_source.py src/node_buffer.js src/node_buffer_js.h
echo 'fa919adbbd876ef2e020ad5edcc31f643792ce1678095d1b38b3a123b23331e5  out/alpha1-declarations.zip' | sha256sum -c -
cmp out/alpha1-declarations.zip tests/fixtures/runtime-preview-alpha1/declaration-inputs.zip
```

### C1 候选校验

仅在历史提交 `4ec3f1e3` 回放。该检出的 C1 保持 `selected_pending_validation`。限 Ubuntu 该检出的独立子进程，执行以下命令。授权只适用于[已核对的 C1 锁](../../toolchains/m32-1cbb32a0-c1.lock.json)，不得从待验证文件派生。变更输入需另行核准。CI 还逐字校验事件与分支。正式基线禁止传候选授权。

```sh
(
  set -e
  export QAPLET_VALIDATION_LOCK_SHA256=6d6e12c4f782ead33a40891b783b3da8f0e2e5f82967f0392ae10aa6be4e822b
  python3 scripts/input_lock.py audit --purpose build --report out/m32-candidate-audit.json
  make check
)
```

### 历史候选回放

以下命令只适用于 `e71e35c2` 的 B5 输入锁候选快照。请在该提交的 Ubuntu 仓库根运行。仅在本次验收进程中传入下面独立核对过的字面值，不要从待验文件自动取值。使用普通构建和严格回读路径，包含候选身份 `validation_scope=candidate`，不得与轻量探针混用。改动锁后需重新核准。已晋级输入的 build 路径拒绝非空的候选授权。

```sh
(
  set -e
  export QAPLET_VALIDATION_LOCK_SHA256=28773cd64c323663a459f4c718fbef5760423c632659799a842a914e193a510d
  python3 scripts/input_lock.py audit --purpose build --report out/m31-candidate-audit.json
  make check
)
```

轻量探针可单独使用下列命令。缓存完整时直接从核对开始。缺件时先用 `python3 scripts/fetch_locked_toolchain.py --archive .cache/downloads/m31-5.1.0/asset-880037446.zip --report out/m31-fetch.json` 获取指定输入，再用 `python3 scripts/nightly_toolchain.py fetch --archive .cache/downloads/m31-5.1.0/asset-880037446.zip --report out/m31-import.json`。不要覆盖旧 ZIP。已有 QuickJS、Zig、helper 与客体缓存仍按原流程校验。

```sh
python3 scripts/input_lock.py audit --purpose probe --report out/m31-audit.json
python3 scripts/nightly_toolchain.py verify --controlled-probe --report out/m31-verify.json
ref=$(git rev-parse --verify HEAD)
git diff --exit-code "$ref:toolchains/m31-5.1.0-b5.lock.json" "$ref:toolchains/qaplet.lock.json" || exit 1
test "$(git show "$ref:toolchains/qaplet.lock.json" | sha256sum | cut -d" " -f1)" = "28773cd64c323663a459f4c718fbef5760423c632659799a842a914e193a510d" || exit 1
python3 scripts/dev.py build-sdk --controlled-probe --source-ref "$ref" --output-dir out/m31-replay
```

受控运行使用对应的 `source/` 冻结脚本、`sdk-build.json` 和 `artifacts/`。普通入口仍拒绝 selected。候选可以显式运行 SDK、独立 loader、来宾、断网双构建、Commander、Clack 和耐久工作负载。不得把受控原件改标后送入正式判定。

未指定 `--report` 的 `select-release` 在 `out/release-selections/` 生成独立文件，命令输出列明其路径。组件锁和选型回执均使用新路径。其他工具链操作拒绝覆盖已存在的发行包选型回执或组件锁。

### 受控 Node 差分

在已核对的供应和签名 Node 缓存上执行。以下为 Linux x64，`ORACLE_RECEIPT` 指向实际获取报告。`LOADER` 指向锁定的 x64 ELF loader。目标机保留同一目录下的 workflow.json、sdk-build.json、artifacts 原件。Windows x64 使用 `--target win-x64` 直接执行 PE，省略 `--loader`。跨平台路径用 `--path-map 原供应目录=本机目录` 指向同一份证据。Darwin 须额外提供 `--loader-manifest`。在对应冻结源码中运行验证脚本，使用全新的输出目录。

```sh
d="$PWD/out/m31-replay"
python3 scripts/m3_native_matrix.py oracle --controlled-probe --target linux-x64 \
  --handoff "$d/workflow.json" --cli "$d/artifacts/qaplet.com" --loader "$LOADER" \
  --cache .cache/node-oracle/v24.21.0 --acquisition "$ORACLE_RECEIPT" --output-dir "$d/matrix-linux-x64"
```

不传 `--suite` 时使用当前目标的全部适用组。显式指定用于故障复测。原始差异、不可执行项及复测分别保留。采集使用原有预算，索引和执行报告分别标识受控范围，正式读取拒绝该范围。

## 历史迁移

`toolchains/qaplet.lock.json` 是唯一当前输入入口，schema 为
`qaplet.toolchain-lock.v3`。任务 01 迁移的是已验 M0 组合：QuickJS
`e621135dc542e000e31038bedc52944aa0adaf1a`、Tree
`cdabddcf0f783af024481272227c1f56c3d3e48a`、VERSION `2026-06-04`、现有
ARM64 overlay 和固定 cosmocc 原 ZIP。任务 02 已选择目标
`2833510432045f72915919cef680ba59e5153b16`、Tree
`b2763aa1a9395672adc131322f17d7fad7383053`，VERSION/许可和有序 overlay
保持不变；原始与 patched 源码摘要各自更新，旧 source manifest 保存于
`third_party/quickjs/history/`。任务 03 的 Ubuntu ESM/Promise 微型 Host 和受控 APE
通过后，新配方晋级 `pinned`，重新执行普通 producer；02 的受控成绩保留其原输入身份，
不继承旧跨宿主覆盖。实际状态转换与范围见[03 验收](../../.scratch/qaplet-v15-alignment/esm-promise-validation.md)。
`docs/plans/qaplet-toolchain-lock-selected.json` 仍是有未知字段的选型样例，不是可构建锁。
显式候选也必须直接位于某个仓库的 `toolchains/`；解析器和报告防覆盖校验共用物理根目录判定。

M1 任务 05 为模块名增加窄边界 overlay：静态 atom 与动态 import 在转入只有 C string 的
host callback 前拒绝 NUL；普通字符串和 property atom 的 CString 语义不变。原 Bellard
Commit/Tree、第一项 ARM64 overlay 和 cosmocc 原 ZIP 保持不变；第二项 patch、实际 patched
inventory 和 engine compatibility identity 分别重新生成。官方网络获取失败的原日志保留；本次
显式从已完整验证的旧缓存 Git objects 重建 pristine 同一 Commit/Tree，并独立比较完整 upstream
inventory 后才应用 ordered patches，不声明一次新的成功官方获取，也不修改旧缓存。

新 source cache 为 `2833510432045f72915919cef680ba59e5153b16-d418e131993e6539/source`，
engine compatibility 为 `ca0f112ee82774eaa48aa1d2e646f6fb13d7862119e4797d819009f572307ad6`，
新 input_id 为 `f07f23c64bfcfb4a92722723e3e673213534a6fa81e690c401bd9fa10e0fd178`。
实际 selected Ubuntu SDK、Windows SDK、ARM64 64K SDK 和 Ubuntu/ARM64 M0 ESM/Promise
探针通过后仅晋级 canonical state。原 selected lock、producer 和报告保持原身份；普通 producer
须另行重建，详见 [05 验收记录](../../.scratch/qaplet-m1/05-module-policy-validation.md)。

审查后的源码选择内部重命名改变了冻结 recipe，已按 selected、受控 17 项实际 producer/startup、
pinned 的流程形成新 input_id；精确引擎/patch/toolchain 保持原值。新身份、晋级原字节与旧报告的
历史范围见[审查修正验收](../../.scratch/qaplet-v15-alignment/review-fixes-validation.md)。

## M3 存储观察 overlay

M3 09 保留上述 Bellard Commit/Tree、VERSION、许可和两项旧 overlay，增加第三项具体
ArrayBuffer 存储观察 patch。开发输入的新 patchset 为
`b41422f0a5e074c7a4d0bb08afe5f8bc2ac239bc8565514f04a531a1ae20043b`，物理缓存后缀
`b41422f0a5e074c7`，engine compatibility 为
`5ca3f7ea484238e8fa07babcfb28979c384ea64d86676cd932ca6a63c607258f`，新 input_id 为
`1fb84fe2700ecd0c97403a71bde8d0a7ce20e30458975b28963652deab1ead3a`。
旧缓存与历史锁保持原身份。候选、实际受控引擎探针、Windows 未通过 profile 的具体边界与
晋级依据见 [09 输入记录](../../.scratch/qaplet-m3/09-input-promotion.md)；新普通供应仍须单独
构建验收，不能沿用受控或旧输入成绩。

## 字段与独立身份

M3 12 增加精确 FunctionBody／syntax-only 编译与 opt-in Node job 策略的第四项 overlay。
patchset `9642bed4d1e04835fcfa59aa620b25915da299f1ab104b63f32628d8d826605a` 使用新缓存，
旧三项 overlay 与 Bellard Commit 保持原值。v1 rejection 红与 v2 exact 输入回归、候选晋级
和普通供应的范围见 [12 输入记录](../../.scratch/qaplet-m3/12-input-promotion.md)。

12 后续新增第五项 Node Promise candidate storage overlay，另立 selected 输入与独立
`282cdbfd305c8112` 缓存；v2 缓存、固定 Git 供应和原件保持原值。候选 probe 不自动晋级为
普通供应，其 first-cause 配额修正与晋级范围另见 [12 v3 输入记录](../../.scratch/qaplet-m3/12-input-promotion-v3.md)。

M3 15 增加第九项 opt-in 模块规范化 overlay。QuickJS 将每次请求的 import attributes 交给
Node 规范化入口，包括已存在的 module job。已验 selected 使用原 Commit/Tree 和前八项补丁，
patchset 为 `c49ad44a9654531134de98ee15d7a45494caa03345078309c65c03c4e778ae0c`。旧 v3 lock、
source lock 和补丁清单在 history 中保留原字节，受控输入、引擎探针及新普通供应见
[票 15](../../.scratch/qaplet-m3/issues/15-json-module-cache.md)。

M3 21 复审修复沿用第 14 票的十一项 overlay，再应用原 Promise 拒绝事件 patch 和本次批次修复。
初次批次固定成员，迟加处理队列保持实时，已通知但仍无人处理的 Promise 只保留自身标记。
新的 patchset 为 `92acba7e3bab5e69bfbf39e9335a4ba8a8fdc5f3a2d33808943a0a99fe4c4075`，继续使用原
Bellard Commit、Tree、VERSION 和许可。两条原组合及未修复的组合基线保留各自锁记录。
受控供应、普通供应和回归范围见 [21 复审修复](../../.scratch/qaplet-m3/21-rejection-repair-validation.md)。

### M3 43 CommonJS 命名导出

新增 Atom 接口，保留 CommonJS 静态导出属性名中的 U+0000。从已核验的本地 Git 对象重建原
Bellard Commit 和 Tree，核对原始 inventory 后应用有序补丁。旧锁、补丁清单和缓存保留原身份。
新 patchset 为 `95573f1db7fcdafac709b8c3e8ecc4e556adfc0d46bd2eb5bbc4ce12a2902b2f`，
input ID 为 `a8e91c45d818d294b96cabfd852ea43814a233de9606a6ecb4bb33ab8566f8ef`。

[候选原件](../../toolchains/m3-43-cjs-nul-export-candidate.lock.json) 来自冻结提交
`6b25cce5087c95ba4ae7b87196c517bc6042f17e`。Ubuntu 受控供应报告摘要为
`24ffd95ceb216039261fc6d353ed6d3ea25dd59e0b3332bb66b708c986c82585`。Ubuntu WSL x64 和 Windows x64 消费
同一 CLI，各通过固定 Node v24.21.0 的命名导出、19 项互操作、5 项 CJS 和 9 项 JSON 差分。
两宿主各通过包外纯 C 的四个额度与退役用例，并确认静态与动态模块说明符中的 NUL 被拒绝。
原件索引 `selected-handoff.json` 的 SHA-256 为
`92bf36f4d1fbad53a1170a3a71ea928deb741cdab9fc71aeb9b7ebe7220c493e`。此次晋级只更改 canonical lock 的状态字段。

| 字段 | 合同 |
| --- | --- |
| `lock_state` | 主线 C 使用 `pinned`。本分支 C2 为 `selected_pending_validation`，仅接受与上文候选锁摘要匹配的显式构建授权 |
| `manifests` | QuickJS、cosmocc、APE helper 源码、startup loader/Zig 四份旧清单的路径、原始字节长度、SHA-256；旧文件不再独立选版本 |
| `selection.quickjs` | repository、Commit、原始 Git Tree、VERSION、upstream/source 内容清单摘要和有序 patchset 摘要，分别保留 |
| `selection.cosmocc` | 原始 ZIP 长度/SHA、完整组件清单摘要、Release/asset 或 Run/Artifact 关联、`libc_source: unproven`、无独立签名 attestation |
| `selection.ape_helpers` | 独立源 Commit/Tree、组件清单摘要、provider 原 ZIP SHA；不作为原 Nightly helper/libc 的源码证明 |
| `selection.startup_loaders` | Zig 原件/编译器、Mac helper 源码及目标/flags 配方 |
| `selection.native_toolchain_recipe` | `official-assimilate-linux-x86_64-v1`；每次实际派生的原始/结果 SHA、模式、布局及转换命令继续由 native helper 报告记录 |
| `metadata` | 原 acquisition receipt、原始 license、有序 patch manifest 和每个 patch 的精确原始字节身份 |
| `recipes` | Hello/eval 和共享 helper 的实际构建脚本、C 输入、Makefile 及解析器的逐文件身份，避免更改配方后沿用旧输入身份 |
| `policy` | 构建断网、禁止 rolling fallback、保留原始 Artifact ZIP |
| `archive_retention` | 任务 06 的独立发布门禁，目前 pending / release_ready=false，不阻断已验缓存开发 |

原始文件摘要是文件字节的 SHA-256，长度以字节计。cosmocc/helper 组件清单摘要对其旧清单的
`files` 数组计算：保留数组顺序，JSON object key 排序、无多余空白、`ensure_ascii=true`，
再以 UTF-8 编码并计算 SHA-256。QuickJS upstream/source 内容摘要沿用原有相同 canonical
JSON 算法及其 `files` 顺序；patchset 摘要仍是原 `patches.json` 文件字节摘要，不能互换。

报告中的 `input_lock` 包含锁文件 SHA/长度、schema、state 和 `input_id`。
`input_id` 对 `selection/manifests/metadata/recipes/policy` 五项组成的对象按上述 canonical
JSON 算法求摘要；state 和 retention 独立记录。路径使用仓库相对形式，可在跨宿主比较。
各 producer 自己的 flags、C 源码、独立 helper 结果及制品 SHA 仍保留在原报告合同中。

## 读取、迁移及状态转换

```sh
# 只解析元数据；不读取大缓存、不执行供应工具、不签发产品成绩。
python3 scripts/input_lock.py resolve --report out/lock-resolve.json
python3 scripts/input_lock.py audit --report out/lock-audit.json

# 从现有清单与实际已验源码缓存重放映射；output 必须是 toolchains/ 下新文件。
python3 scripts/input_lock.py migrate --source-cache .cache/quickjs \
  --output toolchains/candidate.lock.json --report out/lock-migration.json
python3 scripts/input_lock.py resolve --lock toolchains/candidate.lock.json \
  --purpose probe --report out/candidate-resolve.json
```

迁移只生成 `selected_pending_validation`，不自动晋级。它检查 patched source 全清单，实际读取
Git Commit/Tree 和 VERSION，保留 Git 命令、退出码及原始日志；所有 metadata/recipe
文件重新摘要。候选先写唯一 staging 文件，完整验证后原子发布；已有 output 拒绝覆盖，失败
不修改原锁、清单或缓存。发布使用同目录 staging 文件及不覆盖既有文件的原子 hard link；并发出现
的 output 也会被保留。报告必须位于仓库 `out/` 或隔离的外部临时目录；与锁/output 重合、指向
链接、位于源码或缓存中的路径只向终端报告拒绝，不写报告；显式 `--source-cache` 位于仓库外时
同样受保护。非对象 JSON 和供应验证异常生成本次
结构化失败，替换旧的通过报告。候选缺字段或未知字段的来源尚未获得时，不能填造摘要使其可消费。

初次迁移的 `pinned` 只对应上述既有 M0 输入；本任务重新执行输入校验、实际 Ubuntu 构建及
断网消费后记录证据。后续任何源码/patch/provider/recipe 变动先成为候选。晋级需要完整统一锁、
原件/组件/模式/链接及 source/patch 身份验证、实际工具链与目标引擎探针，并在同次受审查变更
中记录证据、更新 state；迁移工具没有“跳过验证并 pin”选项。普通 builder、离线构建和 Core
consumer 拒绝 selected。源码和工具链 CLI 的显式 `fetch` 以及 `verify --controlled-probe`
可验证完整候选输入；这些不是普通产品构建成绩，不能签发 release-ready。

任务 02 增加 builder 的显式 `--controlled-probe`：仍逐次完整验证供应输入、派生 helper
及构建前后身份，只为候选产生标记清楚的真实探针制品。startup 的同名选项允许执行、导出和
只读导入该候选的 guest 证据；Linux ARM64 guest 导出同时验证 producer 中的独立源、patch
及 helper 配方，再比较分发 loader 字节。普通消费者拒绝 controlled 报告；受控模式不能签发
matrix/page-gaps 或完整 Core 成绩。普通 `make check` 的输入 gate 拒绝 selected。
03 已在受控探针通过后晋级，并使用新的 pinned 锁身份重新构建和执行适用回归；候选原报告不重标。

QuickJS 的 `fetch` 在仓内读取 `third_party/quickjs/upstream/` 和 `upstream.commit`，
冷缓存按锁重建原始 Git 树，在独立工作副本依次应用补丁。冷、热路径都核验原始文件、
Commit/Tree、VERSION、许可证、补丁清单及内容和补后源码。`verify` 只读检查，
缓存缺失或损坏时停止。只有依赖更新时的 `select --commit <exact>` 才向官方仓库取回
指定对象，生成隔离候选，不解析移动 master。`--mirror` 仅供隔离的 `--fixture-lock`
回归测试使用。更新流程见 [QuickJS 输入说明](../../third_party/quickjs/README.md)。

`engine_compatibility_id` 绑定精确 commit/原始/叠加/patch，进入 build fingerprint；相同 VERSION
不表示可复用字节码或对象。当前没有持久字节码 reader/cache，对象一律使用新的唯一构建目录。

旧 `--lock` 只接受与 v3 绑定身份一致的清单副本，不能另选版本。历史供应单元 fixture 显式使用
`--fixture-lock`，仅能作用于非生产清单路径；报告标注 fixture_only，普通 producer 要求对应
v3 身份，拒绝把 fixture 报告用作构建输入。生产 `bump` 和 rolling `download` 均被拒绝。
固定 Artifact 的显式获取仍用 `fetch_locked_toolchain.py`。

导入 producer 的派生启动 helper 和分发 `helpers.json` 必须携带当前 v3 身份；显式候选或其他
组合会在使用前拒绝。派生 helper 的源 Commit/Tree、独立来源范围、原清单与有序 patch 身份
另与 v3 对照。旧派生 bundle 保留原验收记录，须重新生成后才能作为当前组合分发；官方原版
loader 的直接消费仍按绑定的工具链组件清单验证。Core 同时核对供应报告、host context、
bundle 以及选中 producer 的实际派生 loader 身份。
helper 校验按目标与原件字节区分官方组件、Linux ARM64 派生物和 Zig 生成的 Apple ARM64
派生物，各自强制所需来源和配方字段，不能通过删除 `source` 改变类别。

所有当前 producer/host/bundle 证据消费均要求当前 v3 身份。没有 v3 身份的历史报告保留原记录，
不能在当前入口被附上新组合重新签发通过；这不修改旧验收文件或结论。

## 入口覆盖与缓存

| 入口 | v3 解析与验证落点 |
| --- | --- |
| Makefile 的 check-ci / CI 中的 make check | `input_lock.py audit`；dev preflight 也验证锁与旧权威读取扫描 |
| QuickJS verify/fetch、toolchains bootstrap/verify、cosmocc verify/fetch/path | 供应 CLI 先解析完整 v3，随后验证缓存。QuickJS 另核对实际 Commit/Tree/VERSION |
| `fetch_locked_toolchain.py` | 从 v3 解析固定 Artifact 原件；令牌仍只在环境/stdin 中传递 |
| `build_ape.py`、native I/O、pages64k、SCM/Job producer | 共用 `verify_inputs`，构建前后比较同一 v3 身份，拒绝不一致的供应报告 |
| `ape_helpers.py`、`startup_loaders.py`、`native_toolchain.py` | helper 清单从 v3 解析；imported producer/bundle 强制当前 v3 与独立源/patch；native derivation 接收上游已验组件，保留独立派生身份 |
| `offline_integrity.py` | v3 选择原缓存，recipe inventory 包含统一锁和解析器；双构建/负向 fixture 保留既有合同 |
| startup / native I/O / pages64k / SCM/Job 消费者 | producer 的 v3 身份必须存在且一致；缺失身份的历史报告拒绝重标为当前成绩，原记录继续保留 |
| `core_gate.py` / `check_evidence.py` | Core 只读解析 v3，核对当前组件和新 producer 身份，严格回归仍需显式选中完整证据 |

`audit` 检测脚本中直接读取旧清单的 JSON 调用，覆盖字面路径及直接赋值的路径变量；它是
可执行迁移护栏，不是 Python 任意动态代码的安全证明。现有 JSON CLI fixture seam 明确隔离。
CI workflow 继续调用这些共享入口，本任务不改变分级调度或远程验收结论。

现有 `.cache/quickjs/<commit>-<patch-prefix>/source`、
`.cache/toolchains/cosmocc/<archive-sha>/{archive.zip,tree}`、派生 native view、
`.cache/sources/ape-loader/<commit>` 和 Zig 布局不变。5.1.0 仅在新候选解包时对批准清单赋执行位。不得重新打包 ZIP、搬迁已有缓存或对旧缓存补做 chmod。派生工具逐个核对 0555 和可执行性，保留实测模式。
缺失/损坏只会拒绝；普通构建不隐式联网或修复。复用缓存仍逐次验证完整内容、模式/链接与
实际工具行为；DrvFS 限制遵循[环境合同](environment.md)。新构建在 `.cache/build/` 的唯一
工作目录生成，不混用旧对象。回退时恢复消费者和旧入口版本，保留新锁、原清单及所有原始缓存
和历史证据供审计。
