# 29: 文件 Stream 与 fd 所有权

**What to build:** 路径/FileHandle/已有 fd 文件流可运行，autoClose/emitClose、短 I/O、在途关闭和 HWM 差异可验。

**Blocked by:** [22 Writable 背压与有限队列](22-writable-backpressure.md)、[23 Readable 消费、解码与迭代](23-readable-decoding-iterator.md)、[27 异步文件与 FileHandle](27-async-files-filehandle.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q30、Q31
**User stories:** US-089、US-090、US-093、US-094
**Contract coverage:** B13、B14、B22
**Acceptance coverage:** AC-M3-05、AC-M3-06、GX-03

## Acceptance criteria

- [x] 路径与FileHandle声明的读写流工厂、现有fd/handle重载可对真实文件运行，并与公开Stream组合。
- [x] 默认autoClose=true/emitClose=true，autoClose=false由调用者关闭；高层已有fd责任不被文件流/整文件API混淆。
- [x] fs.ReadStream HWM64KiB及声明encoding/flags/mode/position等选项、短I/O/cursor、EOF和部分错误按Oracle验证。
- [x] 关闭/销毁/Abort与在途读写竞争、FileHandle.close等待及error/close/callback偏序可验，逻辑完成不提前免除物理资源。
- [x] fd64、Stream128及每侧/实例队列、8MiB操作/native16MiB/JS堆实际归属同时限制，native64KiB块不凭空增加JS回调。
- [x] stop/FAILED/close后不运行用户清理，迟到I/O不会命中新fd或Context；未选custom fs/windowsHandle/WebStream不加入。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-28，第 22、23、27 票已完成声明本地验收。从 `cdc630d` 在 `codex/qaplet-m3-29` 的独立工作树领取。首个纵向切片验证读取真实文件的关闭顺序、64 KiB 高水位和已有描述符的所有权。

2026-11-29，含 FileHandle Promise hook 与物理关闭修复的 `032c6b2` 通过双宿主和 held FIFO 复验，以 `5285d54` 接收。与固定 Node 的差异绑定到能力矩阵，见[合入验收](../validation-25-29-merge.md)。
