# 01 验收：固定 Node Oracle 与初始文件 CLI 差分

2026-11-18（Asia/Shanghai）；raw UTC 时间保留原值。实现从 integration
`679061c` 开始；本记录仅验收票 01 的输入与差分闭环。父规格保持原字节。

## 输入与真实身份

`toolchains/node-oracle.lock.json` 固定原版 Node v24.21.0 的 Linux x64/ARM64、
Windows x64、macOS x64/ARM64 五个 archive SHA-256。五个原 archive 已取得于
主工作区 `.cache/node-oracle/v24.21.0/`，独立摘要全部与官方 SHASUMS 一致。
`acquire-pinned-signature.json` 保存 archive、官方 checksum 与 detached
signature 身份；实际 `gpgv` exit 0，primary fingerprint 为固定的
`5BE8A3F6C8A5C01D106C0AD820B1A390B168D356`。官方 release-keys key 的原件来源、
Git blob、SHA 与 connector response 由主工作区 `out/qaplet-m3/start/`
`node-key-github-fetch.json` 保存；key SHA 固定于锁。签名取得与实际验签分开记。

Linux WSL Ubuntu-22.04：真实 x86_64、kernel
`6.6.87.2-microsoft-standard-WSL2`、page size 4096。Windows 实跑 Oracle 也是
原版 v24.21.0 x64，其独立真实 host/page 信息保留于各报告。实际 runtime probe
确认 `require_module=true` 且 package conditional exports 选中 `module-sync`，
不会选中更早的 `node-addons` 分支。固定 flags 为
`--require-module --no-addons --unhandled-rejections=throw`。不借用这些页信息
证明任何产品 ARM64/64K 成绩。

## 产品接缝与正负实跑

消费 03 初次 Ubuntu 供应的 SDK/CLI，supplier 为主缓存
`.cache/build/local-check/5e5a234aab1623994542f12d70ae1d0ab93203d2369f4afb65fb2fa35b156387/build.json`。
逐平台 `product-inputs.json` 独立绑定 supplier、build input snapshot、SDK recipe、
engine input snapshot、CLI/SDK archive 与 Linux loader 字节。这里仅调用公开
**legacy `run FILE`** 打通既有可运行文件行为，不把这份初始供应的 Node CLI
未完成状态填为成功。后续 `run --compat=node`、包外纯 C Node Host、具体 API
和真实资源责任继续由各责任票取得。

补充 Linux Node 模式实跑使用随后取得的 03 developer supplier
`.cache/build/local-check/1d9ea77114dc5f734d57be0941485121291ad410ee8ff092437f20cdd47c749a/build.json`；
CLI SHA `987fbf23eb0837039a39a4bd0deed5c27bf1c647f44c2cee9bb0c4fbb80880e2`。
其真实 dirty 源码输入与 SDK recipe 按原件保存，不替代 03 最终提交固定供应。

两端各自复制同一原始 fixture 字节，不加 wrapper。stdin 是同样的空 regular
file，stdout/stderr 为真实 pipe，记录 stdio profile 与实际 PID、退出、raw
日志/摘要。没有将受控探针等同于真实产品覆盖。

| 原件子目录 | 实际结果 |
| --- | --- |
| `public-linux-x64/bootstrap/` | pure JS 结果/错误 shape/因果断言 exit0 与 uncaught TypeError exit1/diagnostic presence 两例 match，suite pass |
| `public-win-x64-escalated/bootstrap/` | 同一 Ubuntu CLI 字节、同一两例 match，suite pass |
| `public-linux-x64-node-mode-dev/bootstrap/` | 03 新 developer supply 的 `run --compat=node` 同一两例 match；dirty snapshot 显式绑定，不是正式 pinned M3 完成 |
| `public-linux-x64/known-difference/` | 真实 `console.log` 目前缺失，具体 case/API/option/profile/platform 登记 mismatch，进程返回非零 |
| `public-win-x64-escalated/known-difference/` | 相同真实缺失为 mismatch，不晋级 console 支持 |
| `public-linux-x64-node-mode-dev/known-difference/` | Node 模式 developer supply 仍明确报告 console.log mismatch |
| `public-win-x64/bootstrap/` | restricted Windows context 两例 supervisor timeout，保留 run_failed；不是产品 stop/close/retirement 成功 |
| `missing-product-final/` | Oracle 两例实跑、产品缺跑，suite not_run/exit1 |
| `missing-oracle-final/` | 产品两例实跑、Oracle 原 archive 缺失，suite not_run/exit1 |
| `spawn-failure-final/`、`output-limit-final/`、`timeout-final/` | 单独受控监督器负测，分别 run_failed/exit1，始终 product_cleanup_claimed=false |

受控 comparator probe 的两个 endpoint 都明确为固定 Oracle，绝不冒充 Qaplet：
`controlled-linux-acceptance/`、`controlled-windows/` 留存正常/允许 race 的 match，
result、缺 error.code、错误偏序、超出范围及文件副作用五种具体差异的 mismatch。
逐字段 cwd/PID 规范化只在原值等于实测子进程身份时接受，未删除其他字段。
另有实际 foreign signer 对正确 checksum 签名且 gpgv exit0 的负例；因 primary
fingerprint 不在锁内被拒绝，独立于摘要损坏/缺包负例。

本票不引入 Runtime 产品资源、类型或能力声明；新子进程仅为测试监督器，具备
有限 deadline/输出上限和明确 supervisor reason。Qaplet 自身预算、首因、
stop/close 与 native quiescence 的产品事实仍按各公开责任票验收。

## 定向检查与原件保存

`python3 -B -m unittest discover -s tests/contracts -p test_node_oracle.py -v`
在显式 `QAPLET_NODE_ORACLE_CACHE` 下运行 8 个方法，包括七个实际 Oracle
比较子例与真实 foreign-signer 负例。Linux 原始测试日志与受控原件保留；Windows
原先 5 方法/七个 comparator 子例均通过。标准 preflight 最终 pass；先前 WSL
Windows `.git` pointer 失败、编码检查失败保留，不改写为通过。Linux preflight
仅为本次进程显式给定正确 `GIT_DIR`/`GIT_WORK_TREE`，没有更改全局配置。

全部原件初始位于实施 worktree `out/node-oracle/`；集成接收在删除 worktree 前
将整个子树保留到主工作区 `out/qaplet-m3/01-node-oracle-retained/` 并记录路径
映射。可复用 Node 原 archive 保持主 `.cache/` 原路径。报告与 raw 日志的原始
路径/摘要保持原值，不将复制后的路径伪装为原执行路径。

没有新增 CI、推送或 PR；macOS、Linux ARM64 产品实跑、实际 ARM64 64K、正式
M3 循环/长测与更广 API 尚未由本票执行，保持各自 not_run/partial 范围。
