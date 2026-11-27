# 13 包解析／配置与正路径缓存：实现交接

本记录是实现者的当前原件交接，等待 fresh 独立两轴审查及 root 验收；不是正式 M3、48票或发布完成声明。13 的 Status 保持 ready-for-agent，Execution 保持 in_progress，14／15 不由本记录解锁。

## 冻结与输入

- 最终供应源码：`2b983749233ff3f93ed5128bfc898da3d6a0b1de`。
- 已合入最新 accepted＋tracking tip：`d0894724caf0a3be14c4358f6aff297fb2866005`（16 正式接收为 `85c99ce9013356f8c13bbd513b907664b5410e02`；17 仅领取文档）。后续本 journal commit 只改13跟踪／验证文档，供应成绩仍绑定上述冻结源码。
- Ubuntu22.04 通过主工作区 `scripts/dev.py --repo MAIN build-sdk --source-ref FULL_SHA` 生成 `out/qaplet-m3/13-contract-sdk-2b98374`。主仓库物理 `.cache/` 复用，临时根 `/tmp`。Windows 正常用户只消费相同供应字节；每个实际进程均已 wait/reap。
- 880 项 recipe、696 SDK组件、724 ZIP成员。recipe SHA `fc376b34bbad166f69d13525e5ea7d4b0390cf97e785e79e0941d18d51bfe65a`，SDK SHA `26f0008c0327127b55bf8e2f84c1c909dad92d53478443cf5ff4d51ffca13497`。
- ZIP SHA `a30ebc7efa723aeb28e9cb01d7dc94c491b9ec1b84ed9de1529ca9fcbf8db895`；CLI SHA `b7e7e45288c2497008fe92ecf1c51ee095164df615b564a9ca1704a3bad924e7`；默认 Host SHA `96ff1c86928215a8d609c6e2d2f9bc3e6c3478e2cf7c50a51de01be1afb7cb1f`。
- 本票未新增 engine patch。当前 QuickJS锁 SHA `0ab336c83c0bd56523dbb19825aa61eb7965bc7db0479ae7c741950c1b376e5e`，source SHA `808f3262849f9cd5351a41f4a839d6524941580ff2ae10381ff20981297abb8a`，patch manifest SHA `282cdbfd305c811238ac5f2bafc5960dfb4348f33f7972dff48a75040ec3d10a`。实际 engine compiler input originals／retained snapshot 由供应报告绑定，不将历史引擎成绩改签。
- 精确原版 Node24.21.0 的两宿主 archive、member、实际 exe 相等关系及三 flags 见 `13-contract-current-binding/binding.json`。四个 NODE 环境变量先放 sentinel 后清理，普通子进程实际打开三路 regular files；专门 Windows 同步 pipe unsupported case 独立标识。

## 交付行为与所有者

私有 package resolver 处理 node_modules、scoped bare包、exports/imports、main、自引用与 bare legacy-main；条件按对象原顺序选择 node／对应 import或require／module-sync／default，禁用 node-addons。数组保留 null／unmatched／invalid 的不同状态，目标遍历迭代并按实际 Native／engine 存储计费，没有自造64层限额。ESM exact 与 CJS .js/.json/.node扩展／目录搜索分开；识别但未提供的 JSON／native等模块格式仍显式 unsupported。

createRequire、require.resolve 的声明 paths选项与 resolve.paths／cache／main 通过真实执行验收。完整 key 包含调用目录、请求及有序归一化 paths profile，R／P 模式分开；不把只选中的路径当完整请求语义。URL品牌、公开字符串转换与内部捕获URL服务分开，内部 canParse不暴露新API。已知内部额度错误按 owner-held exact identity 保留 RangeError／ERR_QAPLET_LIMIT，不读取用户错误属性；实际 allocator NULL／stop仍由既有执行首因优先处理。

成功／缺失 package配置固定至close，JSON语法／普通读取失败可修复重试；成功解析后语义无效目标仍固定原配置。CJS cache删除不清配置或已建ESM namespace／job；普通缺目标可重试，已接受的ESM link／evaluation失败保持job身份。所有已发布正 CJS canonical alias独立于可变CJS对象固定至close并持续计费，miss／普通失败不进入成功alias缓存；未证明重算安全的正项不淘汰。满额仍可捕获拒绝新alias，原身份可复用；源／模块对象可按实际引用独立退休。

公开 C 的 legacy-held 以 resolver_entries=2、真实文件写入及 POD held/released 证明 source_cache_bytes／module_count实际下降，再创建更高优先级文件、施加新请求压力，要求 quota callback1、观察3、OPEN／无永久首因、原canonical与执行body42不变。Node同raw没有Qaplet有限额度拒绝，但路径／body断言不放宽，Host shim仅观察阶段。故障消费者在具体窗口断言真实NULL boolean `refused`，不依赖分配ordinal／次数。held工作负向在实际执行者退出前仍要求 WAIT_TIMEOUT／BUSY和活跃线程／operation／data；managed close、handoff、actual exit/join与native quiescence分开。

默认单package JSON256KiB、配置256路径／2MiB、resolver1024项／1MiB都服从Native16MiB总额；临时路径／目标帧、实际保存的alias与配置、逃逸JS对象／源码各自按实际所有者计费。静态供给展示cap524288仅是有界生成／显示容量；当前生成 JSON_SIZE=213561，274 entries／257 cases／72 known builtins，所有原事实／ID／状态均保留，不扩运行时队列或Native预算。CLI精确长度和公开C两步取长、正常生成器及七能力合同均随当前检查验证。

## 当前实际验证

| 当前执行组 | Linux x86_64 | Windows x86_64 |
| --- | --- | --- |
| 13 sealed public C，含额度／实际NULL／source-retirement／held-executor | 16/16 | 16/16，同 Ubuntu APE |
| 13 普通 assertion-only CLI与原版Node | 10/10 | 10/10 |
| 13 实际OS包alias／权限及恢复 | 7/7 | 6/6；optional file symlink not_run |
| 13 普通实际文件删除／新建缓存窗口 | 2/2 product/Node | 2/2 product/Node |
| 13 config/cache与legacy压力原版Node同raw driver | 各1次实际run | 各1次实际run |
| 12 sealed C／受控边界 | 33/33 | 35/35 |
| 26 标准 sealed C／受控边界 | 6/6 | 6/6 |
| capabilities C、静态JSON／API缺失形状／CLI | 19/19 | 20/20，含独立pipe unsupported |
| accepted16 checkpoint sealed C | 21/21 | 21/21 |
| accepted16 checkpoint公开CLI | 13/13 | 13/13 |
| 当前默认Host完整目录 | 235/235 | 234 pass＋1 optional blocked，required全部pass |

08 Path/URL普通与controlled-intrinsics、12公开格式／延后格式／controlled硬化／真实OS／配置变更及既有独立review fixture也均在当前SDK两host实际通过，分别保留原scope；controlled getter差异不签Node parity。当前 Ubuntu native-fs `make check` 527 tests（248显式保留证据skip）及 bootstrap实际通过，不把skip或本地CI合同检查称远程CI／Full。

C的实际初始文件preimages与Node逐路径字节相等；cache的9次变更顺序／字节、两个driver的原始字节由 `13-contract-history-alignment/report.json` 核对。初始准备的写入顺序不同仅属setup，无准备顺序parity声明。所有专项C的实际 x86_64／aarch64对象在消费者producer退出前通过外部observer保留；source／public header／archive→实际编译→特定link→repack→真实APE执行可追踪。ARM仅编译／链接／打包，没有ARM执行成绩。

## 索引、旧原件与边界

最终索引：`out/qaplet-m3/13-package-resolver-final-evidence/evidence-index.json`，SHA `995ad53c9f731d93d673a9f4f32cfd18e308ca8d40064e9f0674f2651d244cfe`。本层封存20397个current文件、5项parent pointer、119组旧顶层原报告指针及4个不递归跟随的真实link；20599项被引用文件身份已逐一重核。只存index与必要raw，不复制历史SDK／source／packet；独立 `13-handoff-audit` 与 reviews明确排除。初始coverage模板误带旧Win14期望的derived index已保留为superseded-v1，当前准确map为 `13-contract-coverage-current.json`，实际26仅6/6。

原版探索索引只作为Node参考；早期red缺完整输入的partial-input-retention不补造原件。初始Windows `file:///x` 缺drive仅misclassified-input prototype，不能当quota red／green；有效输入用 `new URL(relative,import.meta.url).href`，同raw两OS实际07 red→D8 green。07／D8／10ced旧供应和各自raw不晋级当前；10ced完整234/235的旧“退休后必须evict”测试失败完整保留，当前2b983已改为固定身份／额度恢复合同并全部实跑。

正常URL源码生成按既有08入口使用原版Windows精确raw Acorn pin（6342 CRLF），20条实际生成／embed／check argv与四环境清理保留；原版Linux raw仅在严格CRLF→LF相等关系范围证明。10项输入／输出与最终源码相等，封存parent为 `13-source-generation-parent/evidence-index.json`。这属于checked-in source生成，不是Windows编译SDK／二进制。

默认库原临时 `events.o` 被稍后实际Host编译同路径覆盖，原临时SHA仍UNKNOWN；只独立保留实际sealed archive member，未重构旧临时来源。旧父Windows26额外8 mapped probes保留旧source／scope，不为凑14重复或称当前成绩。Windows实际file symlink privilege不足、macOS／其他宿主／ARM执行均不外推成功。14互操作、15JSON modules、17timer实现、19强退出及39／48组合门禁不由本票代做或延后本票自身责任。未运行CI、push、PR、发布或清理其他工作树。
