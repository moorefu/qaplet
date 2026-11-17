# 05 首次独立审查

固定 base `5dec743a8572da4ead79baa0bcf83afa592231a1`、交接 head `a1dab565341a346a4ce19997262c1d427d985a91`；供应产品为 `6d885a8013cf81dc5ce21fac631e968a70cf8d64`。两轴 packet 分别生成、验证，由新鲜上下文审查；以下在两份报告收齐后聚合。原始报告、同 fixture 反例和命令位于 `out/qaplet-m3/reviews/05-6d885a8/`。05 暂不签发合入。

Standards：零文档规范违反；一个低优先级 Fowler 判断，首次警告提交与后续重试重复端点查询及 owned-write 提交逻辑，可在保持各自错误政策的前提下提取具体内部函数。持有执行者的负测按实际 TLS gate/join 核对，未将 CLOSED 当作物理退役。

Spec：两个已复现问题。P1 为警告队列接收后续 payload 时仅计原生总额，未预留 operation-data 子额；公开 C 配置 4096 字节，实际可在 pump 前接收并最终输出 4320 字节。P2 为 removeAllListeners 遍历正在被通知回调修改的数组，重入移除后将 undefined 交给 removeListener；固定原版 Node 成功，供应 Windows CLI 抛参数错误。初始 stdio 路由拒绝单独保存，未用作产品反例。

根的完整本地检查运行 513 项、239 项显式 skip；648 个捕获文件与交接 head 原字节一致。26 个输出原件已逐文件验证并保留在 `out/qaplet-m3/05-check-6d885a8-retained/`，映射为 `05-check-retention.json`。供应、分发与 Windows 消费摘要复核入口为 `05-receipts-6d885a8.json`，不改变各原件源码身份。

由新的独立实施者处理上述两项行为修复，并处理或说明可选重复逻辑判断。修复应在队列接收时预留共享数据子额，保持向 IO 的唯一所有权交接及实际物理退役后释放；普通额度拒绝回滚本次监听且实例可继续使用。remove-all 修复须覆盖通知中的再次移除/新增，依据同一原始 Oracle fixture 保持具体顺序。修复后固定新输入供应、跨平台消费及分轴复审；旧 016/6d 原件保留各自结果。
