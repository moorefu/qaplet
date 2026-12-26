# P1 核对资格计划中的未执行应用回执

Status: needs-triage

规范审查指出，已选的 Application 若产生 `not_selected` 正向回执，`verification_evidence.evaluate` 将其标作可选失败。旧 main 已有此分类。正式执行指定 `--execute`，当前只有预览分支生成此状态。发行读者独立拒绝非全通过证据。

P9 已增加预览回执的阻断检查，保持实际应用失败的原归属。按 ADR 0015 区分未执行和实际应用断言失败。回归应覆盖已选应用未执行、选中且执行后失败、正常可选应用和独立负向回放。保持 Application 与 Core 分离，不把负向夹具计成产品失败。
