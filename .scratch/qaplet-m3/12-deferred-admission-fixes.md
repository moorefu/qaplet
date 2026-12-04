# 12 第二轮审查修复交付

2026-11-19：从集成 `bc71a449` 新建独立分支，合入尚未接收的候选 `51801acf`，union 保留双方 journal／aggregate contexts 及 Design Spec reference。Status 仍 ready-for-agent，Execution 仍 in_progress；本交付不自签接收，不改变父规格、design 或 ADR 0008–0012。

## 两项修复

[第二轮完整复审聚合](review-12-fix.md) 的 Spec P2：canonical ESM guard 在真正未知扩展 fallback 之前，用与 CJS／main 共用的 classifier 识别 `.json/.node/.wasm/.ts/.mts/.cts`，返回 TypeError／ERR_QAPLET_UNSUPPORTED。没有提供这些格式或互操作；真正未知 `.xyz` 仍 TypeError／ERR_UNKNOWN_FILE_EXTENSION，正文不执行。保留 request-kind、canonical target 与 leading-dot/extname 边界，现有41个 causal cases 不变。新6项是 B20 产品错误合同，不宣称 Node parity。

Standards P3：四处 source／package／canonical reader 共用 typed `qaplet_source_reserve` 与 `qaplet_source_open_complete`。locked admission 保留终止首因、OPEN 和 room 检查；pending reservation 只占容量，OS open 成功才原子转为 actual HANDLE/fd 与 peak，失败只撤销 reservation。caller 各自构造错误，legacy source accounting 仍按原条件跳过；既有 shared close、unknown ownership／first cleanup failure 保留。generic reserved field 与 room subtraction 与并行26修复同名同义；本票只引入该准入前置，不合入26功能、不增加依赖或宣布26接收。

## 因果检查与供应

六份 independent reviewer driver／target 原字节先在旧 SDK 上红色，另加公开 SDK POD＋受控 named OS open failure：source／package／CJS Linux3、Windows4（含受控 realpath ENOLINK→CreateFile refusal）均旧 archive 红→固定 derivative 绿；失败时 actual current／peak 不变，之后同目标成功重试并完成真实 close/quiesce/destroy。canonical failure 是受控 OS 边界，不冒充实际 junction 成绩；actual OS 另跑。

两次 prototype packaging-only 失败（缺 ARM base archive；已有 `.aarch64` 目录）原目录／脚本／raw logs 保留，不记为产品失败或普通供应。后续完整 derivative 明确 NONORDINARY；固定 engine bytes 未更改。

普通产品／fixture／recipe 源 `9394f9881542111a49291d2eaa7a6f8df4f86c6c` 在 Ubuntu 经 MAIN `scripts/dev.py --repo MAIN --source-ref FULL_SHA build-sdk --temp-root /tmp` 固定供应；构建期间没有编辑源。MAIN `out/qaplet-m3/12-deferred-fix-sdk-9394f98/{workflow.json,sdk-build.json}` PASS：

- recipe `f8c6ec02763a40c3d13e669fe8a69eaa6189a6e55dee4b7da5adca260129a27c`
- SDK `5437ac45f95c5c46310b43ee0cad74fb1d54b479eb7bf69e4a6b3c6d4666a7c2`
- ZIP `cf590eff9da182282800a67360b965855a2a5a8b83244ec434af89d255320784`
- CLI `e127e2d06aff11bf726760dea6c90e096d21f881088f317fde352a1d3651e1be`
- Host `659dc031659dd55819e19715d543d76b6f6e38b7c4037686b76a6b2569bc7fc7`

584份 recipe inputs 的 own raw／frozen Git／供应快照字节已逐份相等。仅在 exact `raw.replace(CRLF,LF)==HEAD` 后规范化6份 own 新 driver、20份 own inherited recipe inputs，preimages／逐份证明保留；没有改旧 worktree、SDK、packet 或原件。

## 当前执行与范围

公开 CLI 两宿主各41 PASS；已识别未提供格式两宿主各6产品合同 PASS；captured URL hardening 两宿主各1 PASS；actual OS Linux8／Windows2 PASS，Windows optional file-symlink privilege 继续 not_run。两轮未改 independent reviewer 原件两宿主各11 PASS（deferred6不作Oracle parity）；actual original Node mutation 两宿主各2 PASS。NUL／emoji 公开 CLI raw bytes 两宿主均 `6100f09f98800a`。

sealed SDK public header／archive 的包外 C：Linux33／Windows32 PASS，保留实际 held executor 负例、unknown-close 容量／first cleanup cause、allocator 首因与新 OS open refusal／recovery。初次当前 C 执行的 tmp source/object 后验不可读，原因unknown，无原 object SHA；实际原件成功报告保持，不以重建填补。另一次独立 evidence-only 观察执行在 compile 完成前后保留新实际 object，绑定其自己的 single link／repack／execution，不改变 SDK source、assertions 或已有行为范围。

完整 SDK 目录逐 case 180秒、三条 actual regular-file stdio、bounded actual reap：Linux235 PASS；Windows234 PASS＋1 optional file-symlink privilege blocked，required nonpassing 为0。此 adapter 仅改变外部 stdio 路由，不改 SDK 源、assertions 或 optional 分类；actual entrypoint／module／argv 另绑定。

own `out/12-deferred-fix-local/workflow.json` PASS：527 tests、248 explicit skips，actual system C bootstrap PASS。原历史 engine45／loop68／1000 lifecycle、旧平台／受控 allocator 及20个 tmp path-only alias 保持其旧身份与证明边界；未重建缺失原件或把旧成绩归到本源。macOS／ARM64／64K／正式M3门禁未新增运行。

当前 raw／命令／退出与清理、selected causal objects／chain 与 parent sealed pointers 由 MAIN `out/qaplet-m3/12-deferred-fix-evidence/evidence-index.json` 分层索引；旧 SDK／source／packet 保持原位置，不递归复制。包外 C、mutation bytes audit 与当前对象链的最终成绩补记于交付收据；root 仍需审计并作 fresh 完整双轴复审及合并验收。
