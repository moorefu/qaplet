# 41: 真实 Clack 配置向导

**What to build:** 完整原包图运行 text/confirm/select、重试/写配置/spinner；取消/Ctrl+C/EOF 不写最终配置并恢复终端。

**Blocked by:** [02 真实 npm 原包与离线依赖闭包](02-npm-offline-input-closure.md)、[13 包解析、条件与配置缓存](13-package-resolver-cache.md)、[14 ESM/CJS 双向互操作](14-esm-cjs-interop.md)、[18 活跃账本、总期限与 performance](18-active-budget-performance.md)、[27 异步文件与 FileHandle](27-async-files-filehandle.md)、[28 目录、元数据与文件变更](28-directory-metadata-mutation.md)、[31 util 与 console 实用闭环](31-util-console.md)、[34 readline 交互编辑与 keypress](34-readline-editing-keypress.md)、[35 保留信号身份的 CLI/SDK 路由](35-signal-routing.md)

**Status:** ready-for-agent
**Execution state:** completed
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q2、Q28、Q32、Q48
**User stories:** US-128、US-129
**Contract coverage:** B18、B23
**Acceptance coverage:** AC-M3-12、GX-09

## Acceptance criteria

- [x] 使用02完整六节点Clack原发布图，在真实文件resolver和固定Oracle上运行text/confirm/select、校验失败后重试、写配置与spinner。
- [x] 成功写出正确最终配置；取消符号、raw Ctrl+C/适用OS信号及EOF分别验收，取消不写最终配置。
- [x] 真实LinuxPTY/WindowsConsole覆盖Unicode/分块/emoji、resize/粘贴及所有退出路径恢复；prompt等待实际超过30秒仍合法。
- [x] Clack真实静态导入的FS/util/process/readline/TTY名称与对象身份均实现，即便不启用path prompt；按实际无output Interface、50ms/2列等用法运行。
- [x] 原包/全部依赖不改写，不执行安装脚本/使用假包或bundle替代resolver；真实身份探测受阻仍保持blocked，不通过虚假版本放行。
- [x] 正常/错误/取消后spinner/timer/监听/stdio/终端/native回到实际基线，保留原件、应用结果/副作用及未验平台，不将模拟输入替代真实终端成绩。
- [x] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [x] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。

2026-11-29，已从 `7b2de11` 在 `codex/qaplet-m3-41` 独立领取。原包图在 Linux 与 Windows 通过静态导入探针。Linux 的真实 PTY 已取得输入重试、配置写入和恢复终端的探索性对照结果。

2026-11-29，Linux／Windows x86_64 声明本地范围已接收。固定 Node 对照分别通过 9／8 项，同字节包外 C Host 在两端各通过 12 项。Windows 原生 SIGTERM 无适用场景，公开 SDK 的 SIGTERM 路由在两端通过。见[第 41 票合入验收](../validation-41-merge.md)。
