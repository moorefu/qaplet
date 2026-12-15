# C1 候选静态审查汇总

审查链依次为 ebf883f3 → 17af0a1b → 9b88f825 → 8f432df0 → 4ec3f1e3。各次材料分别在 out/reviews/m32-<前八位>/standards 和 spec。各轴只审固定提交的包，未把测试执行作为审查结论。

## Standards

### 17af0a1b

硬性违规未发现。toolchains/qaplet.lock.json 保留 selected_pending_validation，六个工作流均传入固定分支和独立摘要。

- Primitive Obsession。src/node_buffer.c 的 JS_NewCFunctionData(c,guard,i ? 0 : 1,i!=0,2,data) 用位置同时决定形参和类型。可显式声明。
- Primitive Obsession 和 Duplicated Code。src/node_files.c 的 int destination 及 1/0 隐藏读写方向。两处异步回填重复取地址、memcpy 和释放引用。
- Shotgun Surgery。六个工作流重复分支和 6d6e12c4 摘要。可从独立核准的配置生成，保留逐字核验。
- docs/development.md 仍称普通 make check 无需授权。当前 C1 检出会拒绝，建议标明执行方式。

### 9b88f825

- docs/development.md 用“普通构建和检查时须使用候选授权”与开发输入锁及 toolchains/README.md 对普通 pinned 构建的表述有冲突。建议注明 validation_scope=candidate。锁和摘要一致。
- Primitive Obsession。engine_storage_observer.c 的 i==2 把只读预期绑定数组顺序。
- Duplicated Code。engine_upgrade.c 两次获取和释放异常文本，可提取共用操作。
- Divergent Change。attributes.mjs 导入后检查 Intl 和 Atomics.waitAsync，建议拆分。

### 8f432df0

未发现硬性违规。OOM 后重试仅验证独立引擎，未改变 ADR 0007。engine_storage_observer.c 中负值表达两种意思（Primitive Obsession），视图长度取值重复（Duplicated Code），失败结果索引 bad 名称不清（Mysterious Name）。

### 4ec3f1e3

未发现规范违规。存储测试分阶段检查物理释放和视图失效，引擎测试保持 Runtime 约定。主观建议为 Mysterious Name，view_length_is 读取 byteLength，改为 view_byte_length_is 可进一步明确单位。

## Spec

### 17af0a1b

- 第 651–654 行。缺少属性描述符、无释放回调的外部存储转移、已有视图切换只读、同步和异步文件读入拒绝，以及只读视图可作为写文件来源的测试。
- 第 1107 行。四个补丁仍是 U05 blocked。保留调查，另记 0001、0003、0004、0011 的移植和理由。

没有范围扩张。目标 QuickJS 和重发的 880037446 以候选身份保留。

### 9b88f825

- 第 543 行。需在复制分配失败后核对源、视图和最终回调。
- 第 678 行。新数组求和无法证明失败后原数组仍然完整，应核对原长度、元素和再次扩容。
- 第 665 行。展开时 next 抛错，需对 return 零调用计数。Array.from 是另一个入口。
- 第 585 行。catch 内的 1 无可观察副作用，应记录 catch、finally 和后续语句是否执行。

### 8f432df0

- 第 542–544 行。成功前已丢弃外部源视图，又手动分离。建议在手动分离前检查自动分离和旧视图零长度。
- 第 678 行。every 会跳过空洞，应逐项验证自有属性和值。

### 4ec3f1e3

未发现缺失、扩张或实现偏差。成功后在显式 detach 前确认源已分离和旧视图失效。扩容失败后逐项核对自有索引和值，并验证再次追加。静态结论无阻断。

## 处置

开发文档已明确两种身份。外部存储、OOM、展开与强终止的断言已补齐，r7 用相同引擎对象重新运行两组 sanitizer，原失败仍保留。生产实现中的可读性建议未混入本次验证。最终增量的 view_length_is 只接受 Uint8Array，单位相同。

四轮累计 Standards 12 项，最重要的是普通构建与候选验证的文档歧义，已修正。Spec 8 项，最重要的是失败和成功转移后的存储所有权证明，已补齐。最终增量 Standards 1 条命名建议，Spec 0 项。
