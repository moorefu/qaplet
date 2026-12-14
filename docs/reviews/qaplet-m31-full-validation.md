# Cosmopolitan 5.1.0 候选的完整验收

从 `4deeeb1b` 的 [B2 记录](qaplet-cosmopolitan-5.1.0-upgrade.md)继续。提交 `d328a51b` 引入 B3，统一锁仍为 selected_pending_validation，未批准晋级。保留 A 的 `998e8a41` 回滚点、固定 Nightly 及官方 5.1.0 ZIP。QuickJS 为 28335104 和 15 个补丁。C 须等待 U04。长期镜像与 24 小时发布压力测试在各自的发布门禁内处理。

原 B2 清单 1,219 项在更改入口前已由 Ubuntu 全部复核。原报告及原始清单未改写。本文本地路径以 `out/m31-full/` 为根。`b2-preserved.sha256` 只将原清单中八个仓库输入路径指向事先核过摘要的快照。B2 历史成绩不授予 B3。

## B5 重发候选

原定资产 877709509 已无法从 GitHub 获取。提交 `221a3bc0` 的 Foundation 和工作流工具通过，M0、M3、SCM 和 Job 在下载阶段分别收到 HTTP 403、404、404 和 403。五原生矩阵未执行。保留[首版收据](../../toolchains/history/m31-877709509-cosmocc.acquisition.json)、[组件锁](../../toolchains/history/m31-877709509-cosmocc.lock.json)和 b4/preserved-inputs。A 和 B4 各有两份本地独立原件，字节数、摘要和完整 CRC 已核对，见 b4/archive-identity.json。远程不可变镜像仍待发布门禁。

经重新指定，[B5](../../toolchains/m31-5.1.0-b5.lock.json) 绑定 [3b5cef4a](https://github.com/jart/cosmopolitan/commit/3b5cef4ad7a0c6b5e7517491d97eaeae9565278c)、Release 481086811、资产 880037446。两份本地原件均为 443,880,999 字节，SHA-256 为 `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69`。候选锁摘要 `28773cd64c323663a459f4c718fbef5760423c632659799a842a914e193a510d`，input_id 为 `e1fc18e4f57a3d59f575eb7dca436ece4341eed44409c2f04844b2cbd260ba9a`。仍为 selected_pending_validation。QuickJS 保持 28335104，旧产品成绩不授予新归档。

两个 5.1.0 提交同父 9a654429。逐路径比较各自相对父提交的 Git blob，有 18 个路径不同，涉及 posix_spawn 的 fork 选择、Windows 轮询间隔从 200 ms 调为 33 ms 及工具打包等。ZIP 新增 13 项、已有 47 项内容变化、44 项模式变化，分类可重叠。双架构 libcosmo.a 和打包器均变化。27 项辅助源码按新 Git 树、对象 ID、长度和 SHA-256 全部复核，ape-m1.c 与归档所含源码逐字节相同。原始资料见 remote/b5-vs-b4-siblings.json、remote/trees-510-b5.json、b5/archive-delta.json 和 b5/selection.json。未推断完整 libc 源码映射。

Ubuntu 锁、下载拒绝和原件保护定向测试 31 项通过。B5 原生 I/O 在 Linux x64 和 Windows x64 分别通过 20 和 21 项，在 ARM64 全系统 64 KiB 来宾通过，18 项 I/O 合同与两项特权预检合同通过。Windows ABI 的 NTFS 四项、TCP、UDP、线程及脱离后的管道通过。detached-console 仍失败，文件和后台重定向均收到子孙两代输出，保留下述平台限制判定。见 b5/targeted.log、b5/io-b5、b5/b5-native-contracts.log 和 b5/root-contracts.log。首次离线检查在派生视图生成前因缺件被拒，保留 b5/offline-b5。

在 `6892e8b4` 上，Ubuntu 普通检查 844 项通过、271 项条件跳过。Fast all 实际执行 159 项及包外 C 编译。WSL 对工作区换行的判断不同，此次本地 SDK 标记为工作树有修改，仅作快速验证。断网第一轮 Hello 与 QuickJS eval 的 17 项及 CI 身份拒绝合同通过。对应原件在 b5/ordinary-check、fast、offline-b5-r2 和 b5-identity.log。后续加载器选路修复涉及 SDK 配方，须重新供应。

重发包的官方 ARM64 加载器通过 4 KiB 全系统来宾 I/O 对照。对同一对 pages64k ELF 使用相同资源重打包，在 64 KiB 全系统内核上，补丁版与供应 APE 摘要一致并退出 0；未修改源码版和随包版的两段余数均为 49152，实际均因 PT_LOAD 对齐错误退出 127。保留 `0001-preserve-load-alignment.patch`。原件见 b5/official-arm64 和 b5/alignment-control-r2。首次复打漏加 ZIP 资源，在最终字节比较时中止，保留 b5/alignment-control。

## B4 候选

当前[统一锁的 B4 快照](../../toolchains/m31-5.1.0-b4.lock.json)为 selected_pending_validation，SHA-256 为 `2172567c26c041a4054837ce39a29a65943e9df86d8bded740cc48a0586bec16`，input_id 为 `52d15f1d2cf3dd37ecb7f481e2e0b4e4081cf6bd9750ce96224de3a59ce26c75`。与 B3 相比，仅 scripts/input_lock.py 的配方摘要和长度变化。实际授权以 [CI 说明](../development/ci.md)为准。分支判断在共享入口按大小写复核，离线构建保留同样的授权范围。长测按实际锁状态标记加载器。五份发布材料及 M3 原生矩阵的 SDK 生产报告现在都在考虑平台差异前核对输入身份，拒绝混入探针。

B3 的本地 all 实际运行 159 项和包外 C，CI 身份四项拒绝语义通过。断网双构建六个二进制文件一致，缺件及损坏输入拒绝，缓存未变。新增测试的 UTF-8 编码声明补齐后，封存与配方合同通过。两个 ARM64 来宾完成启动及 I/O，64 KiB 另通过深层验证。原件见 fast/check.json、b3-identity.log、offline-b3、offline-consume-2.log、combined-retry 和 combined-retry/required.log。B3 的 43 项已完成第 1–13、15–19、40–43 项。第 14、20–39 项待验。工作目录变量重名造成的首次合并失败留在 combined。B4 重新验证受影响证据，目录为 `out/m31-full/b4/`。

## B3 作用域和身份

[候选锁](../../toolchains/m31-5.1.0-b3.lock.json)的 SHA-256 为 `fefdce9f50dc78b35ce5e4a8e791275ebf9852a973e1584c317b307e602562aa`，input_id 为 `51382e3f21d5b012924ed2d13d7e1411c8547260e691e30fc3b701f91d1a93d0`。通过实际 QuickJS 缓存重建，与 B2 比较只有 evidence.py 和 input_lock.py 两项配方字节发生变化。授权方式见[使用说明](../development/input-lock.md)。所有原有来源、组件、缓存、真实平台和严格回读约束继续有效。

最初的 CI 身份负例在 Gate 构造阶段就被待验锁拒绝，尚未到达对 runner、提交和归档的四项校验。保留 `out/m31-5.1.0/b51-join-extra.log`。B3 使用原 Gate 和正式构建配方，在身份中标记 validation_scope=candidate。普通未授权入口和受控 probe 仍然隔离。正式晋级、合入及发布为独立决定。

## Windows Console 判定

- [5.1.0 的进程创建逻辑](https://github.com/jart/cosmopolitan/blob/5b3bdaa2f56e1d9e12ad4790ce4fd987173369d3/libc/proc/creationflags-nt.c)在父进程没有控制台时使后代继续脱离。[写入逻辑](https://github.com/jart/cosmopolitan/blob/5b3bdaa2f56e1d9e12ad4790ce4fd987173369d3/libc/calls/write-nt.c)在无法重开 CONOUT$ 时尝试继承句柄。后一种写法在本机仍失败，未证实上游注释中预期的可写性。
- [Windows 控制台创建](https://learn.microsoft.com/en-us/windows/console/creation-of-a-console)和[句柄作用域](https://learn.microsoft.com/en-us/windows/console/console-handles)解释了附着条件。运行 `python -I tests/native/windows_console_control.py out/m31-full/win32-console-1`，原生 Win32 对照只操作私有 ConPTY。父进程把同一个 CONOUT$ 分别传给附着和 DETACHED_PROCESS 子进程。前者 GetConsoleMode 成功，写入 9 字节。后者无控制台，打开 CONOUT$ 及向继承句柄 WriteFile 都返回 6。后者拿到的文件类型仍为字符设备，无法依此推断可写。无控制台的 NUL、管道、文件与新进程组管道分别写入 11、5、5、11 字节，重定向字节核对通过。
- 既有 `out/m31-5.1.0/console-control/` 的 Nightly、5.0.0、5.1.0 都观察到子进程写 Console 失败。前两者没有取得可靠的孙进程观察。B3 的 `io-b3/windows-abi.json` 保留 8 项通过、detached-console 失败。B3 的 `io-b3/redirects/control.json` 在文件重定向和后台管道下均收到两代进程的完整输出。NTFS 共享删除四项也均通过。
- [公开实现](../../src/node_child_process.js)拒绝 detached。对 A 和 B2 原始 CLI 实测 detached 取 true 和 1 都返回 ERR_QAPLET_UNSUPPORTED，见 `node-detached/results.json`。普通进程和 TTY 的公开合同仍须通过。额外探针依赖脱离后继续写原控制台的假设，在本机内核 10.0.22000 上不成立。保留该失败为平台限制，不授予此项通过，不修改公开合同或产品代码。
- Windows 的 qaplet-host.module-symlinks 在 [SDK](../../scripts/sdk.py)、[SDK 矩阵](../../scripts/sdk_matrix.py)及 [M2](../../scripts/m2_native_matrix.py)中明确可选。环境受限时记录 blocked。其余平台的对应必需项不变。

## B2 的 43 个条件跳过

按 `out/m31-5.1.0/b51-join-contracts.log` 的顺序列出。已另测的四个传输夹具和上述单列的 CI 身份失败不在 43 项中。全部 43 项都适用于本次候选。环境暂缺的必需项保留为待验，没有仅发布阶段项，也没有按不适用豁免的项。第 21–43 项复用 check_evidence.py 和指定的真实原件。第 20 项另对真实选择执行故意跳过的反例。缺件或跳过不得签发成功。

| 序号 | 合同 | 分类 | 证据或所需输入 |
| ---: | --- | --- | --- |
| 1 | `test_offline_integrity.test_root_preflight_worker_can_write_evidence_on_posix_filesystem` | 必需 | root-contracts.log |
| 2 | `test_native_io.test_controlled_terminal_mode_is_restored_and_resources_closed` | 必需 | b3-native-contracts.log |
| 3 | `test_native_io.test_explicit_unicode_process_argv_exit_error_and_timeout_cleanup` | 必需 | b3-native-contracts.log |
| 4 | `test_native_io.test_guest_manifest_exports_same_bytes_and_explicit_unicode_argv` | 必需 | b3-native-contracts.log |
| 5 | `test_native_io.test_guest_missing_case_and_changed_payload_hash_never_pass` | 必需 | b3-native-contracts.log |
| 6 | `test_native_io.test_guest_pass_label_cannot_hide_a_wrong_eof_value` | 必需 | b3-native-contracts.log |
| 7 | `test_native_io.test_hanging_probe_is_bounded_reaped_and_cannot_report_success` | 必需 | b3-native-contracts.log |
| 8 | `test_native_io.test_loader_directory_uses_pinned_inputs_without_a_candidate_probe_option` | 必需 | b3-native-contracts.log |
| 9 | `test_native_io.test_pthread_tls_and_embedded_readonly_zip_resource` | 必需 | b3-native-contracts.log |
| 10 | `test_native_io.test_real_full_system_guest_io_preserves_target_identity_and_all_cases` | 必需 | b3-native-contracts.log |
| 11 | `test_native_io.test_real_pipe_eof_broken_writer_and_cleanup` | 必需 | b3-native-contracts.log |
| 12 | `test_native_io.test_real_socket_readiness_halfclose_errors_and_cleanup` | 必需 | b3-native-contracts.log |
| 13 | `test_startup_guest.test_actual_guest_import_retains_semantics_host_identity_and_unchanged_bytes` | 必需 | 启动导入 |
| 14 | `test_startup_guest.test_actual_native_page_measurement_schedules_only_the_missing_page` | 必需 | 原生 Linux ARM64 |
| 15 | `test_startup_guest.test_guest_raw_log_identity_mismatch_cannot_be_imported_as_pass` | 必需 | 启动导入 |
| 16 | `test_startup_guest.test_guest_report_can_be_imported_after_transport_with_its_raw_logs` | 必需 | 启动导入 |
| 17 | `test_startup_guest.test_later_blocked_report_does_not_erase_a_target_failure` | 必需 | 启动导入 |
| 18 | `test_ci_tiers.test_actual_offline_pair_seals_original_helpers_and_passes_recipe_consumer` | 必需 | 断网封存与配方 |
| 19 | `test_ci_tiers.test_runner_can_write_transport_receipt_after_privileged_offline_setup` | 必需 | root-contracts.log |
| 20 | `test_workflow_tools.test_required_skip_fails_the_real_evidence_profile` | 必需 | 强制跳过负例 |
| 21 | `test_core_gate.test_actual_dependency_inventory_preserves_unknown_libc_and_tls` | 必需 | 完整 Core 原件 |
| 22 | `test_core_gate.test_actual_link_inventory_rejects_service_only_symbol` | 必需 | 完整 Core 原件 |
| 23 | `test_core_gate.test_changed_extracted_bytes_do_not_inherit_verified_archive_identity` | 必需 | 完整 Core 原件 |
| 24 | `test_core_gate.test_ci_consumer_commit_must_match_selected_producer_even_with_matching_archive_suffix` | 必需 | 完整 Core 原件 |
| 25 | `test_core_gate.test_ci_path_only_logs_require_verified_transport_provenance` | 必需 | 完整 Core 原件 |
| 26 | `test_core_gate.test_core_failure_still_fails_with_actual_passing_service_pointer` | 必需 | 完整 Core 原件 |
| 27 | `test_core_gate.test_local_fast_profile_never_certifies_full_core` | 必需 | 完整 Core 原件 |
| 28 | `test_core_gate.test_missing_raw_log_cannot_be_repaired_by_same_named_file` | 必需 | 完整 Core 原件 |
| 29 | `test_core_gate.test_missing_target_and_duplicate_report_cannot_complete_coverage` | 必需 | 完整 Core 原件 |
| 30 | `test_core_gate.test_mutated_real_io_and_deep_semantics_are_rejected` | 必需 | 完整 Core 原件 |
| 31 | `test_core_gate.test_mutated_real_startup_reports_cannot_hide_core_failures` | 必需 | 完整 Core 原件 |
| 32 | `test_core_gate.test_native_claim_cannot_carry_guest_identity` | 必需 | 完整 Core 原件 |
| 33 | `test_core_gate.test_offline_comparisons_must_reference_the_two_actual_producers` | 必需 | 完整 Core 原件 |
| 34 | `test_core_gate.test_offline_missing_build_refusal_trace_or_inventory_is_nonpassing` | 必需 | 完整 Core 原件 |
| 35 | `test_core_gate.test_producer_pass_label_does_not_hide_its_native_case_failure` | 必需 | 完整 Core 原件 |
| 36 | `test_core_gate.test_self_consistent_recipe_receipt_cannot_change_current_inputs` | 必需 | 完整 Core 原件 |
| 37 | `test_core_gate.test_serial_execution_is_reparsed_after_all_declared_hashes_are_updated` | 必需 | 完整 Core 原件 |
| 38 | `test_core_gate.test_service_status_is_independent_of_actual_core` | 必需 | 完整 Core 原件 |
| 39 | `test_core_gate.test_actual_complete_evidence_passes` | 必需 | 完整 Core 原件 |
| 40 | `test_core_gate_pages.test_4k_exact_derived_identities_and_actual_guest_mode_cannot_be_changed` | 必需 | 4 KiB 原件 |
| 41 | `test_core_gate_pages.test_4k_transport_does_not_consume_an_unused_deep_producer` | 必需 | 4 KiB 原件 |
| 42 | `test_core_gate_pages.test_direct_guest_cli_path_is_relative_to_working_directory` | 必需 | 4 KiB 原件 |
| 43 | `test_core_gate_pages.test_real_4k_startup_io_guest_passes_without_claiming_complete_core` | 必需 | 4 KiB 原件 |
