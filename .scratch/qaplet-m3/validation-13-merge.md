# M3 第 13 票合入验收

2026-11-27，`codex/qaplet-m3` 以 `601d8efd2440edfe917b4e4a1572c4ef28a4d3f8` 无快进合入。第一父提交为已接收的 `a2afc4cb96260e5b3760a22163bd0daabcae210a`，第二父提交为包含已接收第 17／18 票的最终候选 `d20fc7efad32c9d51ea4ef43074c46b9ba1ed1cd`。合并树与候选同为 `b319ed29bea849d74fe9d264dbebcfe1bd9cbeab`。

## 独立审查与实际执行

重新核验 `8fee9a0…c9974e8` 和 `427711a…d20fc7e` 的四个独立 packet。两轴最终均无行为缺陷或阻断，Standards 无规范违规，保留 `src/node_package_resolver.c:312` 多位置参数命名的可选维护建议。根聚合位于 `out/qaplet-m3/reviews/13-d20fc7e/review.md`。原 `8fee9a0` Windows 目录请求失败、相关原版对照和 `427711a` Windows 尾部反斜杠失败继续归属各自候选。最终 Windows 以原始根 fixture 字节重放通过。

Ubuntu 供应使用 recipe `99bb17bd5ffba49afc4e6112be586f73c3968b6fca3de3f3e50ce3827c0ac3df`，SDK `d84afb3f836d1b9a7ec49b9049ef023cc390c55713989086e1279832e8aff433`，ZIP `beb1c3301efd11fb418958ef7b1356a60c977f73b78e4d6654a65c0d86820fc1`，CLI `7b570c722843aa91d4246ffcc3147093e687749c2ee987f002821041fa0060d8`。Ubuntu WSL 与原生 Windows x86_64 消费同一供应字节，各通过七组公开验证、21 项封存包外 C、6 项 timer、4 项执行预算与 1 项 timer／performance 组合。适用差分对照为固定 Node v24.21.0。Windows 文件符号链接因实际 WinError 1314 标记为可选 `not_run`，两项 POSIX 字面反斜杠用例在 Windows 不适用。一个 Windows 专属路径用例在 Linux 不适用。

第 13 票工作树 `out/qaplet-m3/13-final-d20fc7e-selected-evidence.json` 只读重放后与原件逐字节一致，SHA-256 为 `69bf85cbe56b9f88e4ec41074c2b08d08fff67c3f46ab7ae14b0e8bd946d529b`。它连接当次供应、双宿主原件、前序失败及各自的日志。

## 主工作区核验

995 个 recipe 文件在主工作区、Git index、候选 Git blob 和冻结供应源码中逐字节一致。Windows 为一个 recipe Markdown 文件转换了换行，保存 CRLF 原像后恢复到冻结 LF，Git blob 相同。其他逐字不同的 182 项非 recipe 文件全为 CRLF／LF 差异。Ubuntu 22.04.5 WSL x86_64（4 KiB）真实运行预检、上下文、能力与类型生成一致性、11 项能力合同、17 项 Oracle 合同（两项明确跳过）、2 项验收环境合同及 1 项 Core 空证据拒绝检查。全部命令与启动器均退出 0 并回收。合并差异通过 `git diff --check`。

主工作区原始日志和结束状态位于 `out/qaplet-m3/13-merge-d20fc7e/`。`premerge.json` SHA-256 为 `6eaa0dbf13142dafc27334d7f01009808331b1dd789a1df769eadfef9ebb1b35`，`merged.json` 为 `c4ba792ca158f93b836a17adb9a2a664982df77dc7014e38de4451d149a05e7f`，`ubuntu/validation.json` 为 `37e8a124066bd56633c11ab609a6669789a9ce7f625163d12c28463cd4322552`。

[第 13 票](issues/13-package-resolver-cache.md)声明的本地范围 `local_complete=true`，Execution 为 `completed`，Status 为 `ready-for-agent`。正式 M3、其他原生平台、实际 64 KiB 页、耐久、严格证据、独立 M2 欠项和发布门禁仍待验。
