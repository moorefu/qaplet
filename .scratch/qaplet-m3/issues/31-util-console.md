# 31: util 与 console 实用闭环

**What to build:** 已声明 util 和 console 五方法可用，格式/颜色/Promise 桥、文本硬限及真实 stdout/stderr 通道可验。

**Blocked by:** [30 Node 标准流与真实重定向](30-stdio-redirection.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q36、Q44
**User stories:** US-133
**Contract coverage:** B19、B20、B22
**Acceptance coverage:** AC-M3-07、GX-04、GX-05

## Acceptance criteria

- [x] 提供util.styleText/stripVTControlCharacters/format/inspect/inherits/promisify/callbackify，以及console log/info/debug/warn/error。
- [x] 同平台Oracle差分颜色/VT、格式与inspect、this/继承及声明Promise-回调桥行为；缺失API/选项保留自然形状或声明unsupported。
- [x] console实际stdout/stderr选择、输出内容、异步背压/断管/回调与取消责任通过真实重定向验证，不转调宿主全局console或系统Node。
- [x] 单次format/inspect/console UTF-8文本1MiB包含于JS堆；console另受Stream每侧/实例硬限，超限不静默截断，错误通道保留。
- [x] 普通应用格式化与SDK安全诊断区分，诊断不执行用户getter/Proxy/toString；实际分配拒绝仍核心失败。
- [x] 支持选项/类型/矩阵同源，不因util或console存在宣称额外方法完整兼容。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，从集成基线 `f737f13` 领取。固定 Node 在实际文件重定向下通过格式化与 console 输出分流的首份 fixture。公开对照的未实现结果保存在 `out/qaplet-m3/frontier-sdk-4330f46-31-oracle-red/`。

2026-11-29，`493513f` 的 Ubuntu 固定输入供应和双宿主本地消费证据已保存。Windows 真慢管道的参考调度差异单独留证。详见[实现与验证记录](../validation-31.md)。

2026-11-29，以 `f2443af` 合入并完成声明本地验收。`inspect.compact` 的布尔值及 `0` 可用，其他数字以 `ERR_QAPLET_UNSUPPORTED` 拒绝。固定供应 `ef332b1` 在两端各通过六项包外运行，Windows 慢管道的 stdout 字节匹配和 stderr 调度差异均已保留。见[合入验收](../validation-31-36-merge.md)。
