# 09 首次独立审查

固定 base `074506eb1f704569abf6c97192bb884e9c836156`、交接 `7f1cd9f476eea52a6b88d51b8672bf38b69ef19e`，实际普通供应 `d9577e23080cfdf0724bf3b9849d2f2e101bb107`。两轴 packet 分别生成、根验证后派发新鲜上下文；各轴只读取本轴与公共快照。以下在两份报告收齐后聚合，原件位于 `out/qaplet-m3/09-review-handoff-7f1cd9f/`。本票暂不签发根验收。

Standards：一项 P2 文档规范违反，零启发式建议。TextEncoder/Decoder 的 encode、encodeInto、decode 和 fatal、ignoreBOM、stream 在类型生成器中硬编码，但能力 matrix 只登记构造器；违反 ADR0012 对 method/option 单一能力源及查询/类型一致性的要求。需登记实际方法、选项及已选 labels，并由相同源生成或验证类型与查询。

Spec：五项已确认公开差异。四项 P2 分别为 slice/subarray 重复转换 start，UTF-16LE 高代理项加奇数字节尾部错误地产生两个替换符，空 concat 列表仍采用指定总长分配，以及 Uint8Array 自有 length 属性使 from 的逐项复制掩盖原版 typed-source 越界错误；一项 P3 为 TextDecoder.decode 拒绝函数形式的 options，而原版接受。五个原始公开 fixture 在固定 Node 均退出0、封存产品均退出1，普通用户 Windows regular-file stdio 原件位于 `spec-probes/regression-report.json`。早先 sandbox 启动空输出超时不作为产品失败证据。

根复核232个配方文件在工作树/Git/冻结供应字节一致，631份按轴上下文快照摘要正确。已有两平台九项公开 fixture、同字节包外 C、engine45 的通过保留 d957 原范围；loop 首次67/68失败仍保留且原因未知，精确用例重放和完整68项重跑通过不等于解释首次失败。受控 engine-storage observer、输入选择/晋级、旧回归与普通最终供应保持各自输入和执行身份，未据静态检查或两次重放签发正式 M3。

新鲜修复实施者将在已接收06的集成基线上整合本候选，修复上述两轴问题，保留共同资源/原生分配与实际退役责任，然后固定新的普通组合供应和复审材料；不得将旧成绩改写成新源码成绩。10继续等待09，07的全process实现独立推进。
