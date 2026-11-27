# 20 审查修整与定向复验

Classification: aggregate。独立 Standards／Spec 审查基线为 `d19d581a3c74d874d71a485f95fa7069a235caf9...c04732125f746b505c481442e182c103e3d61e37`。本次固定产品为 `1b4c0af0ba4a142a4b2df040c1b0c5b617dc44e1`。此前 [e79d3fa 验收记录](20-validation.md) 及其 paired 原件保留原 source 和范围。

## Red 与修整

- 保留 MAIN `out/qaplet-m3/reviews/20-c047321/combined-tla-hook-windows/` 原版 Windows CLI 观察。两端原始 fixture SHA-256 `960e60427ed505b289a499d4e0a0befada2e159561f2914a6e805549db2c252e`。旧 CLI 与 Node 均使 exit hook 收到 13 并实际返回 0，旧 CLI 只输出 hook 错误字段。修整后的 CLI suite 复用逐字相同的 fixture。
- 先用已封装的 `e79d3fa` 公开头和两个静态归档，在 Ubuntu 包外编译新 C fixture。封装和提取原件保持字节不变，编译副本逐字比较。C 先验证 driver 真正返回 JS_EXCEPTION 与 hook 诊断，再在 M3 应用原因断言处失败。报告见 ownWT `out/20-review-c-red-e79d3fa/report.json`，SHA-256 `50771d0cc5e8465be82561ac43f992ad0d810a86bc8ab88cdb0223773a8e9a2f`。冻结 C 源 SHA-256 `99e72789f5d7991ebc2a5fbd886b6f20a91c7f09d9df7b5a28b8db8810d75e52`。负向退出后外层已回收，该 case 本身未证明 Runtime 原生退役。
- 相对路径 Windows CLI 红线保留于 ownWT `out/20-review-cli-red-e79d3fa-win/`。旧封装只失败新增组合，其余 10 项通过，隔离 cwd 中的原始 hook marker、异常和 OS 零码保留。
- Owner 在 final exit hook 已领取且实际抛出普通异常时保留既定的未结算应用原因和根 PENDING，相邻公开 driver 提供 `UNSETTLED_ENTRY` 和实际 JS_EXCEPTION 诊断，应用保留显式零码。决议前的 Core／stop 首因仍经原终止路径，未结算分支只在无该首因时执行。终态关闭普通工作入口，强退出／nextTick／Promise 处理沿用已确认范围。
- Matrix 独立以 `20-unsettled-custom`、Linux x64／Windows x64 注册预先选择非零码时的诊断差异。Qaplet stderr 含 UNSETTLED_ENTRY，固定 Node stderr 为空，应用码与实际 OS 退出一致。两侧类型分别由 declaration 和 setter_declaration 结构字段生成，生成器校验遗漏／错误写型和漂移读型。Ubuntu 嵌入与能力 `--check`、12 个 capability contract 通过，日志在 ownWT `out/20-review-static-1b4c0af/`。

## 固定供应与 CLI 复验

Ubuntu 的 `scripts/dev.py build-sdk --source-ref 1b4c0af0ba4a142a4b2df040c1b0c5b617dc44e1` 供应原件位于 MAIN `out/qaplet-m3/20-sdk-1b4c0af/`，实际通过并回收。Git blob、快照、recipe 和封装核验见 MAIN `out/qaplet-m3/20-review-final-1b4c0af/supply-verification.json`，逐字检查 1,604 个 Git 文件、1,009 个 recipe 输入、795 SDK components、824 个分发文件及 823 个 ZIP 成员。

| 绑定对象 | SHA-256 |
| --- | --- |
| Recipe | `0059d8bed7c06993452fee94278651404a26770b436307bd9819937b88f7a54d` |
| SDK | `ba852195bbbcec1c4ae6a700bd77ca1d3b0702855b037ee97b1b2746feaa0a48` |
| ZIP | `364e75a9f013ee319c2abae3906d6ff991a86e04fcfb1c166a1d09aa7bed5d4a` |
| Core CLI APE | `c79e83a6e23853726ead0ac88f0b494933444fe66a811887f26940c1084055fb` |
| Canonical input | `405c79cb37a0753a4ac7daa6bc7004002fc365d6d2724f36fa4293df696d8637` |

Linux x86_64、Windows x86_64 各通过 11 个自然完成、28 个强退出、13 个 checkpoint CLI case。自然完成 runner 从调用目录接收实际相对 artifact、Oracle，以及 Ubuntu loader 参数，再以绝对参数进入独立 fixture cwd。两宿主运行同一 CLI APE，执行原件及固定 Node 归档／exe 身份保留于 `20-review-final-1b4c0af/cli-{linux,win}/`。新增组合两端 hook marker 均为 13，实际 OS 退出均为 0。Qaplet stderr 同时含应用 hook 的异常与 UNSETTLED_ENTRY，固定 Node stderr 同时含 TLA 警告与 hook 异常。当前使用仓库 fixture 与固定 Node，npm 输入沿用先前范围。

## 封装外 C 与交接

两宿主各通过 8 个公开 C case，原件在 `20-review-final-1b4c0af/c-{linux,win}/node-finish-consume/`。Linux 从新封装实际提取与编译，C 源摘要与旧封装红线相同，两宿主消费同一公开 C APE `bebfea9cb3885e59ed87a02e3ab767daf222ab0d64248a36c93f396d453f5a86`。Windows 在执行前后核对 APE。两个实际架构对象保存在 Linux consumer evidence 中，ARM64 范围为编译／链接。

组合 case 以公开驱动和应用／核心／native 快照检查 JS_EXCEPTION、UNSETTLED_ENTRY、PENDING、root 未结算、hook 参数 13、应用码 0、OPEN 与无核心首因，拒绝查询成功入口结果。退出 hook 排入的 nextTick、microtask、Promise reaction、immediate 都未形成新的用户续行，纯 JS backing 及公开 Host trace 分别检查。close、quiesce、destroy 通过。物理 work handoff／held worker、预算及 SDK stop case 同一供应复验，全部实际执行进程已退出并回收。

当前绑定索引 MAIN `out/qaplet-m3/20-review-final-1b4c0af/evidence-index.json`，SHA-256 `9d401ed2a005167d03231190af1bdc987670dae03b6f825324658155f7725543`，记录原审查 Windows CLI observation、旧 SDK C 红线、旧 CLI 红线、新供应及 paired 复验证据的独立摘要。旧 e79d3fa 的跨宿主 timer／package、强退出 C 和 Node 最终 exit microtask 差异保持原产品身份。

### 其他观察范围

Host callback 内的 drive／close BUSY 与 drive 前 stop 是已有公开观察。外部 producer 与最后一次 idle claim 的特定并发交错仍无专门触发证据。票 20 保留 `in_progress`，交独立复审和根接收。
