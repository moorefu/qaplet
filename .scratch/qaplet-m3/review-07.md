# 07 独立审查聚合

2026-11-18。固定base `cac92ede7da515a13473c96c6034c7f576435c4b`，候选head `705fbed9b4a9a570e079517c729ded8da35516c6`，实际普通供应源码 `29a23112b4a2256acb4200bb076826c5a388374c`。父规格原字节保留；07仍in_progress，08仍等待07。两轴报告收齐后才建立本聚合。

初次材料 `out/qaplet-m3/reviews/07-full-29a2311/` 的已验证1714个身份和原报告保留。根随后修正Windows对POSIX绝对路径的识别，独立新增 `07-full-29a2311-evidence-completion/`，没有覆盖旧packet/执行原件；补齐Ubuntu嵌套raw及删除临时路径的保留副本。新材料重新生成并验证两轴边界，根复核332配方、829冻结快照、5956文件身份及1564临时路径字节映射。两位审查者只收到各自轴的新材料，未交换另一轴或aggregate。

## Standards

零发现。最终原文 `out/qaplet-m3/reviews/07-full-29a2311-evidence-completion/standards-report.md`；初次零发现报告原样保留。审查者核对相同diff摘要、1673项原context不变、3869项新增材料，以及2016项consumer-input与冻结源的摘要一致。警告owner交付、实际IO数据责任、持有TLS执行者时的CLOSED/BUSY和真实退出/join屏障分别核对；静态审查未冒充新执行。

## Spec

一项P2：`src/node_process_view.c:459` 的POSIX TMPDIR/TMP/TEMP覆盖分支没有执行配置path_bytes上限。父规格单路径UTF-8 32KiB及B20定量预检要求适用，不能因为固定Node无此Qaplet限额就跳过。实际Ubuntu原版与供应产品均返回32769字节TMPDIR，确认产品遗漏自身预算。相同公开fixture、真实常规文件stdio、命令及raw保留在初次run的 `spec-probes/`；sandbox WSL不可见的失败路由不算产品成绩。

最终原文 `out/qaplet-m3/reviews/07-full-29a2311-evidence-completion/spec-report.md`。无其他可行动Spec发现。诊断Proxy安全差异按B20、Windows缺公共root时真实OS回退按B10成立；不推断未来票或未运行平台完成。

两轴分别为Standards 0 / Spec 1（最高P2），不跨轴重排。新的独立实施者修复POSIX规范化后的路径预算及公开边界/优先级用例，再以新固定供应与独立两轴delta复审接收；旧通过/失败均保留实际源码身份。
