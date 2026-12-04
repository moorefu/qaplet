# Node 兼容按实例显式启用，process 的修改和退出限于应用

2026-11-06，用户在正式 M3 的 grill-with-docs 中确认 Q3/Q4：SDK 与 CLI 显式选择 Node 兼容模式，实例创建后固定，复用通用 Runtime/Loop；旧入口保持既有文件 ESM 语义。直接改变旧入口会重新解释既有 .js 文件与全局环境，因此采用显式模式承载新增 Node 全局对象、格式判定和包解析合同。

Node 兼容模式中的 env/cwd 修改保存在当前 Runtime，process.exit 结束当前 JS 应用，由 CLI 外层转换为进程退出，不能直接终止嵌入宿主；pid/platform/arch 等仍反映真实系统事实。该边界使应用可使用声明的 Node process 子集，同时保留宿主对进程生命和其他实例的控制；Q13 已确认 Node 路径消费者与子进程默认值使用当前实例视图，缓存及应用模型后续分别记录于 [ADR 0009](0009-node-module-cache-boundaries.md)/[0010](0010-node-application-and-active-execution.md)，具体退出钩子与信号继续细化，不能由本决策推导为已实现或完整 Node 兼容。

来源：[M3 设计 Q3/Q4](../../.scratch/qaplet-m3/design.md)。本决策保留 [ADR 0005](0005-m1-runtime-lifetime-boundary.md) 的 Runtime 生命周期边界；[ADR 0006](0006-m1-frozen-module-identity.md) 约定的旧文件 ESM 合同继续有效。

2026-11-07，Q31/Q37进一步确认：Node FS仅接受实例管理或明确映射的逻辑fd，失效fd不别名到后来资源，不承诺等于宿主OS fd；process使用真实Qaplet/QuickJS身份，不伪造Node/V8/addon ABI，兼容目标另行查询。该选择保留实例资源责任和真实来源，相关Node差异进入能力矩阵；真实包因身份探测受阻时保持blocked，不能靠虚假版本绕过。
