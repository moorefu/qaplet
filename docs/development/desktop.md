# Desktop 请求接入与退出

网络构建内置 `qaplet:desktop`。应用负责受信任的本地界面和业务权限。
`createDesktop({handle})` 在回环地址、一次性入口、Host、Origin 和私有路径
检查后才把 HTTP 请求交给应用。可直接处理请求，也可从
`examples/desktop-shared/http.mjs` 复制适配器，接入 Web Request 处理函数。

## 接入规则

Desktop 是网络构建的可选模块。应用仅导入公开的 `qaplet:desktop`，
不依赖内部工厂或安装器实现。入口使用 Node 兼容模式。
`createDesktop` 返回 Promise，成功结果取决于实际启动方式。

| 请求 | 成功结果 | 失败及回退 |
| --- | --- | --- |
| 默认或 `mode: 'desktop'` | 应用窗口 | 尝试普通窗口，最后返回 Headless |
| `mode: 'browser'` | 普通窗口 | 最后返回 Headless |
| `mode: 'headless'` 或窗口模式加 `open: false` | Headless 会话，无托管浏览器 | 只在可信终端向用户展示一次性 `url` |
| `mode: 'cli'` | `null` | 不创建服务、窗口或关闭回调 |

- Windows 自动查找 Edge 和 Chrome。Linux 查找 PATH 中的 Chrome 和
  Chromium。也可传可信的绝对路径 `browserPath`。显式路径失败时不尝试
  其他安装。需要指定窗口模式时设 `required: true`，启动失败拒绝并报告
  `ERR_QAPLET_DESKTOP_BROWSER`。CLI 和 Headless 不允许 `open: true`。
  设置 `open: false` 时不能要求必须启动。相互矛盾的配置抛出 TypeError。
- 只允许 `host: '127.0.0.1'` 和 `port: 0`。每次启动使用独立的路径、
  端口和浏览器目录。页面始终使用相对地址，例如 `fetch('diagnostics')`。
  处理器收到已经移除会话前缀的 `/diagnostics`。POST 和 PUT 必须有同源
  Origin。路由仅支持本地路径，不接受查询字符串、双斜线或双点。
  不向日志、错误页或外部站点发送启动地址和重定向地址。
- `session.mode` 为 `headless` 时 `browser` 是 `undefined`。其他会话的
  `browser` 提供可执行文件路径、PID 和临时目录。窗口是否实际可见仍需
  GUI 验收。多实例使用独立的工作目录保存业务数据。
- 显式关闭时等待 `session.close()`，需要观察其他关闭原因时等待
  `session.done`。两者指向同一 Promise。为每个窗口单独管理定时器、
  下载和订阅，并在 `onClose` 内停止这些业务任务。应处理清理失败。
  关闭回调的超时不会中止应用自己创建的异步任务。

## TypeScript

网络预览的声明在 [qaplet-desktop.d.ts](../../types/desktop/qaplet-desktop.d.ts)。
将它和相对引用的 `types/node-abort.d.ts` 保持原目录结构。入口按
[示例配置](../../tests/fixtures/desktop/tsconfig.json) 使用严格检查和 ES2022，
通过三斜线引用或 `files` 加载声明。前端页面的 DOM 工程独立配置，
不向 Runtime 入口混入浏览器全局类型。声明不为默认 SDK 或其他构建启用模块。

```ts
import {createDesktop} from 'qaplet:desktop';

export async function serve(signal: AbortSignal, showOnce: (url: string) => void) {
  const session = await createDesktop({signal, html: '<h1>Ready</h1>'});
  try {
    if (session.mode === 'headless') showOnce(session.url);
    await session.done;
  } finally {
    await session.close();
  }
}
```

在开发机用项目固定的 TypeScript 6.0.3 运行
`tsc --project tests/fixtures/desktop/tsconfig.json`。该测试包含有效调用和
预期拒绝的类型组合。类型检查不能替代产品运行。

## Hono 适配器

以下最小示例使用预备源码中的 Hono 和适配器。将代码保存在已解压的
Console 副本的 `source/hello.mjs`，在 Ubuntu 运行
`bash ./qaplet.com run --compat=node source/hello.mjs` 并关闭托管窗口退出。
必须用独立副本练习，增加文件会改变离线重建输入。

```js
import {createDesktop} from 'qaplet:desktop';
import {createDesktopHandler} from './http.mjs';
import {Hono} from 'hono';

const app = new Hono();
app.get('/', c => c.html('<!doctype html><title>Greeting</title><a href="hello">Hello</a>'));
app.get('/hello', c => c.json({message: 'Hello'}));
const {handle, onClose} = createDesktopHandler({fetch: req => app.fetch(req)});
const session = await createDesktop({handle, onClose, required: true});
await session.done;
```

[Desktop Console](../../examples/desktop-console/main.mjs) 进一步实现了设置、
任务、日志、SSE 和主动关闭。打包脚本准备适配器、设置模块以及锁定的
Hono 4.10.8。Hono 只存在于示例源码和示例应用中。每个会话创建独立的适配器。

- 适配器按字节限制请求体，默认 512 B，可设 `maxBodyBytes` 为 0 至 65536。
  GET 和 HEAD 不接受请求体。响应按字节切成不超过 64 KiB 的写入，遇到背压
  等待 `drain`。保留状态、Content-Type 和经校验的 Content-Length。
  缺少长度时由 HTTP 层使用 chunked 编码。3xx 返回 502，不透传跳转、
  Cookie 或跨域授权。直接返回内建 `fetch` 的 gzip 响应时，正文已经解压，
  适配器去掉Content-Encoding和线上 Content-Length，按解压后的字节计量。
  自行构造的对象须提供未编码的正文。204、205 不得附带非空正文。
- `fetch(request)` 可返回标准 `Response`，或返回含 `status`、`headers`
  和 `body` 的对象。后者的正文支持 `Uint8Array` 或逐块提供
  `Uint8Array` 的异步迭代器。响应流总上限为 256 MiB。
  直接返回字节视图时会检查长度后复制有效范围，内存预算必须能容纳两份数据。
  流生产者应提供有界块，在下次 `next()` 前不得修改或回收当前块的存储。
  `Response` 构造和一次性读取仍受 HTTP 正文、Buffer 及运行时内存预算约束。
  大文件宜分块生成，避免一次性分配全部数据。长度不合法、超限或正文无效时，
  尚未写出响应头则返回 502，已经开始发送则断开连接。应用处理器自身抛错
  沿用 Desktop 的 500 处理。
- 从调用处理器到最后一次写入的 `finish`，适配器都监听传输错误与断开。
  正常完成后的 `close` 不触发取消。提前断开或会话关闭时中止 `request.signal`，
  撤销等待并调用
  读取器的 `cancel()` 或迭代器可用的 `return()`。生产者应主动响应取消，
  尤其要中断正在等待的 I/O。适配器不等待任意生产者的异步清理完成。
  [Harbor Station](../../examples/desktop-large/README.md) 演示定长静态页和
  流式 JSON API。使用 v0.3.0-alpha.3 的旧应用需替换随包的 `source/http.mjs`
  并重新打包。
- 指定 `snapshot` 启用相对地址 `events` 的 SSE。快照应可序列化为有界 JSON。
  默认每 15 秒推送，`interval` 返回 100 至 60000 毫秒。状态变化可直接
  `publish()`。慢读端等待 drain 后取最新值。连接断开即取消定时器。
- 页面使用相对 URL。开启 `heartbeat: true` 时，页面需要定期 POST 到
  `__qaplet/heartbeat`。托管窗口 180 秒未续期时关闭。Headless 不启动租约。
- 监听成功后，首次关闭原因传给一次 `onClose`。显式关闭为 `close`，浏览器
  进程退出为 `browser`，心跳过期为 `heartbeat`，取消为 `abort`，启动清理
  为 `startup`。应用用它结束推送和任务。回调可以异步，请勿在回调中等待
  同一会话的 `done` 或 `close()`。两者都要等回调和内建回收完成。
  异步回调限时 2 秒，与连接排空并行。超时后以
  `ERR_QAPLET_DESKTOP_CLOSE_TIMEOUT` 拒绝，迟到结果不改变结论。
  浏览器进程退出和临时目录回收仍须等待。启动时缺少必需浏览器或收到取消时，
  保留原错误码，回调失败可从 `cause` 读取。同步阻塞无法由 JS 定时器中断。
  超时不会自动取消应用自己的工作，应用仍需尽早清理定时器和其他资源。
  CLI 模式未创建会话。
- 默认页面策略限制脚本、资源和连接为同源，阻止嵌入框架、插件、Worker 和
  表单提交，关闭 DNS 预取。策略不管控顶层跳转、浏览器自己的联网、系统
  策略或服务端下载。仅加载受信任页面，服务端请求需由应用自行限制。
  临时目录、Guest 和关闭同步参数均不能证明浏览器没有联网或同步。
  宿主进程被直接强杀时不能保证回调执行或自动清理。

### 临时目录与销毁

网络构建的私有临时目录原语只登记自身成功创建的绝对路径。原生账本按
Runtime 保存路径、设备和目录编号，计入操作、数据和原生存储限额。
删除沿用文件模块的相对目录遍历、深度、条目数及句柄限制。若发现路径
指向了其他目录，则拒绝删除。临时目录的上级应由当前用户或系统管理。

正常关闭由 JS 等待子进程的退出和关闭事件。只有未启动的进程可省略
退出事件。单独收到关闭通知时，若仍无法确认进程退出，会以
`ERR_QAPLET_DESKTOP_BROWSER_EXIT` 拒绝，不删除该目录。
`qaplet_close` 按 SDK 约定不运行 JS。若入口抛错等情况跳过了 JS 清理，
`qaplet_destroy` 在原生执行者均已静止后同步回收账本中的目录。
浏览器辅助进程释放文件可能稍晚，销毁时所有遗留目录共用最多 8 次
125 毫秒的重试等待，不包含文件系统调用耗时。失败时返回清理错误。
这条路径不调用应用回调，不改变 SDK ABI。

在两端使用同一份 CLI 运行
`qaplet.com run --compat=node tests/fixtures/network/desktop-close.mjs`，
以实际计时检查回调成功、抛错、永不结算、迟到拒绝和启动失败等路径。
同样运行 `tests/fixtures/network/desktop.mjs` 检查必需浏览器失败和回退，
运行 `tests/fixtures/network/desktop-stream-close.mjs` 检查按空行拆分的 SSE、
单个订阅者关闭失败和其余事件送达。SSE 用例从创建会话起独立限时 7 秒。
普通请求限时 3 秒，另测半途中断和持续无数据。
Linux 在命令前加 `bash`。

## 浏览器验收边界

下表是开发预览已实际观察到窗口的组合。Windows 为 Windows 11 x64，
Linux 为 Ubuntu 22.04 x64 的 WSL2 和 Xvfb 图形会话。
版本号用于定位当次记录，不作为最低支持版本。

| 浏览器 | 已验版本 | 已显示窗口的入口 |
| --- | --- | --- |
| Windows Edge | 147.0.3912.98 | 外部 QJB、独立 APE |
| Windows Chrome | 134.0.6998.166 | 源码、独立 APE |
| Linux Chrome | 159.0.8154.112 | 外部 QJB、独立 APE |
| Linux Chromium | 162.0.8241.0 | 源码、独立 APE |

每个系统的 HTTP 验收单独覆盖三种入口。表外组合、Windows 10、macOS 和
ARM64 均未在这组 GUI 试验中验证。一次较早的 Edge 关窗观测超过 15 秒，
尚未定位原因。重复验收时保留超时记录并继续核实进程、端口和目录。
启动参数、进程命令行、窗口及实际应用行为分别留证。Guest 标题与
`--disable-sync` 等参数均无法证明浏览器自身的同步或联网策略。

## 可选的真实浏览器测试

在已验证的 Ubuntu 供件和有图形会话的主机上运行
`qaplet.com run --compat=node tests/fixtures/desktop/lifecycle.mjs -- --id=lease --browser=<绝对路径>`。
Linux 在命令前加 `bash`。脚本刻意不发送心跳。检查标题变成 Qaplet lease、
三分钟后的退出原因及临时目录、端口和子进程是否回收。另开带不同 id 的
实例检查独立窗口，正常关窗或传入 `--action=close` 验证应用主动关闭。
自动测试应保留窗口、进程层级与专用临时目录的证据，避免触及其他浏览器。

另用 `tests/fixtures/desktop/destroy.mjs` 替换上述夹具，传入同样的
`--browser` 选项，分别不加和加上 `--early-close`。该夹具会有意抛出
`INTENTIONAL_DESKTOP_TEARDOWN`，应得到非零退出且无原生清理失败。
后者向仍运行的浏览器模拟提前关闭通知，必须先观察到
`ERR_QAPLET_DESKTOP_BROWSER_EXIT`，且当时目录仍在。
两次均需在外层核实记录的浏览器 PID 已退出、端口释放且临时目录消失。
