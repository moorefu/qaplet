# M4.4 · npm 兼容性扫描

2026-12-19，E0 / E8 本地开发证据。Windows x64 使用 Ubuntu 构建的 M4.3 Network CLI
`0d1859d1f9ffcdfdcccef6d545ebf3ede784ff3e0f6f6f1a2623514c1f675e25`。
本次执行源码和导出探针。Ubuntu 与 Windows 的 QJB、APE 成绩仅来自
[M4.3 app73](https://github.com/moorefu/qaplet/blob/661db632ed498057b790ff7a2d9991f9470159b2/docs/development/m43-npm.md)，七组源码、QJB、APE 共 21 对状态、退出码与输出均一致。
不据此扩大产品支持范围。

| 锁定项目 | 闭包包数 | 本机 Node 24.21.0 | 本机 Qaplet | 实测边界与下一步 |
|---|---:|---|---|---|
| hono 4.10.8 | 1 | 通过 | 通过 | 进程内路由参数、状态和正文 |
| ky 1.10.0 | 1 | 通过 | 通过 | 关闭重试的回环 GET |
| eventsource 3.0.7 | 2 | 通过 | 通过 | 收四条 SSE 消息后关闭 |
| commander 15.0.0 | 1 | 通过 | 通过 | 仅用户参数解析与选项取值 |
| @clack/prompts 1.8.1 | 6 | 通过 | 通过 | 仅导入和取消符号判断，未测试交互终端 |
| express 5.1.0 | 65 | 通过 | 失败 | debug/src/node.js:18 的 not a function 对应缺少 util.deprecate，先验包装与警告再复跑监听 |
| ws 8.18.3 | 1 | 通过 | 失败 | permessage-deflate.js:3 加载 zlib 被拒，关闭压缩选项仍需检查顶层导入 |
| undici 7.16.0 | 1 | 通过 | 失败 | dispatcher/client.js:3 加载 node:assert 被拒，先验可调用断言再复跑请求 |
| axios 1.13.2 | 23 | 通过 | 失败 | ERR_QAPLET_UNSUPPORTED 无首帧。lib/adapters/http.js 第 8、11 行的 http2、zlib 独立导入均失败，首个阻塞点未定 |

## 离线复跑

在检出根目录使用新输出目录。替换 `--tool` 可测其他 Ubuntu 构建的候选，历史目录始终指向同一组 app73。
只读取预置缓存，无需 npm 安装。复用 M4.3 的原始包校验、探针、IPv4 回环对端和 10 秒进程限时，
Commander 与 Clack 另用 M3 锁。仅运行这些固定输入。子进程清理环境，未提供网络隔离或系统沙箱。

```powershell
$R = 'D:/Workspace/dairn/qaplet'
python -B scripts/m44/scan/test_report.py
python -B scripts/m44/scan/scan.py --cache "$R/.cache" --baseline "$R/out/m43/npm/app73" --tool "$R/out/m43/trial/qaplet-one.com" --out "$R/out/m44/ze0/replay"
```

[扫描入口](../../scripts/m44/scan/scan.py) 校验 app73 身份文件摘要、两端元数据、包闭包和探针输入。
历史运行器由身份文件固定，当前复用的运行器摘要另记。只回读既有执行记录，未重验历史产物本体。
预置 Node 可执行文件与锁定归档中的字节比对。Node 对照失败或采集异常返回非零。
候选的应用失败写入结果，扫描正常完成时退出码为零。先看 `compatibility.md`，再查
`compatibility.json` 和对应目录内的 stdout、stderr、命令及对端记录。

## 如何读结果

- `baseline` 保存历史两端记录与逐项目比对。`projects.*.results` 保存本次运行。
  失败时单独动态导入取得 trace。首帧与代码位置重合只提供线索，不把诊断执行计作通过。
- `surfaces` 使用能力矩阵中的名称分别实测 ESM 和 CommonJS，包括 72 个前缀名和 68 个裸名。
  该 CLI 两种模式均能加载 28 个前缀名。记录自有字符串属性、类型、一级成员及其原型属性。
  不调用 getter，不证明继承、符号属性、实例行为或异步语义。
- `packages` 保留嵌套版本、依赖和 exports 条件。`graph` 用锁定 Node 附带的 Acorn 解析，
  按 Node 的 import 和 require 规则解析字面量，从入口遍历。两种根解析结果均列出，未走到的 JS
  列入 unvisited_js。内部解析器只用于本工具，升级 Node 后需复验。
- 静态使用点按文件估计别名和全局名，可能受遮蔽、重赋值、条件分支影响。
  计算请求、未解析依赖、无法判断的属性与访问器保留为 unknown。Express 的动态视图引擎和
  ws 的两个可选原生依赖单列，未加载原生插件。源码通过也可能有静态缺口。
- `ranking` 按不同根项目去重，合并裸名与前缀名。高为至少三个，中为两个，低为一个。
  模块无法加载时归到模块，避免逐成员重复计数。zlib 在四个项目中出现，只有 ws 的首帧指向它。
  处理单项目时优先看实测失败位置，再看跨项目覆盖。
