# M4.3 · 七个 npm 项目的离线打包与回环试验

2026-12-19，本地开发试验。网络版 CLI `fd30152d3f39b3b20e69cc98b88dc989d18a03d0`，SHA-256 为
`9e8f2f3e969b33b7abfd977b1ff272857d76219b19f45daed1eeaaa40d8f1700`。
Ubuntu 22.04 WSL2 x64 上七组均通过目录 pack、verify --portable 和 QJB compile。
Windows x64 核对输入和产物摘要后直接运行相同 QJB 和 APE。
21 对源码、QJB 和 APE 执行的退出码、stdout 和 stderr 在两端逐字节一致。Ubuntu 的 Node 24.21.0 源码对照七组均通过。

| 项目 | 包数 | 探针 | Qaplet 三种模式的结果 |
| --- | ---: | --- | --- |
| hono 4.10.8 | 1 | app.request 路由参数、状态和正文 | 通过，输出 `200 hello qaplet`。仅进程内路由 |
| ky 1.10.0 | 1 | GET 文本，关闭重试 | Ky.js:255 调用 `mainRequest.clone()` 失败，未发请求 |
| eventsource 3.0.7 | 2 | 接收四条 SSE 消息后关闭 | 一次有效 GET，构建首条消息时缺少全局 `MessageEvent` |
| ws 8.18.3 | 1 | 接收四帧并以 1000 和 ok 关闭 | permessage-deflate.js:3 加载 `zlib` 被拒 |
| axios 1.13.2 | 23 | GET 文本，禁用代理 | ESM 加载报 ERR_QAPLET_UNSUPPORTED。HTTP 适配器静态引入未注册的 http2 和 zlib，未定位首个失败导入 |
| express 5.1.0 | 65 | 回环监听、参数路由和自请求 | debug/src/node.js:18 调用 `util.deprecate` 失败，未监听 |
| undici 7.16.0 | 1 | request 和读取正文 | dispatcher/client.js:3 加载 `node:assert` 被拒 |

首轮 fd30152d 的结论是优先评估通用 Request 克隆和 MessageEvent。前者须明确已读、已锁定的流和分支生命周期，后者须兼容 EventTarget 分发。其余项目只定位到早期阻塞点。通过导入也需要另验真实收发与退出。没有修改包源码、注入垫片或改变运行时。单次启动计时仅供诊断，不作吞吐、耐久或发行支持结论。

## 输入

[试验锁](../../scripts/m43/npm/inputs.json) 从七个精确版本经 npm 的 package-lock-only 解析结果提取路径、版本和 SHA-512 SRI，时间上限 `--before=2025-12-31`，关闭脚本、审计和资助查询。82 份不同归档均被使用。保留 form-data 的嵌套 mime-types 和 mime-db，省略 ws 的可选原生 peer。此锁只供手工试验，产品的 M3 锁和 `--npm` 范围不变。

从含有 [run.py](../../scripts/m43/npm/run.py) 的检出根目录执行。仅缺少原件时显式添加 `--fetch`，通过官方 HTTPS 地址取得指定 tgz，禁止重定向。复用 [M3 归档检查](../../scripts/npm_inputs.py)，单包压缩上限 2 MiB、解压 8 MiB、4096 项。每次重新检查 SRI、路径、成员类型和包身份。已有损坏输入会报错。试验不执行 npm 安装或生命周期脚本。

```sh
export R=/mnt/d/Workspace/dairn/qaplet
export L="$R/out/m43/npm"
python3 -B scripts/m43/npm/inputs.py "$R/.cache/m43/npm" --fetch
python3 -B scripts/m43/npm/inputs.py "$R/.cache/m43/npm"
```

## 离线重放

使用全新产物和报告目录。以下保留本次的目录名，重跑请在两端改用同一新名字。Ubuntu 使用独立网络命名空间，只启用 lo。工具链沿用已构建的网络版 CLI，compile 直接生成嵌入包的 APE。可省略 `--node` 略过对照。

```sh
export R L
export K="$R/out/m43/kit/qaplet-one.com" N=fd30152d
unshare --user --map-root-user --net bash -ec '
  ip link set lo up
  python3 -B scripts/m43/npm/run.py --build --tool "$K" --cache "$R/.cache/m43/npm" \
    --node "$R/.cache/node-oracle/v24.21.0/executables/linux-x64/node" \
    --artifacts "$L/$N" --out "$L/$N-linux"
'
```

Windows 在隔离的本地测试目录中使用同一检出和产物。本机受限会话连基线 Hono 也会超时，以下采用可正常启动 APE 的 Windows 会话。程序只使用 IPv4 回环和临时端口。脚本清理子进程环境并分配临时工作目录，不提供系统级沙箱。

```powershell
$R = 'D:\Workspace\dairn\qaplet'
$L = "$R/out/m43/npm"
$N = 'fd30152d'
python -B scripts/m43/npm/run.py --tool "$R/out/m43/kit/qaplet-one.com" --cache "$R/.cache/m43/npm" `
  --artifacts "$L/$N" --out "$L/$N-win"
```

[回环服务](../../scripts/m41/layers/fixture.py) 检查 GET 和连接次数。每个子进程限时 10 秒，要求退出码为零、标准输出逐字节匹配、对端无错误。失败或阻塞使总退出码为 1，本次两端均为 1。先看 `summary.json` 区分失败和未执行（null），再查各项目命令记录、stdout、stderr 和 `*-peer.json`。源码失败后另跑动态导入记录 trace，仅用于定位，不计作通过。产物目录的 `identity.json` 绑定 CLI、锁、脚本、探针、QJB 和 APE 的 SHA-256。报告目录的 `meta.json` 记录宿主、命令和可选 Node 摘要。

## 后续开发版

33e5d865 对应 dev1，7df3eb7a 对应 m43final，两端独立执行的三种形态均有相同的三个成功项。Ky GET 输出 `qaplet`，Hono 进程内路由输出 `200 hello qaplet`，eventsource 收到 `00,11,22,33` 后关闭。其余四项仍失败，整体运行器正确返回 1。均未修改 npm 包源码。Ky 禁用重试属于通用配置。Hono 未测试平台适配器。后三个可用项目不代表项目全部功能兼容。

| Network 可选构建 | 支持范围与差异 |
|---|---|
| Request.clone | 复制未消费未锁定的物化请求体及 Headers，保留已有 signal 的取消传播，没有构造独立从属信号。拒绝传入的网络流。没有 Response.clone、tee 或 BYOB 合同。 |
| MessageEvent | 继承 Event，支持 EventTarget、data、origin、lastEventId。不支持 transferable ports 或非空 source。内置 EventSource、WebSocket 的现有回调对象合同未改。 |
| tls.createCABundle | 每次由应用选择完整根集合，参见 [0019](../adr/0019-application-tls-trust.md)。没有系统根自动注入。 |

复跑时把两个系统的 CLI 路径和 N 同步改成目标构建和新目录名。旧试验在 out/m43/npm/originals 的留存文件不再作为默认缓存。

## 最终本地复验

[73fc0e75 的开发工具](m43-report.md)在 Ubuntu WSL2 仅有回环的命名空间内，从固定本地缓存为七组源码重建 QJB 和 APE。Windows 使用同一批文件。见主工作区 out/m43/npm 中 app73/identity.json、app73-linux 和 app73-win。跨平台比对了 21 对源码、QJB 和 APE 的成功或失败状态及 stdout、stderr 原始字节。

- Hono 路由和 eventsource 的四条 SSE 消息均无需应用外的适配。Ky GET 采用关闭重试的通用配置。这三项的三种形态都通过。
- ws、Axios、Express、Undici 仍需补齐 Builtin 或继续定位导入错误。两端运行器均返回 1。这里未证明它们需要额外的原生能力，也未将打包成功计作运行通过。
