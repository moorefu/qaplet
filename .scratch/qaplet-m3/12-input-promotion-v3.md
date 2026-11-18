# 12 Node candidate storage v3 selected 记录

当前仅 selected_pending_validation，不是普通产品／平台验收或已接收输入。v2 的固定提交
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
canonical 当前同为 selected，未提前 pin；普通 producer 必须拒绝 selected。

已定位的 v2 问题是 rejection_tracker 在已知 native quota 不足时申请24B记录，未尝试 calloc
即升级 MEMORY_LIMIT。完整受控 trace 与 root 重核在主 `out/qaplet-m3/12-native-quota-exploration/`
和 `out/12-native-quota-root-verification.json`。own `out/12-held-native-buffer-v2-red/` 的公开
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
这些是受控引擎 probe；还需 controlled SDK、持有 Buffer 修复、停止／关闭与新45/68等
适用回归后才可 pin，之后另行 ordinary matching supply。URL边界 GC 仅是临时对象实际
退役改进，不替代 native admission 的候选存储修复。
