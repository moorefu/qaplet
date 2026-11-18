# 12 Node candidate storage v3 输入晋级记录

下述 selected 供应和定向验证通过后，canonical 仅将 state 晋级 pinned；这不是 main 已接收
或普通产品／完整平台验收。v2 的固定提交
`7ad118d7acd8cfe7f0d972f36270346c3b3afde0`、缓存、供应与原来的红／绿记录保持原值。
原 v2 source lock 保存于 `third_party/quickjs/history/source-before-m3-node-candidates.lock.json`。

新增第五项 `0005-node-rejection-candidates.patch` SHA
`39038a86658cd4803f75db6cd1c10531b774247858aadb3708965a138b0b42cf`；
patchset `282cdbfd305c811238ac5f2bafc5960dfb4348f33f7972dff48a75040ec3d10a`，
patched source inventory `808f3262849f9cd5351a41f4a839d6524941580ff2ae10381ff20981297abb8a`。
新主物理缓存 `.cache/quickjs/2833510432045f72915919cef680ba59e5153b16-282cdbfd305c8112/source`。
原 Commit／Tree／upstream 及前四项 overlay 不变；完整 verified Git objects 重建 pristine，
全 upstream 对比后顺序应用五项 patches，再验证109项 patched inventory。

候选 `toolchains/m3-12-node-candidates-v3.lock.json` input_id
`ec399c55a061f9ec09b18a8bc682f38ebb77b6fcb054cc634c82eacb000dc0a5`。
该候选仍保留 selected；canonical 现在 pinned，input_id 保持相同。历史 selected producer
报告不改写为 ordinary；新的普通 producer 仍须从精确新提交匹配供应。

已定位的 v2 问题是 rejection_tracker 在已知 native quota 不足时申请24B记录，未尝试 calloc
即升级 MEMORY_LIMIT。完整受控 trace 与 root 重核在主 `out/qaplet-m3/12-native-quota-exploration/`
和 `out/qaplet-m3/12-native-quota-root-verification.json`。own `out/12-held-native-buffer-v2-red/` 的公开
持有 Buffer 配对为 caught PASS／相同 unhandled MEMORY_LIMIT 红；Host零参数快照已证明
live backing与 import 前不足的 native headroom。不能将其表述为“双红”或真实 calloc NULL。

新队列链接属于只为 Node Promise 分配的扩展 engine storage，随 Promise 发布前计费；
reject／handled／drain 无新增存储、无隐藏候选数 cap、无丢弃候选。候选持有一个外部
Promise root，保持 FIFO；handled 和内部已消费 module runner 同时退役 root。Context owner
受 engine GC mark 约束，清理只释放 C 引用；Runtime 销毁也清所有剩余候选。SDK 在用户
Promise 创建前固定开启 Node 策略，checkpoint 按真实候选分类；旧模式 callback／记录路径不变。

own `out/12-engine-candidates-v3-asan-retained/` 保留新输入 C/H 与四组 probe 原始输入，
覆盖 FIFO、handled 移除、多 Context 隔离、undefined 原因、GC root 保留／实际堆退役、
拒绝／clear 时零余量堆、真实 Promise 创建堆拒绝、Context／Runtime cleanup、旧 tracker、
内部 module handled／user unhandled、既有 exact compiler 与 storage observer。
这些是受控引擎 probe。精确 selected 源码 `53cf1f56bd7e0a91f659361c99ea2d06bae5f912`
的完整 controlled SDK 已通过，主工作区 `out/qaplet-m3/12-v3-controlled-sdk-53cf1f5/`：
recipe `f92ebc2c10fd9479f9a077b5e79ae8fb11e544a4200315906ca3d09c7d85c754`，
SDK `c94f00cbc41a66f1bb817a26dbe85728ab2c4a8d5417a4897daa7cd244c7962e`。

独立 fresh validator 对该冻结输入在 Linux／Windows 各实际通过 engine45/45、loop68/68、
每 profile1000生命周期、held executor 负向及真实 Unicode raw 两案。主工作区
`out/qaplet-m3/12-v3-engine-regression/evidence-index.json` SHA
`e4f86a9790db6f0edd659910ac717b35ee9bd4c1a43f3a5c8e138793ad1ed18e`；
root `out/qaplet-m3/12-v3-regression-root-verification.json` 重核2783唯一文件通过。该记录只覆盖
精确53cf源码／282cdbfd输入；后续 typed URL guard 和格式警告变更不继承其源码验收。
这些新源码已由精确 `1d95ae86d019f5a352528e28f50f9edb06375e01` matching controlled
供应单独验证：主工作区 `out/qaplet-m3/12-v3-controlled-sdk-1d95ae8/`，recipe
`41b341d56505ce96b695d2010693a945a44308cb3d0383b05cc9dba70630e6b0`，SDK
`04d3293d1ef53f04f7a6e054369962a4d40c9efa711ce0f4cabf9e9258bcedd5`。
`12-v3-final-controlled-cli-{linux,windows}` 各25/25；`12-v3-final-controlled-c-linux`
28/28、Windows26/26。公开 C 覆盖实际持有 Buffer 的捕获／未处理配对、实际 malloc／calloc
拒绝、原生路径分配失败、stop／pending close、warning admission／无 JS 清理／独立持有
executor 的 CLOSED、BUSY、实际释放，以及 POSIX 满／断管的停止、期限和首因诊断。
FILE／Windows canonical close 的 unknown ownership 负向保持持有责任，不宣称 quiescent。

真实 OS 为 Linux6/6、Windows junction2/2；Windows 文件 symlink 权限不足仍 not_run。
controlled loader href 原型改写配对保留 Qaplet exit0／Node exit1 原件，并单列差异；不计
普通 parity。完整新普通供应、普通定向和旧模式回归继续另行记录。URL边界 GC 仅是临时
对象实际退役改进，不替代候选存储修复。
