# 22: Writable 背压与有限队列

**What to build:** write/end/drain/destroy、字节/object 模式及 hooks 可用；false 已接受、硬限拒绝未入队。

**Blocked by:** [06 EventTarget 与 Abort 组合取消](06-event-target-abort.md)、[09 Buffer 构造、文本与共享 backing](09-buffer-text-backing.md)、[16 nextTick 与可续接 Node 检查点](16-nexttick-checkpoints.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q23、Q29、Q30
**User stories:** US-071、US-072、US-074、US-075、US-076、US-078
**Contract coverage:** B13、B20、B22
**Acceptance coverage:** AC-M3-05、GX-05

## Acceptance criteria

- [x] Writable自定义核心hooks、字节/object模式、write/end/destroy及相应回调/错误/emitClose/autoDestroy/signal选项可在公开fixture运行。
- [x] 按Oracle验证同步/异步完成与write true/false、drain顺序；false表示接受数据，不能要求重试或把同步已排空强制改false。
- [x] 通用byte HWM为Windows16KiB/其他64KiB、object16；HWM与硬限分开，合法0不免除容量。
- [x] Stream对象128、每侧1MiB或256项、实例8MiB/4096项在修改/接收前检查；硬限同步RangeError/ERR_QAPLET_LIMIT，队列无新增，非core FAILED。
- [x] decodeStrings/defaultEncoding及声明编码参数、end与destroy的不同责任可验；取消/错误不伪装drain。
- [x] 队列/backing实际持有计入64MiB引擎堆，不额外扩大native16MiB/操作8MiB；迟到完成和关闭保留到真实退役，能力/类型随实装更新。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。


2026-11-27：从已接受源码 `6794aa3268ba963122a5d984cabb120471b0ddc1` 领取 22，分支 `codex/qaplet-m3-22`。预先封存的固定 Node v24.21.0 CJS/ESM 观察和 root 字节复核仍位于主工作区 `out/qaplet-m3/22-writable-exploration/` 与 `out/qaplet-m3/22-root-verification.json`；本票保留三个原始 fixture 的完全相同字节。普通 Windows red 使用由 Ubuntu 从 `672ccbb69f1f3b2a5d0aab20924d595ec164c61b` 供应的 APE `05d51bd30fc8f85a910d838fab836e32ed80f482dfbff3513b2b5e5ec46f1b85` 执行 `run --compat=node driver.cjs -- sync-hwm`，退出 1 / `UNSUPPORTED`。命令、输入身份与 stdout/stderr 见本工作树 `out/qaplet-m3/22-writable/red.json` 及 `red.*`。新增实现待当前冻结源码的 Ubuntu 供应、公开 CLI 差分和包外 SDK 验收，不提前记通过。


2026-11-27，独立分支的本地验收完成，根工作区的合并与接受仍按集成流程处理。干净供应源码为 `39691604afc26a42cbdeaa2c23590baca4436b7c`。Ubuntu 以锁定输入执行 `scripts/dev.py build-sdk --source-ref 39691604afc26a42cbdeaa2c23590baca4436b7c`，114 条供应命令完成，工作流和 SDK 收据均通过。主工作区证据索引为 `out/qaplet-m3/22-final-3969160/evidence-index.json`，SHA256 `204df2075b546c000e2eca202ada7fd9e248a80dd2629e67277235a17be3e31c`。SDK recipe、SDK 聚合、ZIP、CLI APE 身份依次为 `90e61033fa2986e22e7d8d0acda2c1b7e6f4f31f79b21ab07a48a0829a143606`、`628fb6fa496c97c49a59013c9baff22112cabc87609078147c3f2d4935a50857`、`9529383acc5ae4ec2ac3c3e2923b8dba01906f9781ac4d1ea205938589124047`、`0e7282709a9314d4547f35ba6f36ef2d2c474cec50c20eaca47a3fbaa8cbb20c`。本票没有 npm 输入。

Ubuntu WSL Linux x64 和 Windows x64 各执行 16 组 × CJS/ESM 展开的 32 份公开结果。固定 v24.21.0 原版和 Qaplet 消费相同的适配输入，均与封存的每份结果体逐字段完全一致。公共入口与结果输送由 [可复用 runner](../../../scripts/node_writable_acceptance.py) 从封存输入生成。结果写入本进程打开的逻辑文件，ESM 入口直接导入 `node:stream`；两种格式保留同一份逐字节用例体。原始驱动在早期产品上的实际失败单独保留。其数值 fd 1 映射和静态 ESM 导入 CJS 分别属于 30 和 14。普通报告为 `out/qaplet-m3/22-cli-linux-3969160/report.json` 和 `out/qaplet-m3/22-cli-c-win-3969160/report.json`。

两宿主的导出同一性、缺失方法、完整 CLI 矩阵与供应类型字节核对均通过。默认限额实测覆盖 Stream/Writable 混合构造的第 129 个对象拒绝、每侧 1 MiB／256 项和实例 8 MiB／4096 项，并在真实结算后重试。跨平台字节 HWM 与 object HWM 各由固定原版对应结果验收。前一普通供应件 `2309e59` 通过全部旧结果体，唯独在新增的裸 Stream 对象额度检查失败，保留在 `out/qaplet-m3/22-tracked-replay-2309e59-win/report.json`。已有 nextTick、Abort 和旧模式 eval 两宿主共十项回归通过。注册范围仍标 partial，包含带 `new` 的 Writable 构造和 Stream/EventEmitter 基类身份；旧式 pipe、其他流类和组合器仍没有提供。

包外纯 C 消费者在 Ubuntu 只用封存 ZIP 的公开头文件和静态库编译，通过后在 Windows 执行同一字节 APE。低限额下同步拒绝时 JS 队列和共享 backing 观测保持原值，Runtime 保持 OPEN。已发出 close 的未结算写入、主动丢弃完成函数的 hook 和共享 DataView backing 在实际占用期间继续计费；真实 stop 阻断迟到 timer 回调，close 后队列、backing、监听器和引擎字节回到零，经 quiesce 后 destroy。原件为 `out/qaplet-m3/22-sdk-c-3969160/report.json` 与上列 Windows 收据。单独的 Linux 受控引擎证据 `out/qaplet-m3/22-controlled-heap-3969160/report.json` 观察到可恢复的超额拒绝及随后真实引擎分配拒绝。迟到 stop 无法替换 MEMORY_LIMIT 首因，关闭清理完成；该条记录与普通差分等级分开。其余宿主和 64KiB guest 未执行。


2026-11-28，独立审查修复已并入精确接受根 `a554360913b784d06e1c70dcae92535f1d30a945`，复验源码 `b33574e7ef2673004b7c0111c9858f98d9414947`。按生成器重建共享能力表。20 对应的矩阵条目、供应中的进程类型及包外 C 原件逐字节核对通过，旧收据保留。SDK 两条旧目录项以接受根 Git blob 的原字节恢复，`eval-string-nul` 的 stdout 十六进制为 `6100f09f98800a`，`run-argv` 保留实参 `参数 空格`。两条公开 CLI 命令在 Linux 和 Windows 处理同一供应字节均通过。

`Writable` 类型在 `objectMode: true` 时选择对象写入重载。默认字节、显式字节类型和动态布尔选项保留安全的字节输入类型。使用 VS Code 随附 TypeScript 6.0.3、固定 Node v24.21.0 和封存 SDK 类型实际运行严格检查，`@ts-expect-error` 与正向用例全部通过。相同 fixture 对前一供应件的类型触发预期错误，包括对象模式自然调用拒绝和默认泛型漏检。

公开回放现在使用共享有界 regular-file supervisor，并在固定 Node profile 实测核对后执行。结果文件在所属进程组或 Windows Job 退役后才读取。默认额度 fixture 同时核对冻结源码、配方和 ZIP 成员；C 消费报告绑定供应收据、包、SDK、配方、公开头文件、两架构 archive、实际外部源码、helper APE 及两项运行 fixture。独立受控反例拒绝了旧供应报告、错配包、错配 SDK 和替代额度 fixture。Windows 另行观察到父进程退出后仍存活的受控后代被所属 Job 清理，迟到结果未出现。

同一包外 C 还在新的 Runtime 中直接 close 已有两个 held write 的状态，其中一个 hook 丢弃完成函数，另一个有尚未到期的真实 timer。close 前公开快照为 OPEN，归属资源继续计费；未经 request_stop 的 close、quiesce 和 destroy 均通过，计时器、操作、端点、helper 和引擎字节均已退役。Ubuntu 编译运行通过，Windows 消费同一 C APE 通过。普通回放两宿主各有 32 份固定结果匹配和 5 项追加检查，Windows 收据另外包含包外 C。单独的受控 Linux allocator／首因探针亦通过。

新版收口索引为 `out/qaplet-m3/22-review-final-b33574e/evidence-index.json`，SHA256 `90a3830493931bd6cb77259607947f89fad3b74dd501e9266c240dfb1291dbd8`。SDK recipe `2525f4bec3f51fde73d0298ab138a4a24c5dc0d929311df36627589c9cfdf6d7`，SDK `e873b449cf3709bef01f70bbc736cfbe202d8e7c3512610a9e89a0b4997d1949`，ZIP `7f45cd4b7175e481a828eab2343c6c7f5e69d72b4f25d7713a12b9ed4ba887cd`，CLI APE `66503c611bbdadf87b604481dbb5755b64b5625d0118c060754dbd0db532a99f`，包外 C APE `03278377f2fcf6a2d3861155b5833f47975a8de2d3a32393864b3640ddc5c4bc`。原 `3969160` 证据保留在原路径，结论继续绑定其原始源码和适用范围。此分支待根独立复审与集成。

2026-11-28，修复候选以 `0604fbaee30ffb89ebea2d533d24bc42a73bcecf` 为起点，合入集成基线 `9f11eeb` 后冻结供应源码 `66195190e0e8257b3a360a6e03de7f039919473d`。Windows 原件 `out/qaplet-m3/22-final-order-verified-red-utf8/` 记录固定 Node v24.21.0 在 `end()` 返回后发出同一个错误，再以该错误调用 end 回调。旧 `b33574e` 在 `end()` 内直接抛出。其包外 C helper 同时记录最后一笔在途写入的回调抛出后，空队列的 Stream 仍被计数。

同步 `_final` 的错误按 Node Oracle 的 nextTick 时机交付。异步完成保留 end 回调、error 和 close 的既有偏序。公开 fixture 覆盖两种完成时机和两种 `autoDestroy` 值，均在 `end()` 返回后安装 error 监听器。另测 `_final` 待结算时 Abort 的原始原因、迟到完成，以及关闭后写回调抛出时剩余 `writableLength` 为 2。

实际退役按 JS 持有核验。关闭后迟到的在途回调抛出时，空写队列归还 Stream 额度。仍持有的排队数据和 Stream 继续计费，包外 C 观测到 5 字节两项减少至 2 字节一项，实际 Runtime close 后归零。stop 和直接 close 的 fixture 记录所有禁止交付的 Host 回调尝试，并在两条路径完成后断言标记未置位。

Ubuntu 供应完成 114 条命令。Linux x64 和 Windows x64 各通过 44 项普通检查，包括 38 项固定 Node 结果匹配和同一包外 C APE 的退役检查。两宿主的监督进程全部回收。本票无 npm 输入。索引 `out/qaplet-m3/22-final-order-support-6619519/evidence-index.json` 封存供应、SDK recipe、CLI APE、纯 C APE、原始执行收据和旧版复现，SHA256 为 `5b257cc76899e9eb1d2f86065638c88e42a633ead4ef1eb49ffafc929369be29`。

同一 SDK 的独立 Linux x64 受控 allocator／首因 probe 和 Windows 严格 TypeScript 6.0.3 类型编译均通过，收据为 `out/qaplet-m3/22-final-order-controlled-6619519/report.json` 与 `out/qaplet-m3/22-final-order-types-6619519/report.json`。原 `b33574e` 证据仍由前述索引绑定原供应。其余宿主及 64 KiB guest 本次未运行。修复候选交回独立复审。

2026-11-28，声明本地范围通过独立复审与集成验收。候选 `8f916f2` 以 `5562c29` 无快进合入。主工作区的 1,059 项 SDK 配方输入与固定供应逐字一致，Ubuntu 预检、生成核验及 12 项能力合同通过。包外 C 补测在两宿主观察到 `_final` 待结算时 Abort 关闭后仍持有一个 Stream 槽，迟到完成后归零，并通过 close、quiesce 和 destroy。见[第 22 票合入验收](../validation-22-merge.md)。
