# 40: 真实 Commander 文件 CLI

**What to build:** 原包完成参数驱动文件转换；缺参/未知参数/help/version/权限/路径/stderr/退出与重定向有实跑证据。

**Blocked by:** [02 真实 npm 原包与离线依赖闭包](02-npm-offline-input-closure.md)、[13 包解析、条件与配置缓存](13-package-resolver-cache.md)、[14 ESM/CJS 双向互操作](14-esm-cjs-interop.md)、[27 异步文件与 FileHandle](27-async-files-filehandle.md)、[28 目录、元数据与文件变更](28-directory-metadata-mutation.md)、[31 util 与 console 实用闭环](31-util-console.md)、[36 Node spawn 与托管直接子进程](36-spawn-managed-child.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q2、Q28、Q48
**User stories:** US-127
**Contract coverage:** B23
**Acceptance coverage:** AC-M3-12、GX-09

## Acceptance criteria

- [x] 使用02核验的原Commander15.0.0，以真实文件/node_modules解析运行参数驱动文件转换，不改原包import/manifest、不换假包/用bundle绕过。
- [x] 正确参数读取输入并写出预期转换文件，实际内容/路径/退出与固定Oracle同fixture对照，不仅stdout。
- [x] 未知/缺少参数、help/version、权限/缺失/非法路径、stderr/应用退出码与文件/pipe重定向均有正负case。
- [x] 真实静态内建导入含child_process即使场景不启用外部命令也能真实加载，不通过占位导出绕开；各使用API/选项在能力矩阵有对应case。
- [x] 当前Qaplet/QuickJS身份保持诚实；版本探测阻断则保留blocked/未完成，不能伪装Node版本或删探测路径。
- [x] Linux/Windows同供应字节验证Useful CLI适用本地场景，保留未跑正式平台；错误/取消后文件和native资源责任明确，不外推正式M3完成。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，第 31、36 票完成声明本地验收，本票的直接前置均已满足，可从集成分支领取。见[第 31、36 票合入验收](../validation-31-36-merge.md)。

2026-11-29，已从 `5d3944a` 在 `codex/qaplet-m3-40` 独立领取。原包文件转换的首个定向对照已通过。帮助和参数错误路径仍在验证。

2026-11-29，Linux／Windows x86_64 声明本地范围已接收。两端使用同一封存 CLI 与包外 C Host，复核原包行为、8 字节读取预算、错误字段、受控堆预算、清理责任与能力矩阵。见[第 40 票合入验收](../validation-40-merge.md)。
