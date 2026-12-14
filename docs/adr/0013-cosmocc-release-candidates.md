# Cosmopolitan 固定发行包的选型与晋级

2026-12-14。M3.1 起，新候选优先取经明确批准的官方 Release。沿用 [ADR 0002](0002-pinned-build-inputs.md) 的固定输入及来源证明边界。[ADR 0004](0004-v15-platform-baseline.md) 中的 Actions Run 41169443573 和 Artifact 13031425078 仍是已验基线 A 的原件。B 通过 U04 后，才由其锁定的发行包替代上述普通构建输入。平台范围、原生优先、完整系统来宾补缺和镜像门禁保持不变。

v3 锁对 GitHub Release 和 Actions 原件分别登记来源。按来源校验仓库、上游提交、对象 ID、长度和 SHA-256，并核对实际 ZIP、组件和配方。Release 标签可移动，GitHub 元数据不能独立证明归档签名或 libc 源码映射。Nightly 仅供显式调查。下载失败、缓存损坏和缺件一律保留诊断，不自动换源。

候选只允许显式获取和受控验证。实际构建、宿主执行、断网复建和严格回读按[升级计划](../plans/qaplet-m3-dependency-upgrade-plan.md)分阶段进行。保留每次试验的锁与提交。撤回候选时使用 A 的完整检出和原始 ZIP。
