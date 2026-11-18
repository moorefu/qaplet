# Node 文件格式与模块身份

Node 模式在真实 canonical 文件上选择格式：`.mjs` 为 ESM，`.cjs` 为 CJS，
`.js` 使用最近 package scope 的 own `type` 字段。无标记 `.js` 首先编译原始
FunctionBody；仅 typed syntax rejection 才检查不注册、不解析依赖、不执行的 ESM
语法候选。运行时抛错、分配失败和执行额度耗尽都不重选格式。五个 CJS 参数为真实
函数绑定，原始正文必须恰好结束；源码不拼接进字符串 wrapper。

`node_module_store` 将格式选择、不可变 package 配置和 captured URL 服务藏在一个
私有接口后。成功和缺失配置都保留到实例关闭，JSON 语法失败可修复后重试；继承的
`Object.prototype.type` 不参与配置读取。单配置 256 KiB、256 个已观察配置路径、
累计配置 2 MiB 与共享 native storage 16 MiB 同时生效。解析结果不通过淘汰改变。
这些配置路径额度与 resolver 的 1024 项／1 MiB 额度不同。

文件 ESM 使用 exact relative／absolute 请求与真实路径后的完整 file URL；非空 query
和 fragment 是独立 job 身份并各占模块额度。动态 import、TLA 及 `import.meta` 的
url/main/filename/dirname 使用同一 registry。parse／load 失败允许同 URL 修复；
已接受的 named link／evaluation 失败保持同一 job。执行失败不会通过读取用户错误
的 name/message 分类。默认未处理 rejection 仍报告，内部同步 runner Promise 的已消费
结果不会产生第二个无主 rejection。旧模式没有开启此 Node 策略。

Node Promise 在发布前把候选队列链接随自身存储计入 engine heap；拒绝、handled 移除和
barrier drain 不再申请 native 记录，也不使用隐藏的固定候选数额度。真实未处理的候选
按 FIFO 保留到 checkpoint，已处理的候选立即解除其 engine-owned root；GC 保留尚未
处理的原因，stop／close 在锁外仅释放引擎引用，不执行 JS。旧模式继续使用原 native
tracker。内部同步 module runner 的已消费结果同时从候选队列退役。

Node 源码使用 UTF-8 maximal-subpart replacement，与严格路径 UTF-8 分开；源码原始
字节仍占 source ledger。单源码 4 MiB、源码缓存 32 MiB、模块 256 及执行／引擎／native
额度共同约束。`qaplet_get_node_module_snapshot` 提供配置和 resolver 的公开 POD 当前量／峰值；
静态和实例 capabilities 及生成的 ImportMeta 类型来自同一 matrix。

私有 URL 服务边界执行实际 GC，退役其临时 encoder backing 的 storage metadata。
这不淘汰固定配置或模块 job；用户仍持有的 Buffer 不会因此消失。native 已满时，
可预检的 import 拒绝仍可由 await 捕获；相同的真实未处理拒绝仍使应用失败。

Windows libc 对实际 directory junction 返回 ENOLINK 时，私有 canonicalization 通过
metadata-only CreateFile 和 GetFinalPathNameByHandleW 查询目标。输入、转换临时存储和
native handle 受已有额度／stop admission 约束。CloseHandle 失败保留 unknown ownership
与 Win32 错误；CLOSED 不宣称实际句柄释放，quiesce 和 destroy 仍反映未退役责任。
公开 URL/file helper 对用户 URL 对象的语义 getter 行为保持原合同。

有一项明确的受控 profile 差异：应用把 `URL.prototype.href` 改为抛错 getter 后，
Qaplet 已捕获服务的内部 loader URL 仍可加载；固定 Node 24.21.0 在内部 URL.parse
读取该 getter 而失败。`12-owned-loader-url-hardening` 单独记录 Linux/Windows 范围，
不宣称此 case 的普通 Oracle parity；原来的双方执行报告和 Node 错误原件保留。

测试入口为 `scripts/node_format_acceptance.py`（相同 assertion-only 文件）、
`scripts/node_format_os_acceptance.py`（真实 OS alias／权限）及 sealed SDK 的
`scripts/sdk.py node-format-consume`（包外公开 C）。受控 allocator、FILE／Win32 close
和编译器探针分别留证。Windows 消费 Ubuntu 生成的相同 APE／SDK，不在 Windows 构建。
未运行的平台和文件 symlink privilege 不外推为成功。package search、JSON modules 与
CJS/ESM interop 分别属于后续 13／15／14，未由本模块暗中实现。
