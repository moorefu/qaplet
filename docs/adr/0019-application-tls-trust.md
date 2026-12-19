# 0019 应用显式选择 TLS 信任根

日期 2026-12-19。状态为 M4.3 Network 可选配置的本地开发决策。沿用
[0014](0014-embedded-builtins.md)、[0016](0016-network-reactor.md)
和 [0017](0017-network-owner-waits.md)。默认发行配置和 Embed SDK ABI 1 不变。

## 决策

应用在每次调用中传入 `ca`，该值决定本次连接的全部信任根。沿用现有 PEM
字符串和非池化连接的 Buffer 用法。新增 Qaplet 扩展
`node:tls.createCABundle(certificates)`，让应用能在企业根轮换期间显式选择
两个根。它返回普通 PEM 字符串，供 `tls.connect`、`https.request/get`、
`fetch`、EventSource 和 WSS 已有的 `ca` 选项使用。没有全局 setter、环境变量
开关、证书下载或默认根集合。新建独立请求不会继承先前的根。复用 Fetch Request 时沿用其 `ca`。

```js
import {createCABundle} from 'node:tls';
import {readFileSync} from 'node:fs';

// 应用显式选择已审核的两个资产。单根也可直接传入 PEM。
const root = name => readFileSync(new URL(name, import.meta.url), 'utf8');
const ca = createCABundle([root('./assets/current.pem'), root('./assets/next.pem')]);
const response = await fetch('https://service.example/', {ca, redirect:'error'});
```

只把授权的 HTTPS 目标交给此调用。根集合不限定域名，Fetch 默认跟随重定向时
沿用同一集合并验证下一跳主机。不同目的地需要不同策略时，拒绝自动跳转，由
应用检查下一跳并重新选择根。直接连接 IP 时应显式给出预期的 DNS 名称作为
`servername`。维持主机名、SNI、证书链、有效期和 HTTP/1.1 ALPN 检查。
`rejectUnauthorized:false` 不能关闭验证。

## 边界和失败

- [JS 工厂](../../src/network_socket.js)同步接收非空数组，每项为单张证书的
  PEM 文本。接受 LF 和 CRLF，缺少末尾换行时补 LF。拒绝空洞、非字符串、
  额外文本、NUL、非证书边界和同一项里的多张证书。既有多证书文件可直接
  传给 `ca`。结果按输入顺序保存，之后更改数组无效。包括补齐的换行在内
  必须小于 1 MiB，为原生结尾 NUL 留出空间。
- 这里只检查文本格式和大小，不解码或认证证书。每条新 TLS 连接仍由
  [socket_open](../../src/net_socket.c) 检查字节上限，在连接前经
  [TLS 配置](../../src/tls_client.c) 解析整个集合。解析返回非零（包括部分
  失败）即拒绝。缺少根、配置错误、校验失败均不回退到其他根或明文。
  应用读取资产失败应终止此次请求。无新增原生操作、线程、句柄或长期缓存。
- HTTPS Agent 的复用键包含完整 PEM、目标和验证名。同组可复用，换组不能取用
  旧连接。更新策略不能撤回既有连接，紧急撤信时应停止旧请求、关闭旧连接并
  销毁旧 Agent。应用可复用生成的字符串，仍需为每条新连接支付证书解析开销。

## 根来源与维护责任

| 选择 | 取舍 |
|---|---|
| 显式外部 PEM | 适合企业独立轮换。管理员保护文件和更新通道，应用核对来源、版本与授权后读取。不得从待验证的服务引导下载根。 |
| 应用包内 PEM 资产 | 适合离线单文件分发。使用相对模块 URL 读取，与应用一同校验、发布和回滚。应用维护者记录来源、摘要、有效期、再分发许可和必要声明，负责撤信和重发。包内只放获授权的公开证书，禁止私钥。 |
| 运行时内置公共根 | 不采用。需要持续跟踪上游撤信、许可和公告，离线旧版本可能长期保留过期策略。运行时不分发新增根。 |
| Windows 系统根 | 暂不接入。需先明确用户、计算机及企业策略范围，评估禁用和用途限制如何保留，以及系统更新、访问失败和平台绑定的行为。单纯导出证书列表无法表达这些策略。 |
| Linux 系统根 | 暂不接入。需明确发行版或容器的来源、文件权限、目录格式、更新时机及缺失行为。探测常见路径或环境变量会使同一 APE 的信任范围随宿主变化。 |

若未来支持系统根，应由宿主明确授权、应用选择，定义替换或合并语义、版本、
更新及失败合同，分别验证两端。当前可由管理员离线提供经过审核的显式 PEM。
轮换时先发布受控双根集合，再切换服务证书并移除旧根。回滚不得恢复已撤信根。

## 手动复验与回退

在仓库根目录使用 Python、OpenSSL 和同一 Ubuntu 构建的 Network CLI。
[手动入口](../../scripts/m43_trust_test.py) 仅在临时目录生成测试凭据并监听
IPv4 回环。[客户端](../../tests/fixtures/network/trust.mjs) 覆盖导出、显式
PEM、双根、缺失及错误根、错误主机、禁用验证请求、混合损坏证书和连接池隔离。

```sh
python3 -B scripts/m43_trust_test.py /path/to/qaplet-one.com --temp-root /var/tmp
```

Windows 使用 `python -B scripts/m43_trust_test.py PATH_TO_APE --temp-root PATH_TO_SCRATCH`。
回退时应用可恢复直接传入已审核的 PEM 文件内容，移除 JS 帮助函数与清单导出，
从源码重新生成 Network 内嵌内容。
