# 11 首次独立审查

固定 base `13b94a1356c05d76e4fcdee35007538de330d2db`、head `3b49aac5e8e264bd666d0115feec3d688e673fa3`。Standards/Spec 材料分别生成、验证后，由新鲜上下文独立审查；以下在两份报告收齐后聚合。原件与复现位于 `out/qaplet-m3/reviews/11-3b49aac/`。11 尚未获根集成验收。

Standards 一个 P1：CJS `open` 未带 O_NONBLOCK，FIFO 会在 fstat 常规文件检查之前阻塞 owner，违反既有 SDK 非阻塞打开规范。另有一个可选重复清理分支的 Fowler 判断。

Spec 四个 P2：regular-files Oracle 模式在 leader 退出后仍可能留下继承输出的后代，已记录的原件继续变化；输出大小仅作轮询杀进程阈值，1 KiB 限额实际保留了 2 MB，后续 read_bytes 仍读取完整大文件；realpath ENOMEM 被当作 MODULE_NOT_FOUND，未保持实际内存拒绝的核心首因；以点开头的裸请求被错误地作为相对本地路径执行。两个 supervisor 问题已在固定源码复现，后两项为静态确认。

新的独立修复实施者将基于干净交接 `a868889` 处理上述问题，保留原有 SDK、普通/受控消费和 root metadata 的独立身份。修复先建立公开 CLI/包外 C 接缝的 red，再改实现；原版 Oracle 测试工具的受控自测不签发产品支持。不得为通过关闭负测清除未知句柄、用进程退出冒充 SDK 清理，或放松既有输出/超时合同。修复后重新固定输入、供应与分轴复审。

## 修复后的 delta 复审

修复供应固定源码 `addd5d9ed320898322d825b16da2430fd2b4e7b3`，交接 `e798e28cf58e2b0e9fa8c65145cf9952e8e5d199`。以原审 `3b49aac` 为 base 重新生成、验证两轴材料；各轴只接收自己的前次报告，原件位于 `out/qaplet-m3/reviews/11-addd5d9/`。以下在两轴报告收齐后记录。

Spec：零新发现，四项原问题关闭。Standards：FIFO 规则违反已关闭，原清理分支重复仍只是可选判断；另发现一个 P2，`posix_group_live()` 在 `/proc` 不可用或检查出错时返回 None，调用方以布尔假值当作零后代，可提前终止仍在运行的后代并签发成功。应保持 unknown 与已知无后代的区别，无法建立完成事实时明确 supervisor failure。这是静态发现，没有据此声称 Darwin 或无 `/proc` 宿主实跑。

由新的独立实施者修正上述工具监督边界。既有产品 SDK 配方不含 `scripts/node_oracle.py`；若全部供应配方文件保持原字节，可复用 `addd5d9` SDK 产品，同时分别固定新工具源码并重跑适用监督合同和实际 Oracle 对照，不将旧 SDK 重标为新源码供应。配方若实际变化，则重新封存供应。现有 156 项回归、双平台四个包外 C 用例和受控 cleanup-incomplete 负测继续保留原身份。
