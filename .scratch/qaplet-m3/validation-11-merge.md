# 11 组件合入与组合配方边界

2026-11-18，新鲜 merger 将已审交接 `50eb59299ce7fa10427356aa3e36eaabca73f00f`
无快进合入 `cada15a34d79676f533865eda04c1b5dd5dd0c04`。初审、五项修复及
unknown 观测修复的独立两轴结论见[聚合记录](review-11.md)，所有原件保留各自身份。
本票组件范围 completed；父 M3、正式平台及跨模块组合验收不因此完成。

## 机械合并

- 保留 05 的 queued operation-data 预留、owned IO 物理交付和 known-plus-uncertain
  native-handle helper；`src/io.c`、`src/loop.c` 与合入前 05 原字节相同。
- Runtime 私有布局、创建和关闭合并 CJS owner/cache/POD mirrors、`node_module_value`
  与原 events/warnings 字段和退役顺序。CJS source/module 账本与旧冻结 ESM 保持各自责任。
- `node:events` ESM 使用真实 events loader；CJS 保留已审 `node:module` value provider。
  没有新增 CJS events constructor-value 桥或同步执行任意 ESM 图。
- matrix 按身份保留两组件的 cases/entries；generator 同时生成 events 与 CJS 类型，
  SDK source/host/consumer catalog 同时保留两套路径。生成头从实际合并 matrix 重建，
  没有手工拼接。上下文路径唯一，05 聚合/完成状态及 11 验收/audit/final/proc-fix
  均保留，报告归 aggregate，Oracle 开发规范保持 standards/reference。

## 身份与本次检查

新配方仅为源码身份，**没有供应或执行当前组合 SDK**。`source-inventory.json`
记录精确文件增删改和每项摘要：当前 207 项均 raw/Git 相同；相对 05 原供应
`dbc761063f3eeca9eaca28a73b18805756e2a82c` 新增 19、改变 9 项；相对 11 原供应
`addd5d9ed320898322d825b16da2430fd2b4e7b3` 新增 36、改变 11 项，无删除。
两供应原有全部 188/171 项 recipe、固定提交和保留 source snapshot 摘要仍一致。
合并配方摘要为 `e8c5dd3d79395388aaa64023809de75a478468b5171465b6ee2912d020554757`；
旧 SDK 原件既未重建也未改称该配方成绩。

主工作区 `out/qaplet-m3/11-merge-50eb592/` 保存本次原件：

| 原件 | 实际范围 |
| --- | --- |
| `preflight.json` | Ubuntu 主入口失败：候选 test_node_oracle.py 的受控文本 fixture 未显式 encoding |
| `preflight-utf8.json` | `1d793cc6e3dc03f15354a41700e1ad0c92fdde0f` 的主入口通过：脚本语法、能力生成、events 嵌入、文本编码、锁与 CI 合同 |
| `source-inventory.json` | 上述固定头的供应原件审计、207 项配方、两供应精确 delta、父规格/设计原字节及唯一上下文路径 |

`1d793cc` 只为既有 controlled-proc fixture 指明 UTF-8，不改变工具监督行为或任何
SDK 配方文件。失败原件保留；未放松编码检查。Ubuntu-22.04 通过正式
`python3 -B scripts/dev.py preflight` 执行，缓存仍指向物理主 `.cache/`；
子 Git 仅本次进程设置 `core.autocrlf=input`，没有 GIT_DIR 或全局配置改变。

## 后续责任

05 与 11 原供应的双平台执行及 fixed Oracle 结论继续只证明原供应；controlled
fclose 失败仍为 cleanup-incomplete/destroy BUSY，不以进程结束签发 native 清理。
06 shared default、CJS constructor-value 接缝与 05/06/11 实际组合必须由新实施者
形成具体实现、独立审查，再固定新普通供应并重新验收。09 引擎输入未进入此合并。
当前 frontier 为 06/07/09，12 虽已满足 11，仍等待 08。未运行 CI、推送、PR、
全量重复回归或工作树清理；所有旧 raw 和原工作树由根协调者继续管理。
