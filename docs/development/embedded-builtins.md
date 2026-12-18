# Alpha.3 内嵌标准库试点

遵循 [ADR 0014](../adr/0014-embedded-builtins.md)。现有 fs 工厂接收十个参数，events 还管理监听器资源，util 依赖 process、Buffer、stream 和平台限额。选择已有的可选 Crypto 工厂作为首个完整样本，只迁移一份 JS。

## 构建与检查

在准备好[锁定输入与物理缓存](../development.md)的 Ubuntu 工作区执行。输出目录必须不存在。

```sh
python3 scripts/embed_builtins.py --check
python3 -m unittest discover -s tests/contracts -p test_embed_builtins.py
python3 scripts/qjb_preview.py build --node-crypto --check-builtins -o out/a3
cd out/a3
chmod +x qaplet-one.com
./qaplet-one.com capabilities --json
./qaplet-one.com pack ../../tests/fixtures/node-crypto --entry vectors.mjs -o vectors.qjb
./qaplet-one.com run vectors.qjb
./qaplet-one.com compile vectors.qjb -o vectors.com
./vectors.com
```

Windows x64 消费同一供件。外部 QJB 用相对路径或原生反斜杠绝对路径，盘符后接正斜杠可能返回 14。Linux x64 需要回环，WSL 用 Bash 选择 Linux 路径。开发工具用 qaplet-one.com，独立应用只需生成的 .com。带故障注入的 builtin-factory.com 仅供验证，不分发。固定 Node 24.21.0 可运行 tests/oracle/crypto-factory.mjs 和 tests/fixtures/node-crypto/vectors.mjs 对照。

## 边界与迁移

- [清单](../../src/builtins.json) 只管理构建与注入。修改源文件后运行 `python3 scripts/embed_builtins.py`。统一 LF 后按 UTF-8 编码，C 字符串隐含一个末尾零，长度不含它。保留虚拟名和 Buffer 后的可信启动时机，防止首次导入捕获应用修改过的全局对象。身份及别名继续由原模块表归一。上下文独占缓存，失败缓存相同异常，关闭时先释放工厂引用再释放 Buffer。
- [能力矩阵](../../compat/matrix.json) 默认关闭 Crypto。可选配置在构建目录派生 matrix.json、类型及 CLI 能力。公开行为由 node_crypto.js 实现，C 仅负责 QuickJS 私有令牌、范围检查、计量、同步摘要与释放。输入校验失败可以重试。digest 后令牌终结，包括输出分配失败。拒绝已分离视图，Node 接受为空输入。重复操作的错误码相同，Qaplet 抛 TypeError，Node 抛 Error。不承诺 Hash 流、copy、HMAC、TLS、WebCrypto 或其他算法。
- js_mallocz 由现有引擎堆限额约束。正常完成立即解除令牌并释放后端，放弃的令牌由终结器回收。空闲堆块可能继续留在 QuickJS 的内存池。未新增公开 close、算法库、资源限额或 ABI。故障测试使用独立链接的分配器包装器。同步操作没有跨任务借用与迟到完成。
- 文件同步沿用 node_files.js 的 sync、回调和 Promise 适配。C 层验证逻辑描述符及在途请求，QJB 资源保持只读。resourceUsage 从所属 Runtime 的 ABI 1 快照构造冻结对象，字节和计数为 BigInt。静态 Host 只用公开头和归档，需可定位的标准文件验证销毁后的原始句柄。
- M4 的 PSA 候选保留 qaplet_sha256 的 init、update、finish、clear 入口，使用 psa_hash_operation_t 和一次性进程初始化。未来按构建配置二选一，统一重新编译调用者，出错与取消走 abort，保持 64 位长度保护。避免同时链接旧版零化、SHA 实现和 TF-PSA。通用 digest 的一次性调用、SHA-512 和 TLS 不进入本轮。切换前复验流式向量、资源回收、QJB 字节和双架构链接图。
- 单独撤销时依次回退能力与清理、注册、生成。保留原始源码及依赖锁。归档索引实验未覆盖解包、链接、安装或回滚。
