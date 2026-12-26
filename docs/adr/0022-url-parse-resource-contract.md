# 0022 URL Parse Resource Contract

状态：Accepted for M4.5 compatibility work

日期：2026-12-20

## 决策

`node:url.parse` 使用 Runtime 当前生效的 `path_bytes` 值作为一次调用的 URL
总输入预算。默认值为 32 KiB。

预算覆盖经过 USVString 规范化后的完整输入，包括协议、认证信息、主机、路径、
查询串和片段。实现只对完整输入执行一次预算检查。pathname、query、fragment 和
auth 不各自重新套用同一个上限，也不允许通过分别限制组件来扩大总预算。

这项决策保留现有资源安全边界，同时消除“路径上限是否适用于 query”的歧义。它
不承诺 Node 对超出预算的 URL 继续解析。超出预算统一抛出 `ERR_QAPLET_LIMIT`。

## 计量与所有权

- 输入预算只计算本次调用的完整规范化字符串。
- 解析结果对象和临时解析图继续计入 Runtime、引擎和 Native 资源预算。
- 解析结果不会建立进程级或 Runtime 外部根。
- 失败路径必须释放临时值，不能留下可达的解析图。

## 验收

边界合同覆盖 0 字节、1 字节、32 KiB - 1、32 KiB、32 KiB + 1，以及超大
query、fragment 和 auth。协议相对 URL、opaque URL、`mailto`、认证信息、空
query 和空 fragment 继续由语义夹具覆盖。

源码、QJB 和 APE 必须对同一输入返回相同结果。未完成产品重建前，Node bundle
级测试只能证明生成 JavaScript 的行为，不能晋级为 QuickJS 或产品制品证据。

## 兼容性影响

短 URL 和 `proxy-from-env` 使用的 URL 继续可用。超出 32 KiB 的历史调用可能从
Node 的成功结果变为 `ERR_QAPLET_LIMIT`。这是既有 Qaplet 资源合同的明确化，
没有扩大默认资源上限。
