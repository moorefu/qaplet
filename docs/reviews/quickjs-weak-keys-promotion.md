# QuickJS 弱集合补丁的输入晋级

维护者批准在 Bellard QuickJS [05ea3cca](https://github.com/bellard/quickjs/commit/05ea3cca30c3219fa6fa279ddddad37bb1b6c40f) 上维护第 17 项补丁。Cosmopolitan 5.1.0、SDK ABI 1、编译配方和前 16 个补丁保持原样。这里登记普通生产输入。主线合入、正式供件和发行资格仍分别需要独立验证。

## 来源及边界

[上游问题 #682](https://github.com/bellard/quickjs/issues/682) 的长期存活 WeakMap 和 WeakSet 持续加入临时键。自动清理会摘下死键，却留下已删除记录。新增键一直追加到末尾，最终可能耗尽记录数组的内存预算。

[补丁队列](../../third_party/quickjs/patches.json) 的第 17 项是 [0016-compact-dead-weak-keys.patch](../../third_party/quickjs/patches/0016-compact-dead-weak-keys.patch)。在获取新记录指针前，若弱集合数组已满且删除数满足既有阈值，先压实并重建索引，保留现有容量。GC 清理回调不增加分配。显式删除、清空和普通集合保留原有逻辑。曾有大量存活键的集合仍可保留历史容量，值回指键的环另行处理。

| 输入 | SHA-256 |
|---|---|
| 上游源码清单 | `32c9af545dbb7009d5ddf9446963908e913b2f96d5646be458783edb0ce511bd` |
| 原始 quickjs.c | `1479ca4ee2a4d768343297938c18f07e2b46da8c4cf446635c1d7635976f9e72` |
| 第 16 项之后的 quickjs.c | `1032ad938c405d12e45cce3907a49f021e88955e61bf409466e1c7e12b98145f` |
| 第 17 项补丁文件 | `7b9bc43b55571d6bebb927547da317134126537bf114606930e1317aa761ec8b` |
| 第 17 项之后的 quickjs.c | `d48bd373d5cad4bbceec7003ab06cff995b8b66e4ca5017749b9a9a91a275d52` |
| 新队列清单 | `074d197335f2ad057d34d05d760e5f678c6e46e49968a484d7eb328b19dd5355` |

## 可重放身份

| 锁 | SHA-256 | input_id |
|---|---|---|
| [C2 候选](../../toolchains/quickjs-05ea3cca-c2.lock.json) | `35cceacc486d6a292d39d3f9f17dc1ec6cb4861f91d6c97565773a693d7238cb` | `fb84bf2e5c518492773bc043ab96d6f675651791665f87652e87fefe0ed3add4` |
| [C2 正式](../../toolchains/history/quickjs-c2-qaplet.lock.json) | `74217a958f7b7129f0d505eb0fa9e2478c5d226b6535ff49da3ef345e3d10c6c` | `23a0518b80490acad93a67c0f9052f55ce2c7a4ae7b7acb12ba26cccc8ffcbb3` |
| [弱集合候选](../../toolchains/quickjs-05ea3cca-weak-keys.lock.json) | `00e8db8120a9a81f303a2a138d04e25b006d0d1edf61404e5d725ff661eef936` | `75f0ec223728f77536acfb0f96481da37b8e3462ca57c47fa7b8c53c11365e6d` |
| [弱集合正式](../../toolchains/qaplet.lock.json) | `5c2c2e112a8d55ee3bd27960427e9b51fa50bcb7215b79a1a2ee10776708f59e` | `269269160965251d3e5df9371b1d5111b4ef6f9ef67b5ad8f4d59bf5d49f2df6` |

弱集合候选源码提交 `34fcf1b6a589eb9184456ae5edd8fc9d1dfe8ab0`，树 `3bc5ff50944548a16c250a7c29ca40c94ad541b0`。独立 Ubuntu 选定输入审计、来源核验、Network + Installer 构建及 WeakSet、WeakMap、Buffer 三个正常 GC 样本各 250 万次完成。该次 CLI 的 SHA-256 是 `7be097a8aead7287a4f67eb649a200c40c42e942ee40d70186bc9cfb3c27de9c`。包含原始失败和成功重建的本地回执索引 `probe-sums.json` SHA-256 为 `34cb766712ff5d449ef2fbb80d5bc48be0596ed2516601cf8807dfcb71eea6c9`，有效构建记录为 `build2.json`，源码核对为 `source2.json`。

晋级仅把选定锁状态改为 `pinned` 并写入独立的 `selection.promotion`，其中 `local_validation_sha256` 绑定上述索引。该记录不授予执行权限，也不继承 C2 托管资格。普通 Ubuntu 检出不设置候选授权变量，执行 `python3 scripts/input_lock.py audit --report out/pinned.json` 和 `python3 scripts/dev.py check`。重新构建并核验当前产品、双架构 SDK 和历史 QJB。正式资格以本次新输入的独立平台回执为准。

[输入合同](../../tests/contracts/test_input_lock.py) 使用隔离副本回放旧 [C2 源清单](../../toolchains/history/quickjs-c2-source.lock.json) 和 [旧队列](../../toolchains/history/quickjs-c2-patches.json)。当前迁移入口仍只能生成选定锁。跨代授权、旧锁搭配新清单、正式输入附候选授权以及变更晋级字段都应被拒绝。

## 回退与退役

回退时用新提交整体撤销弱集合补丁、元数据、晋级锁与对应回归改动，保留无关变更。核对回退后锁与基线 `68b2c7c73f2558eb6a60c419cc8e73ea23edb949` 的 C2 正式锁字节相同，重新执行普通验证。该路径会恢复死键累积的已知限制。监听器修复可单独保留。

上游纳入等价修复后，在隔离副本去掉本补丁，复验受限堆下临时键增长、存活键、显式删除、重入、内存不足恢复、强集合顺序、SDK 和历史 QJB。通过后再按新来源、补丁顺序及配方建立独立输入和资格记录。
