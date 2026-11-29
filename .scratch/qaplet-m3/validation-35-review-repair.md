# 第 35 票续审修复

修复提交 `fde59100198dbab491cf0ac5ee68345ced3b7dd7` 基于交接 `2610e7a`，包含此前
已接收的集成头 `5d3944a`。原 `e663edc` 供应与[验证记录](validation-35-signals.md)
保留其执行范围。原件基目录为 `C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/`。

- CLI 在解析全局预算前安装协作中断入口，选择 Node 后才切入按身份路由。
  owner 停止 Runtime 路由时封存信号掩码，之后的信号可取消 Host 输出等待且保留
  已选择的应用或失败状态。POSIX 最终只将选中的信号恢复默认并向本进程重投。
  CLI 的其他处理器和有限唤醒资源存续到进程退出。Windows 保留 Console 信号入口
  至 `ExitProcess`。
- 引擎 owner polling 使用预先 intern 的 atom 读取私有 EventEmitter 数据。无监听的
  信号通过既有应用终止 latch 展开，保留已记录的核心首因。已订阅的信号等到原有
  owner 派发边界，回调和检查点顺序保持原有合同。
- 包外宿主分别验证满队列时 stop 先发布和信号回调先领取。后者经实际 Host 回调
  阻塞，等待普通线程接收 stop，恢复后禁止剩余 JS 和业务交付。等待交接的受控
  `poll` 闸在 owner 清空 wake 后放行普通线程发布信号，再执行真实 `poll` 并读到
  `POLLIN`。此用例与受控 `send` 错误分别留证。

## 定向复现

- Linux 暂停 stderr reader 后，`35-blocked-diagnostic/report.json` 中旧供应的
  malformed budget 以 `-2` 结束，最终应用错误超过监督期限。重链接对照
  `35-blocked-diagnostic-overlay/report.json` 中两条路由都以 1 回收。
- Windows 私有 Console 的 `35-windows-blocked-{red,green}-*/report.json` 每次只有
  启动器与目标进程，stderr 预填 4096 字节。malformed budget 从 2 恢复到 1，
  最终诊断从超时恢复到约 2 ms 返回 1。两条绿测均由真实 Console Ctrl+C 唤醒。
- `35-late-sigint/report.json` 的原供应带受控 shim，选中的 SIGTERM 被竞争
  SIGINT 改为 `-2`。`35-late-sigint-overlay/report.json` 在实际选中 SIGTERM 的
  `sigaction` 之后发送竞争信号，wrapped 与 unwrapped 均为 `-15`，stderr 保留
  `late SIGINT` 闸标记。
- Linux `35-busy-default-signal/report.json` 的旧供应触发核心 deadline。相同实际
  信号在 `35-busy-default-signal-overlay/report.json` 中约 8 ms 结束，取得与固定
  Node 相同的 `-15` 和空 stderr。新增的 busy fixture 用同步 sidecar 证明已进入
  stdout 回调，再注入信号。Linux PTY 与 Windows Console 均验证了无监听默认终止
  和有限同步回调先完成、然后派发已订阅信号的顺序。两端用同一 sidecar fixture 对
  `e663edc` 的红测仍取得核心 `DEADLINE_EXCEEDED`，原件位于
  `35-repair-targeted/profile-red-*`。
- `35-repair-targeted/` 保留原重链接 APE、包外 C 命令与原始输出。两端均通过
  普通 C、受控 `poll` 交接、受控 `send` 拒绝。重链接的 SDK 输入使用 `e663edc`
  静态归档，新增对象由 Ubuntu 供应。原生 Windows 使用同一 APE 字节。定向证据
  独立于完整锁定 SDK 供应和同字节重放。

## 固定供应与重放

Ubuntu 从 `fde5910` 完成 116 条 SDK 命令及固定输入前后验证。供应原件位于
`35-sdk-fde5910/`，消费原件位于 `35-signal-acceptance-fde5910/`。无 npm 输入。
随后合入集成跟踪文档 `fe034fa`，产品、SDK 配方和验证入口字节相同。

| 对象 | SHA-256 |
| --- | --- |
| `workflow.json` | `477a4e6fb048f5c4846cbe806bcf85c74047ff8a215b13acc7a692c8aa2f3381` |
| `sdk-build.json` | `89ef5c2683925d1c397d14aaec423ac274dec328ff56df78984abf22052c6820` |
| SDK 配方，1191 个文件 | `f14c63f1d69fcb80d92e1354c444ac623825bb7d98ceb1024cdc70e2048a7c1b` |
| SDK 聚合 | `1a08cb38f0c187faf65fe3a96bc54ec2f63ec528775e9fba2e42e3a58fbe4ad9` |
| `artifacts/qaplet.com` | `e34dca8b842330950b810f9478d354d80aaee13b91d301b985da4d228abe8068` |
| `artifacts/qaplet-sdk.zip` | `3bca6f75812bb7dab55552b548d366a788daee5c8bbf6a3d54db48f139c21a8e` |
| `artifacts/sdk/lib/libqaplet.a` | `009329956c965a07c98609182e2418d6e7e27a0c4101a00a27be8abfa680791d` |

- 固定 CLI 在 Linux 真控制 PTY 通过九项，Windows 真私有 Console 通过八项。
  两端使用完全相同的 Ubuntu APE 字节。固定 Node v24.21.0 仍使用原有锁定 flags，
  新 fixture SHA-256 为 `65d05f93d08d9bc218d63881a3c71d7b461983820679e4a997171bd2ca414d9e`。
  Linux Oracle 九项通过。Windows Oracle 八项的信号、顺序和退出结果一致，默认 raw
  终止的既知 Console 输入模式差异保持独立 fail。Windows 实投为 Console SIGINT。
- 旧 CLI 协作 stop 重放通过 Linux 八项及 Windows 四项。原件为 `legacy-linux.json`
  和 `legacy-windows.json`。PE 回调反汇编 `windows-handler.disasm` 通过锁自由／MS ABI
  入口检查，SHA-256 `fb5513481a0a0df92ab819236be20dc725fdf17d6a6cece411fe9b24860d801d`。
- Linux 阻塞诊断在 `35-blocked-diagnostic-fde5910-gated/report.json` 逐项确认
  `/proc/PID/wchan` 为 `do_sys_poll`，应用错误另外拥有同步模块闸。原协作 CLI 和
  修复制品都返回 1，之前 `e663edc` 的 malformed budget 返回 -2，应用错误超过
  监督期限。保留用固定 sleep 的首次验证，其中一条在达到诊断阶段前被信号结束。
  Windows 相同封装制品在真正满 stderr 时两条均返回 1，原件为
  `35-windows-blocked-fde5910-*/report.json`。
- `35-late-sigint-fde5910/report.json` 使用此次固定 SDK 与 CLI 编译对象重链接独立 shim。
  竞争 SIGINT 后仍返回原生 SIGTERM `-15`，与无 shim 的同一固定制品一致。
- 包外 SDK 普通、受控 wake 拒绝、受控 wait handoff 在 Ubuntu 各通过一项。Windows
  核对并重放同一普通／受控 APE 及脚本字节，三项均通过，每项报告原生清理完成。
  此处的真实系统投递以 CLI 用例为证，`send`／`poll` 闸单独标注为受控条件。

| 消费原件 | SHA-256 |
| --- | --- |
| `sdk-linux.json` | `6514038e1d65844d3d3e5228caab42ee73397de2880dbba24fe11464065b98aa` |
| `sdk-windows.json` | `9775fe83a1f87561dafba6384e3beb9da60f10a51c0179d7ae575c0bf5f3df82` |
| `sdk-host/qaplet-node-signals.com` | `6d1de3da7e7e0b030f3bf5ff03218117aec56656ac0ae12079e648e9c302ed78` |
| `sdk-host/qaplet-node-signals-wake-fault.com` | `c3fa22c84498fb830a41f0126b82ee8ee70c08076eecc7922fcb475b1dabf50e` |
| `sdk-host/node-signals-sdk.mjs` | `fc94ee27a5147dcf08555d770066423fc714cc45cecb92fefc37c627ae5570c2` |

仓库预检、能力生成、process 与 events 嵌入检查、12 项能力合同以及工作树空白检查
通过。其他原生宿主、实际 64 KiB 与耐久范围仍为未运行。
