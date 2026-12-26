# Desktop 请求接入与退出

网络构建内置 `qaplet:desktop`。应用负责受信任的本地界面和业务权限。
`createDesktop({handle})` 在回环地址、一次性入口、Host、Origin 和私有路径
检查后才把 HTTP 请求交给应用。可直接处理请求，也可从
`examples/desktop-shared/http.mjs` 复制适配器，接入 Web Request 处理函数。

```js
import {createDesktop} from 'qaplet:desktop';
import {createDesktopHandler} from './http.mjs';

const {handle, onClose, publish} = createDesktopHandler({
  fetch: request => app.fetch(request),
  snapshot: () => ({completed}),
  interval: () => 2000,
  onClose: reason => stopTasks(reason)
});
const session = await createDesktop({handle, onClose});
await session.done;
```

这里的 `app` 可以是 Hono 路由。完整用法见
[Desktop Console](../../examples/desktop-console/main.mjs)。打包脚本会在准备源码时
复制适配器、设置模块和 Hono。每个会话创建独立的适配器。

- 适配器按字节限制请求体，默认 512 B，可设 `maxBodyBytes` 为 0 至 65536。
  GET 和 HEAD 不接受请求体。普通响应在网络模块上限内读完，只复制状态、
  Content-Type 和正文。3xx 返回 502，不透传跳转、Cookie 或跨域授权。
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
