# 第 22 票 Writable 独立复审

集成基线为 `a554360913b784d06e1c70dcae92535f1d30a945`，完整候选为 `0604fbaee30ffb89ebea2d533d24bc42a73bcecf`。Standards 和 Spec 各自读取已核验的 packet，存于 `out/qaplet-m3/reviews/22-continued-0604fba/`。普通供应源码 `b33574e7ef2673004b7c0111c9858f98d9414947` 与候选只差票据记录。根复核了验收索引及 15 个原件的长度和 SHA-256。

## Standards

- 销毁后，若在途写入结算时用户回调抛出且应用捕获，`src/node_stream.js` 的 `#afterWrite` 可能跳过队列清理和对象退役。需核对保留队列的实际持有与公开可观察状态。
- `tests/native/sdk_node_writable.c` 的观测器对禁止的 `observe(11)` 返回错误时未记录尝试。补充持久标记，以便 stop 和直接 close 即使抑制错误也能检出交付。
- 两处队列槽和 payload 释放逻辑重复。C 与 JS 之间以枚举顺序传递操作编号。这两点为维护判断。

## Spec

- `autoDestroy: false` 时，`src/node_stream.js` 在登记 `end` 回调前同步发出 `_final` 错误。未安装 error 监听器时，该分支还会同步抛出并丢失回调，涉及 B13 偏序和 B20 错误通道。
- 公开 fixture 应覆盖该选项组合，并核验 `_final` 待结算时的 Abort 与收尾。回放报告中的 C 验证可为 `not_run`，类型条目只核对声明摘要。正式验收需同时核对独立包外 C、受控分配故障和实际类型编译证据。

## 公开复现

Windows x86_64 使用固定 Node v24.21.0 和 `b33574e` 的 Ubuntu 供应 APE。`.cjs` fixture、进程退役记录及输出保存在 `out/qaplet-m3/22-continued-observations/`。

- `final-error.cjs` 的固定 Node 在 `end` 返回后发出原始错误，随后回调收到同一错误。Qaplet 在返回前发出错误，回调收到同一错误。两端都以退出码 0 结束。
- `final-order.cjs` 的成功路径在两端一致。
- `destroy-queued.cjs` 在两端都观察到 close 时 `writableLength` 为 5，随后在途回调抛错且由应用捕获，结算后剩余长度为 2。剩余长度的公开行为一致。Qaplet 原生计量与 Runtime 实际关闭的边界仍需用包外 C 核验。

候选继续处于复审修复。修复后供应与定向重跑使用新产品身份。
