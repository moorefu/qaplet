# 第 21、23、27 票候选复审

2026-11-28，从集成基线 `041eb7c003273d69a7cfc3257ab5dbd62b016d9b` 比较第 21 票 `6883c40`、第 23 票 `1e58c9c` 和第 27 票 `e84aa6a`。独立 Standards 与 Spec 材料均通过核验，原件保存在 `out/qaplet-m3/reviews/continue-041eb7c/`。

## Standards

- 第 21 票 [P3] `src/node_process.c` 的枚举顺序与 `src/node_exit.js` 的数字分支绑定，修改枚举可能误派发退出或异常钩子。已复核真实 worker 持有期间的 close、BUSY、释放和最终 quiesce。
- 第 23 票 [P2] `Readable.read()` 在更新队列前提交原生账本，随后的 `splice` 可以调用 `Array[Symbol.species]`。公开反例中，首次读抛出应用安装的 getter 错误，第二次读报 `Invalid stream accounting`，队列长度仍为 3。固定 Node 依次读出 `a`、`b`，长度为 2、1。
- 第 27 票 [P2] 整文件读把额度不足与实际 `realloc` 失败合为一个分支。后者已记录 `MEMORY_LIMIT`，仍可发起一字节 EOF 检查并阻塞在 FIFO。现有 `calloc` 注入未触达这条路径。
- 第 27 票 [P2] 常规逻辑描述符的同步调用可越过已接收的异步操作，`closeSync` 也可能在物理关闭仍待执行时返回成功。需明确共享游标和混合同步／异步关闭的公开合同，并覆盖实际退役。

## Spec

- 第 21 票 [P3] 异常事件能力仅有 `all/not_run` 条目，缺少与本地执行范围绑定的证据和修复用例。
- 第 23 票 [P2] 解码前将原始输入加到已保留文本的字节额度，导致第二次推入同一 1 MiB UTF-16LE backing 被拒绝。公开对照中，固定 Node 保留 1,048,576 个 UTF-16 单元，Qaplet 以 `ERR_QAPLET_LIMIT` 拒绝第二块并保留 524,288 单元。解码队列应按保留文本和待解码数据计费，输入 backing 受独立额度约束。
- 第 23 票 [P3] 固定 Node 可直接调用 `Readable(options)`，候选抛出 `TypeError`，能力仍声明 callable。本地能力证据也待绑定。
- 第 27 票 [P2] 公开字符串 `fs.write` 对未知编码同步抛错，对奇数长度十六进制回调成功且写入 0 字节。固定 Node 对前者以 UTF-8 写入并回调，对后者同步抛出 `TypeError/ERR_INVALID_ARG_VALUE`。应核对等价的 FileHandle 重载与 Promise 错误通道。
- 第 27 票 [P2] 未知长度的整文件读按整块增长缓冲。在剩余操作数据额度低于块大小时，即使全部 FIFO 数据可容纳，也可能消耗一个字节后报超限。应以实际剩余额度增长，并核验可容纳的短读和真正超限。

## 原件核验

从三份冻结供应重新计算 Git 配方、原始配方、分发成员摘要及 ZIP CRC。第 21 票核对 1,064 项配方、863 个 ZIP 成员、60 份索引报告与 10,887 个索引文件。第 23 票核对 1,073 项配方和 870 个 ZIP 成员。第 27 票核对 1,066 项配方、865 个 ZIP 成员与 74 个索引文件。

附加对照在 Ubuntu 22.04 WSL x86_64、4 KiB 页运行，使用已封存 APE 和固定 Node v24.21.0。第 23 票原件为 `23/encoding-and-lifecycle-*.json`、`23/array-species-*.json` 与 `23/decoded-budget-*.json`。第 27 票原件为 `27/callback-v2-*/result.json`。对应候选目录各含 `producer-audit.json`。
