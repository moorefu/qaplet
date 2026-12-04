# 07 独立审查聚合

2026-11-18。固定base `cac92ede7da515a13473c96c6034c7f576435c4b`，候选head `705fbed9b4a9a570e079517c729ded8da35516c6`，实际普通供应源码 `29a23112b4a2256acb4200bb076826c5a388374c`。父规格原字节保留；07仍in_progress，08仍等待07。两轴报告收齐后才建立本聚合。

初次材料 `out/qaplet-m3/reviews/07-full-29a2311/` 的已验证1714个身份和原报告保留。根随后修正Windows对POSIX绝对路径的识别，独立新增 `07-full-29a2311-evidence-completion/`，没有覆盖旧packet/执行原件；补齐Ubuntu嵌套raw及删除临时路径的保留副本。新材料重新生成并验证两轴边界，根复核332配方、829冻结快照、5956文件身份及1564临时路径字节映射。两位审查者只收到各自轴的新材料，未交换另一轴或aggregate。

## Standards

零发现。最终原文 `out/qaplet-m3/reviews/07-full-29a2311-evidence-completion/standards-report.md`；初次零发现报告原样保留。审查者核对相同diff摘要、1673项原context不变、3869项新增材料，以及2016项consumer-input与冻结源的摘要一致。警告owner交付、实际IO数据责任、持有TLS执行者时的CLOSED/BUSY和真实退出/join屏障分别核对；静态审查未冒充新执行。

## Spec

一项P2：`src/node_process_view.c:459` 的POSIX TMPDIR/TMP/TEMP覆盖分支没有执行配置path_bytes上限。父规格单路径UTF-8 32KiB及B20定量预检要求适用，不能因为固定Node无此Qaplet限额就跳过。实际Ubuntu原版与供应产品均返回32769字节TMPDIR，确认产品遗漏自身预算。相同公开fixture、真实常规文件stdio、命令及raw保留在初次run的 `spec-probes/`；sandbox WSL不可见的失败路由不算产品成绩。

最终原文 `out/qaplet-m3/reviews/07-full-29a2311-evidence-completion/spec-report.md`。无其他可行动Spec发现。诊断Proxy安全差异按B20、Windows缺公共root时真实OS回退按B10成立；不推断未来票或未运行平台完成。

两轴分别为Standards 0 / Spec 1（最高P2），不跨轴重排。新的独立实施者修复POSIX规范化后的路径预算及公开边界/优先级用例，再以新固定供应与独立两轴delta复审接收；旧通过/失败均保留实际源码身份。

## 最终修复与实际数值组合复审

独立修复最终候选 `67a7f0307fee07856424c4f6216a3162211703d9` 包含已接收10及最新主b797；普通供应源码 `7e1a035c239e83d17d0e0eb85ff2dfc1fc059dc5`。根复核348项recipe在候选raw/Git、产品Git与冻结字节相同，853项完整快照同时匹配产品Git，10661项文件身份通过。供应配方 `ce8436c16a3b0d6a946008c22cd0880148c4d8c54e00e2fe697be4a8136ac2d6`，SDK `8c157e51d603daf1018c154bebfd82eb2fe301e01b2ec654e0b9c55450a8c647`。新两轴packet位于 `out/qaplet-m3/reviews/07-tmpdir-union-7e1a035/`，分别生成/验证后派给fresh reviewer，仅提供各自历史轴报告；本段待两份新有效报告收齐才更新。

**Standards：零发现。** 原文 `standards-report.md`。POSIX与Windows均在规范化选中路径后检查UTF-8字节；公开默认/低额、Unicode、优先级和拒绝恢复测试充分，STOP_REQUESTED保留请求接受边界。警告owner交付、endpoint结束、IO数据、helper退出/join及native quiescence分别核对，持有执行者时CLOSED保留额度，WAIT_TIMEOUT/BUSY不签发清理成功。静态判断与供应执行证据分开，未新增产品运行。

**Spec：零发现，原P2关闭。** 原文 `spec-report.md`。`node_process_view.c:459` 在返回规范化覆盖值前执行配置上限，公开32KiB/512字节正负边界、尾分隔符、UTF-8、优先级、env不变和恢复满足原要求。停止请求与owner完成分离；持有执行者负测在实际成功join前保留所有权。诊断Proxy安全与Windows真实OS回退仍按B20/B10成立；数值NaN明确partial为已接收10基线，不推断新一致性。审查者另外以不变公开cwd fixture重放固定Windows原版/供应CLI，两端通过，原始常规文件日志保留 `spec-probes/`。

实际新组合两宿主process29/32、capabilities19/20、Buffer包外C1/1、process Oracle22/22、Buffer文件29/29及冻结检查通过。早期618 C测试错误期待请求后立即STOPPED，原失败保持失败；更正STOP_REQUESTED的fixture随7e1重新冻结/供应，未改产品来迎合测试。其余生成检查失败路由及旧29a更广profile均保留原源码身份，不重签。最终两轴Standards 0 / Spec 0，交新鲜merger合入后再记录本票completed与08解锁；父M3与正式平台/耐久/64K/发布门禁仍未完成。
