# Node 模式按模块格式划分缓存与重载边界

2026-11-06，用户确认正式 M3 Q7–Q11：显式 Node 模式采用固定 Oracle 的文件格式和请求方式解析规则，CJS 循环先缓存，普通失败移除当前项，显式删除成功 CJS 缓存后可重新读取和执行，ESM 记录保持独立。将所有格式都套入旧 ESM 的永久失败记录会破坏 Node CJS 的重试与循环合同，因此为 [ADR 0006](0006-m1-frozen-module-identity.md) 增加仅适用于 Node CJS 的例外，旧入口的冻结语义保持；重载不回滚已完成依赖或副作用，资源/执行终止不能因此恢复。

Node 模式 ESM 使用规范化后的完整 file URL 作为身份，query/fragment 不同的实例分别求值并占模块额度；双向互操作包括同步图 require(ESM)、整图 TLA 拒绝，以及按 Oracle 验收的 CJS default/静态 named 导出，不由执行后对象枚举伪造 live bindings。缓存注入/替换、symlink 选项及配置缓存边界已由后续Q33–Q35确认，精确组合由固定Oracle探针和实施规格展开；详见 [M3 设计](../../.scratch/qaplet-m3/design.md)。

2026-11-07，Q33–Q35进一步确认普通CJS cache注入/替换/删除、bare builtin覆盖与node:绕过，CJS执行缓存删除不清package元数据；不同失败层按固定Oracle分类，不能统一永久负缓存。JSON支持带类型属性的ESM default与受限CJS缓存桥接；条件profile启用module-sync、禁用node-addons，采用默认realpath且首线不提供preserve-symlinks或自定义conditions，精确组合以声明的Oracle/平台矩阵验收。
