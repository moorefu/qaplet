# Qaplet CI Batch 2 真实 lane 迁移清单

状态：盘点完成，按 P0 盘点、P1 基础真实 executor、P2 公共 C、P3 Oracle/历史 lane 的顺序迁移。

盘点来源是当前检出的 `.github/workflows/m0.yml`、`.github/workflows/m3-acceptance.yml`、`scripts/m3_ci.py` 和 M0 直接调用的专用脚本。当前 M3 workflow 有 54 个 `m3_ci.py run --lane` lane，M3 supply 还直接构建 36 个公共 C consumer。旧路径暂时保留，迁移完成前不删除旧 executor。

## 迁移规则

- `contract_id` 是新 runner 的唯一选择键。
- `target_id` 和 catalog applicability 决定是否执行，不读取旧阶段名。
- 每个 receipt 必须包含 command、input digest、producer lineage、target facts、workload 和状态。
- `legacy`、`m2-c9`、Oracle continuity、长 mixed 和 soak 只进入 Qualification 或兼容回放。
- `sdk.py matrix`、`startup.py matrix`、`full-core` 和 M3 gate 只做 evidence aggregation，不登记为新的产品 executor。

## M0 直接执行路径

| 旧入口 | 真实动作 | 新 contract_id | 目标 | 迁移批次 | 当前状态 |
|---|---|---|---|---|---|
| `make check` | 静态合同、foundation、bootstrap 和当前回归聚合 | `planner.contract_suite` | `linux-x64` | P0 | aggregation，不能作为单一产品 lane |
| `fetch_locked_toolchain.py`、`quickjs_source.py`、`ape_helpers.py` | 锁定输入获取和身份校验 | `input.lock_integrity` | producer | P1 | 已有 semantic contract，需真实 receipt |
| `build-ape` | Core APE producer | `runtime.portable_supply` | producer | P1 | producer executor |
| `startup_loaders.py build` | loader bundle producer | `runtime.loader_bundle` | producer | P1 | producer executor |
| `sdk.py build` | sealed SDK producer | `sdk.public_abi` | producer | P1 | 现有 catalog，需真实 receipt |
| `sdk.py run` | SDK Host、lifecycle 和公共 ABI | `sdk.public_abi` | Linux canonical，其他 native differential | P1 | 现有 executor 需接入 |
| `sdk.py package-consume` | package-external SDK consumer | `packaging.sdk_external` | Linux canonical | P1 | 需接入 |
| `sdk.py fault-consume` | SDK creation rollback fixture | `runtime.resource_failure` | Linux canonical | P1 | 需接入 |
| `sdk.py cli-consume`、`sdk_cli.py` | public CLI consumer 和 Windows diagnostics | `sdk.public_cli` | Linux/Windows applicability | P1 | 需接入 |
| `sdk.py matrix` | native SDK receipt 聚合 | `evidence.sdk_matrix` | selected targets | P0 | aggregation，禁止作为新测试 |
| `m2_waker.py` | socket wake producer/consumer/Guest | `host.socket_wake` | Linux native，64 KiB Guest | P1 | 需接入 |
| `m2_stdio.py` | pipe、stdio、borrowed input | `host.stdio_borrowing` | Linux/Windows，64 KiB Guest | P1 | 需接入 |
| `m2_process.py` | process argv、inheritance、reap | `process.child_lifecycle` | Linux/Windows，ARM smoke | P1 | 现有 contract，需接入 |
| `m2_tty.py` | terminal lease、Console、TTY | `host.tty_lifecycle` | Linux/Windows/Darwin applicability | P2 | 需接入 |
| `startup.py run` | Core startup on measured host | `runtime.startup` | Linux canonical，native differential | P1 | 现有 contract，需接入 |
| `startup.py matrix` | startup receipt 聚合 | `evidence.startup_matrix` | selected targets | P0 | aggregation，禁止作为新测试 |
| `native_io.py build/run` | native I/O producer and host consumer | `host.native_io` | native applicability | P2 | 需接入 |
| `pages64k.py build/run-native` | native 64 KiB deep probe | `guest.page_size_probe` | actual ARM64 page gap | P2 | 需接入 |
| `guest_inputs.py`、`arm64_guest.py` | guest input、manifest、TCG guest、import | `guest.system_page_matrix` | 4 KiB/64 KiB only when selected | P2 | 需接入 |
| `sdk_guest.py export/import` | SDK Guest contract | `guest.sdk_compatibility` | actual 64 KiB gap | P2 | 需接入 |
| `full-core`、`ci_tiers.py gate` | receipt、artifact、job gate 聚合 | `evidence.core_gate` | gate target | P0 | aggregation，禁止作为新测试 |

## M3 `m3_ci.py run` lane

除特别标注外，`native` job 当前把 lane 复制到五个 native target。迁移后由 catalog applicability 重新生成目标矩阵。

| 旧 lane | 新 contract_id | 当前适用目标 | 负载/证据 | 迁移批次 | 状态 |
|---|---|---|---|---|---|
| `startup` | `runtime.startup` | Linux canonical，native differential | startup receipt、host facts、lineage | P1 | 现有 contract |
| `legacy` | `compatibility.legacy_continuity` | Qualification only | historical receipt | P3 | 只读兼容 |
| `lifecycle` | `runtime.resource_lifecycle` | Linux/Windows/ARM smoke | lifecycle receipt | P2 | 需接入 |
| `mixed` | `runtime.mixed_resources` | Linux/Windows/ARM smoke | mixed receipt | P2 | 需接入 |
| `path-url-intrinsics` | `filesystem.path_intrinsics` | native applicability | case receipt | P2 | 需接入 |
| `oracle` | `compatibility.node_oracle` | x64 canonical/differential | Oracle receipt | P3 | Qualification/RC |
| `numeric-nan-profile` | `compatibility.buffer_nan_profile` | Oracle applicability | differential receipt | P3 | Qualification/RC |
| `package-cache-files` | `packaging.package_cache_files` | Oracle applicability | package receipt | P2 | 需接入 |
| `module-format-os` | `modules.module_format` | Oracle applicability | module receipt | P2 | 需接入 |
| `cjs-root-metadata` | `modules.cjs_root_metadata` | native applicability | root metadata receipt | P2 | 需接入 |
| `commander` | `compatibility.commander_oracle` | x64 Oracle applicability | application/oracle receipt | P3 | Qualification/RC |
| `commander-host` | `host.commander` | native applicability | host receipt | P2 | 需接入 |
| `clack` | `compatibility.clack_oracle` | x64 Oracle applicability | PTY/Oracle receipt | P3 | Qualification/RC |
| `signals-cli` | `host.signals_cli` | Linux x64、Windows x64 | signal/PTY receipt | P2 | 需接入 |
| `m2-c9` | `compatibility.c9_cycles` | Linux x64、Linux ARM64、Windows x64 | historical 1000/100 cycles | P3 | 只读兼容 |
| `format-c` | `sdk.public_c_module_format` | linux-x64 canonical | 22 cases + raw report | P2-A | hosted pass [51344932801](https://github.com/moorefu/qaplet/actions/runs/51344932801) |
| `format-faults-c` | `runtime.format_faults` | native applicability | controlled failure receipt | P2 | 需接入 |
| `process-view-c` | `process.child_view` | native applicability | process receipt | P2 | 需接入 |
| `event-listeners-c` | `runtime.event_listeners` | native applicability | event receipt | P2 | 需接入 |
| `event-warning-retirement` | `runtime.event_warning_retirement` | native applicability | warning lifecycle receipt | P2 | 需接入 |
| `process-diagnostics` | `process.diagnostics` | Oracle/native applicability | diagnostic receipt | P2 | 需接入 |
| `tty-c` | `host.tty` | Oracle/native applicability | TTY receipt | P2 | 需接入 |
| `readline-c` | `host.readline` | native applicability | console receipt | P2 | 需接入 |
| `readline-terminal` | `host.readline_terminal` | Oracle/native applicability | PTY receipt | P2 | 需接入 |
| `checkpoint-c` | `runtime.checkpoint` | native applicability | checkpoint receipt | P2 | 需接入 |
| `path-url-c` | `filesystem.path_url` | native applicability | filesystem receipt | P2 | 需接入 |
| `path-url-engine-c` | `filesystem.path_url_engine` | native applicability | engine pressure receipt | P2 | 需接入 |
| `exit-finish-c` | `runtime.public_c_exit_finish` | linux-x64 canonical | 27 cases + raw report | P2-A | hosted pass [51344932801](https://github.com/moorefu/qaplet/actions/runs/51344932801) |
| `exception-c` | `runtime.exception` | native applicability | exception receipt | P2 | 需接入 |
| `resource-termination-c` | `runtime.resource_termination` | native applicability | resource receipt | P2 | 需接入 |
| `json-c` | `sdk.public_c_json` | linux-x64 canonical | 8 cases + raw report | P2-A | hosted pass [51344932801](https://github.com/moorefu/qaplet/actions/runs/51344932801) |
| `abort-c` | `runtime.abort` | native applicability | abort receipt | P2 | 需接入 |
| `abort-engine-c` | `runtime.abort_engine` | native applicability | memory/GC receipt | P2 | 需接入 |
| `package-c` | `packaging.package_resolution` | native applicability | package receipt | P2 | 需接入 |
| `package-controlled-c` | `packaging.package_faults` | native applicability | controlled failure receipt | P2 | 需接入 |
| `files-c` | `filesystem.files` | native applicability | filesystem receipt | P2 | 需接入 |
| `buffer-c` | `runtime.buffer` | native applicability | buffer receipt | P2 | 需接入 |
| `stream-c` | `runtime.stream` | native applicability | stream receipt | P2 | 需接入 |
| `stream-budget-c` | `runtime.stream_budget` | native applicability | budget receipt | P2 | 需接入 |
| `stdio-c` | `host.stdio` | native applicability | stdio receipt | P2 | 需接入 |
| `util-console-c` | `host.console_util` | native applicability | console receipt | P2 | 需接入 |
| `sync-files-c` | `filesystem.sync_files` | native applicability | filesystem receipt | P2 | 需接入 |
| `async-files-c` | `filesystem.async_files` | native applicability | async I/O receipt | P2 | 需接入 |
| `cjs-interop-c` | `modules.cjs_interop` | native applicability | module receipt | P2 | 需接入 |
| `cjs-controlled-c` | `modules.cjs_controlled` | native applicability | controlled failure receipt | P2 | 需接入 |
| `execution-c` | `runtime.execution_control` | native applicability | execution receipt | P2 | 需接入 |
| `child-sdk-c` | `process.child_sdk` | native applicability | child lifecycle receipt | P2 | 需接入 |
| `builtin-capabilities` | `runtime.builtin_capabilities` | native applicability | capability receipt | P2 | 需接入 |
| `typed-capabilities` | `sdk.typed_capabilities` | Oracle/native applicability | type receipt | P2 | 需接入 |
| `signals-c` | `host.signals` | native applicability | signal receipt | P2 | 需接入 |
| `relocated` | `sdk.relocation` | native applicability | relocation receipt | P2 | 需接入 |
| `product-cli` | `sdk.product_cli` | native applicability | CLI receipt | P2 | 需接入 |
| `full-mixed` | `runtime.endurance_mixed` | Qualification/RC only | 10,000 mixed receipt | P3 | 移出普通 PR |
| `soak` | `runtime.endurance_soak` | Qualification/RC only | 1h soak receipt | P3 | 移出普通 PR |

## M3 supply build consumer

`m3_ci.py` 的 36 个 `build-*` 子命令对应公共 C/Host consumer。它们与上表的同名 run lane 共享 contract_id，build receipt 作为该 contract 的 producer phase，不得再由每个平台重复编译。当前命令集合如下。

`abort-c`, `abort-engine-c`, `async-files-c`, `buffer-c`, `builtin-capabilities`, `checkpoint-c`, `child-sdk-c`, `cjs-controlled-c`, `cjs-interop-c`, `commander-host`, `event-listeners-c`, `event-warning-retirement`, `exception-c`, `execution-c`, `exit-finish-c`, `files-c`, `format-c`, `format-faults-c`, `json-c`, `package-c`, `package-controlled-c`, `path-url-c`, `path-url-engine-c`, `process-diagnostics`, `process-view-c`, `readline-c`, `readline-terminal`, `relocated`, `resource-termination-c`, `signals-c`, `stdio-c`, `stream-budget-c`, `stream-c`, `sync-files-c`, `tty-c`, `util-console-c`。

## 接入顺序

### P1，先接入真实基础 lane

1. `runtime.startup`
2. `sdk.public_abi`
3. `packaging.sdk_external`
4. `runtime.resource_failure`
5. `process.child_lifecycle`
6. `host.stdio_borrowing`
7. `host.socket_wake`

这些 lane 使用已有 M0 供件和现有脚本，先实现真实命令执行、receipt 转换和 gate 复核。Batch 2 当前已接入 `verification_runner.py` 的 compatibility adapter。runner 会从 producer manifest 推导供件根目录，执行原脚本，读取原始 report，并只在进程返回值和原始 report 都为 pass 时签发 pass receipt。

### P2，接入公共 C 和平台差异 lane

按 runtime、host、filesystem、process、sdk、packaging 分组迁移，先 catalog 再 executor。每组迁移后验证同一 `contract_id + target_id + input_digest` 只产生一个 receipt。

- [x] [Core 门禁](https://github.com/moorefu/qaplet/actions/runs/51332482556)通过后启动第一组公共 C 迁移。Linux x64 的七条 P1 合同只由 hosted job 执行，聚合门禁合并它们和矩阵中其余合同的 receipt。
- [x] [公共 C 验收](https://github.com/moorefu/qaplet/actions/runs/51344932801)在 `530d5bee` 通过上表三条 P2-A 合同。Ubuntu producer 使用同一 SDK 编译五个可执行文件，Linux x64 consumer 执行 57 个用例。兼容 CLI 与新 runner 共用驱动。命令、摘要和 receipt 路径见证据包内的 `public-c-migration.json`。
- [ ] 其余 33 个公共 C consumer 待逐项分类和迁移。其他直接执行路径与平台支持范围保持不变。

### P3，最后迁移兼容和长测 lane

`legacy`、`m2-c9`、Oracle continuity、`full-mixed` 和 `soak` 只在 Qualification/RC 运行。它们不会进入普通 Push 或普通 Integration 的 required contract。

## Batch 2 验收清单

- [x] 盘点出的 M0 基础 lane 已有唯一 `contract_id`，M3 公共 C lane 仍按 P2 逐组登记。
- [x] M0 基础 lane 的 run 已绑定 producer manifest、command 和 input digest。
- [x] WSL2 已完成唯一 producer 真实构建，七条 P1 receipt 均通过本地 gate，完整 lineage 检查通过。
- [x] 缺件、原始报告失败、未选择三类负向测试分别生成 `blocked`、`fail`、`not_selected` receipt。
- [x] 至少 runtime、host、SDK、packaging 的真实 receipt 通过 hosted Ubuntu gate。run `51048408585` 的 `batch2_hosted` job 生成七条 pass receipt、pass gate 和完整 lineage。
- [ ] hosted receipt 与 WSL receipt 的 input digest、consumed artifact digest 和结果完全一致。最新同源比较使用 source commit `6639fc8b6024dd7207f29d443bcd0ab9702b5feb`、相同 `SOURCE_DATE_EPOCH` 和相同七条合同，报告为 `out/p15-repro/wsl-vs-hosted-epoch.json`，结果为 `mismatch`，每条合同的 `difference_kind=build_non_reproducible`。七条合同的 status、source commit、workload、result cases 和 lineage checks 相同，但 producer artifact 与 input digest 仍不同，因此未将它们标记为可复现一致。
- [x] P1.5 已生成 producer `input_summary`，分别记录 source tree、submodule、toolchain lock/archive/expanded tree、QuickJS tree、patchset、APE helper、loader、build script、recipe、compiler/linker identity 和规范化环境摘要。新的 producer manifest 必须保留这些字段，旧 manifest 不回填为新证据。
- [x] P1.5 已将 full qualification gate 的 41 条 failure 逐条登记到 `out/p15-failure-inventory/failure-inventory.json`。41 条均有分类，`unknown_failures=0`。当前分类为 29 条 workflow orchestration、5 条 not implemented、2 条 release scope、5 条 platform expected failure。此清单记录 gate 原始状态和 evidence bundle 中观察到的原始报告状态，不能把这些记录勾选为 gate pass。
- [x] receipt 含 command、input、lineage、target facts、workload 和状态。
- [x] `not_selected` 只由 planner 产生，不能由 runner 伪造通过。
- [ ] `sdk.py matrix`、`startup.py matrix`、`full-core` 没有新的产品 executor。
- [x] network lane 当前尚未在 M0/M3 workflow 发现，已登记为 `network.not_implemented`，不得伪造成功。
