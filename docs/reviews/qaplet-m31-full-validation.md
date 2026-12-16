# M3.1 验收与 Cosmopolitan 5.1.0 开发基线 B

2026-12-15，U04 通过。基于 [e71e35c2](https://github.com/moorefu/qaplet/commit/e71e35c2b17811d06c520f3fa100a7ea5baa3d28) 的 Ubuntu 供应，固定重发的 5.1.0 资产 880037446 和 QuickJS 28335104。原候选锁 [B5](../../toolchains/m31-5.1.0-b5.lock.json) 与受验提交保持不变。仅将统一锁的 lock_state 改为 pinned，撤去六个工作流的候选授权。B 锁 SHA-256 为 `e133fc8bf371028d957de7c4a2544ddb4eca627bcc29d46efde46e085cc0384d`，input_id 仍为 `e1fc18e4f57a3d59f575eb7dca436ece4341eed44409c2f04844b2cbd260ba9a`。回滚 A 使用 998e8a41 和原 Nightly，禁用自动换源。后续 M3.2 另行验收。

| e71e35c2 原生 | SDK | M2 | M3 通过 | 已登记差异 |
|---|---:|---:|---:|---:|
| Linux x64 | 241 | 70 | 431 | 1 |
| Linux ARM64 | 241 | 70 | 427 | 0 |
| Windows x64 | 240 | 77 | 430 | 1 |
| macOS x64 | 241 | 70 | 422 | 0 |
| macOS ARM64 | 241 | 70 | 422 | 0 |

[M0 Full 第 2 次尝试](https://github.com/moorefu/qaplet/actions/runs/49428564887/attempts/2)与 [M3 第 1 次尝试](https://github.com/moorefu/qaplet/actions/runs/49428564883) 分开验证。五原生使用相同的 5,975,975 字节 CLI，SHA-256 为 `de61e199b84341099b20fea478dab98694cd2a2bca4866087f2e6544d1288f74`。M3 通过 2,132 项，无 not_run 或 nonpassing，两项均为既有的 20-node-process-unsettled-custom-diagnostic。ABI 1，公开头与双架构各 404 个符号不变。性能数据见下文 A/B7 同字节对照。

严格读取器返回 0。b13/replay-full/native-evidence.json 中 provider 为 verified，native_evidence 为 replayed。五原生、Linux/Windows 长测、实际 CLI、四项 64 KiB、legacy 和 M0 Full 连续性共九项通过。读取器保留 formal_m3 与 historical_m2 为 incomplete，后者未评估历史独立认证。发布就绪仍为 false。本次仅验收依赖迁移，长期镜像和 24 小时发布压力测试另行管理。保留全部原始 ZIP、索引及顶层判定。临时展开目录随隔离回读结束释放。

b13/ci/full-strict-1.json 中 34 项无跳过。43 项条件合同按 b13/conditional-43-readback.json 逐项核验，25 项本次执行，18 项按各自未变的原始输入复用。Apple Silicon 的 SYSLIB 11 原始源码、加载器签名、运行前后摘要、未转译和线程析构结果见 b13/apple-native-loader-tls.json。该机生命周期 1,000 次，混合 100 次，分别耗时 172,885 和 18,321 ms。

## 过程记录

参见[增量独立审查](qaplet-m31-independent-review.md)。以下按各自候选当时的状态记录，保留失败和不适用项。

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

[统一锁的 B4 快照](../../toolchains/m31-5.1.0-b4.lock.json)为 selected_pending_validation，SHA-256 为 `2172567c26c041a4054837ce39a29a65943e9df86d8bded740cc48a0586bec16`，input_id 为 `52d15f1d2cf3dd37ecb7f481e2e0b4e4081cf6bd9750ce96224de3a59ce26c75`。与 B3 相比，仅 scripts/input_lock.py 的配方摘要和长度变化。实际授权以 [CI 说明](../development/ci.md)为准。分支判断在共享入口按大小写复核，离线构建保留同样的授权范围。长测按实际锁状态标记加载器。五份发布材料及 M3 原生矩阵的 SDK 生产报告现在都在考虑平台差异前核对输入身份，拒绝混入探针。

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

## B5 Full 与 B7 修复候选

两者使用同一份重发的 5.1.0 归档、相同工具链锁及 QuickJS 28335104。原件根目录为 `out/m31-full/`。B5 的 [M0 Full](https://github.com/moorefu/qaplet/actions/runs/49333370010) 通过。[M3](https://github.com/moorefu/qaplet/actions/runs/49333369831) 的 Linux 双架构、macOS x64 和 Linux 长测通过。macOS ARM64 作业未获分配而取消，Windows 两条作业失败。保留失败原件，未跨提交或跨尝试拼接矩阵。

### 文件读取与端点退役

- Windows 原生失败点是 Node 文件变更用例读取 done 标记。失败后 Win32 直接读取仍返回 5，安全描述符增加了 Everyone 拒绝读取的 ACE。A、旧版 B2 也可复现，不能归因为 5.1.0 新回归。见 b5/ntfs-package-r3、ntfs-legacy-A 和 ntfs-legacy-B2。
- [上游 open-nt.c](https://github.com/jart/cosmopolitan/blob/3b5cef4ad7a0c6b5e7517491d97eaeae9565278c/libc/calls/open-nt.c) 在检查属性后打开，标记可能在两步之间被创建。只读打开的 mode 已清零，旧的缺失判断会使后续代码限制实际已存在文件的权限。归档目标文件也引用了相关调用。源码与对象审计分别记录在 b5/ntfs-libc 和 b5/ntfs-libcosmo。
- `87efcf3d`、`10816d46` 在既有 Windows 文件后端处理普通只读打开，避免请求修改权限，保留 ENOENT、ENOTDIR 和只读描述符写入 EBADF 的区分。创建、读写和其他路径未整体切换。B7 的 40 轮文件变更及 40 轮 Node 对照、14 项公开文件合同、Windows 14 项和 Linux 6 项包外 C 合同通过。第一次 B6 试验发现的父路径、写入错误及预期故障的诊断问题保留原件。
- B5 Windows mixed 10,000 次通过。soak 第 86 批时进程辅助线程和操作数均已清零，但 OPEN 仍有 3 个端点与 4 个反应器注册，基线为 1 和 2。原探针在所有者收取已分离端点前停止驱动。`10816d46` 在原五秒期限内继续驱动，仍逐项检查 OPEN 基线、取消后的物理占用、竞争拒绝及静止清零。没有调整产品超时或阈值。
- B7 的 SDK 是候选构建，controlled-probe 入口拒绝混用。短测改用原 compile_host 从密封 SDK 编译，Ubuntu 编译审计通过，汇总打印访问不存在的字段报错，保留原始 assembly.json。经独立核对 Host 与夹具摘要后运行 Windows 300 秒敏感性试验。206 批的端点、反应器与助手基线均为 1、2、0，verify_logs 通过。正式长测另计。
- `6b370952` 为原 ARM64 平台来宾补齐随签名应用输入一起使用的锁读取脚本。B5 的失败和同产品复验均保留。B7 新供应在实际 64 KiB 内核的全系统来宾中重跑，平台与 Node 对照 29 项通过，单进程生命周期 1,000 次和混合 100 次均已回读。这里的执行方式是 emulated-system，原生 ARM64 另验。

### 验收输入与回读

[远端产品提交](https://github.com/moorefu/qaplet/commit/10816d46102c363e4b5393ff660b7bcd1e53eea0) 的 [M0](https://github.com/moorefu/qaplet/actions/runs/49347707426) 和 [M3](https://github.com/moorefu/qaplet/actions/runs/49347707199) 各取尝试 1。M3 Ubuntu 供应六份 ZIP 逐项核验。SDK 配方为 `25367601f3e3eece210b9c3c3634bed05ca74601738bc2fe36cb89c47dbd4edd`。本地和远端同配方的 958 个成员中，CLI、两个静态库、头文件等 942 个成员逐字节相同。另 16 个成员有差异，涉及构建日志、映射、清单和嵌入 host-runtime.c 绝对路径的 Host。分开绑定 SDK 身份。见 b7/sdk-byte-comparison.json、hosted/receipt.json 和 ci/m1-m2-originals.json。

五台原生的 SDK 均执行了 1,000 次生命周期，Linux 与 macOS 各架构均通过 241 项，Windows 通过 240 项，包含本机无法创建的文件符号链接。M2 的进程、标准流、TTY 及唤醒检查在 Windows 通过 77 项，其他四台各 70 项。B7 本地 Ubuntu、Windows 都直接验过 Commander 和 Clack。实际报告见 b7/apps。

原始 Full 清单不附独立服务指针。首次严格回归第 6 项跳过被拒。B5、B7 补入各自同提交的 SCM、Job 作业后暴露两处旧夹具假设。两组变异重新读取原路径丢失映射，另一个负例修改控制台副本，而 v2 使用 seal 校验后的 virtio 日志。`983ddbd0` 只改回读夹具，使用原映射，在副本上删除唯一 DONE，重算封口、引用及 ZIP 摘要后仍须明确报 serial facts/DONE。对 B5 执行的 34 项严格回归全部通过，无跳过。b5/conditional-43-readback.json 为 43 个必需项保留各自的原始来源。原生产报告及门禁代码未改。

### A 与 B7 的本地对照

Ubuntu WSL x64 下运行 tests/fixtures/dependency-upgrade/compare.py，同一脚本交替测量 8 轮。原始样本和额外六轮内存对照见 b7/ab.json、ab-smaps.json 和 ab-abi-symbols-b7.json。冷启动仅清空私有可执行页，宿主缓存不受控。构建时间取各自一次完整 SDK 构建，受当时负载影响。

| 指标 | A | B7 |
|---|---:|---:|
| Runtime APE 字节 | 5,907,504 | 5,975,975 |
| SDK ZIP 字节 | 31,500,834 | 31,948,163 |
| 构建秒数 | 323.22 | 359.00 |
| 启动中位数 ms | 10.32 | 10.62 |
| 私有页冷启动中位数 ms | 8.83 | 8.69 |
| Node 工作负载 ms | 176.25 | 175.23 |
| 算术 / 对象分配 ms | 25.57 / 13.35 | 24.37 / 13.83 |
| Map、Set / Buffer、TypedArray ms | 12.53 / 2.29 | 12.27 / 2.34 |
| 1,000 次 immediate / 12 次 timer ms | 5.62 / 12.44 | 5.81 / 12.46 |
| VmRSS KiB / 空闲 CPU | 1,976 / 0% | 2,224 / 0% |
| smaps_rollup RSS / 匿名 PSS KiB | 2,236 / 792 | 2,248 / 784 |

VmRSS 差 248 KiB，同进程 smaps_rollup 差 12 KiB。两项均保留，不能把 VmRSS 差值直接解释为堆增长。公开头文件 SHA-256 仍为 `e2c879f2c3184cec1725a22fc8666e06c9fc7ad49c8a81715d349763d41cbbda`，ABI 1，x86_64 和 ARM64 的 404 个 qaplet_ 符号分别与 A 完全一致。

### B7 严格回读仍不完整

M0 Full 的 13 份内层归档核验通过，34 项严格回归和 43 项条件合同均按原始执行来源核对。Windows 与 Linux 的混合各 10,000 次，分别耗时 2,021,450 和 1,094,459 ms。持续运行分别为 3,600,397 和 3,601,359 ms。原件见 b7/ci 和 b7/conditional-43-readback.json。

- 两台各有 10,003 个混合周期进入静止。Windows 的应用 1386、6489 在各自单轮错误批次结束时仍各有 3 个端点和 4 个反应器注册，9 ms 后的静止记录均已清零。此处每轮销毁一个 Runtime，不能把子进程已结束当作所有资源已回收。持续运行另按三轮预热后固定的 OPEN 快照核对，两台基线和 2,406 批均为端点 1、反应器 2、helpers 与 process_helpers 0。见 b7/ci/resource-observations.json。
- [Intel Mac 包外 C](https://github.com/moorefu/qaplet/actions/runs/49347707199/job/151865841678) 的 resolver 组 16 例中 15 例退出 0。13-c-cache 的进程观察失败，监督器记录 descendant_observation_unavailable，ps 没有返回退出状态或输出。监督器在约 1.66 秒终止被测进程，退出码为 -9。此时未达到 Host 的 30 秒超时。进程组清空仍不能补作成功。见 b7/package-c-151865841678.json。
- Windows 工作区的 node-buffer/types.ts 和 node-interop/reexport-format/plain 有 CRLF 字节。首次原始清单回读拒绝了跨平台夹具差异。改用 Git 固定快照复核，Linux 两架构、Windows 和 Apple Silicon 四列通过，Intel Mac 仍不完整。另有 npm 材料来源与目标提交不符、64 KiB 夹具清单不符。保留 b7/replay-1 和 b7/replay-lf 的拒绝结果。B7 没有晋级。

## B8 同提交验收

[983ddbd0](https://github.com/moorefu/qaplet/commit/983ddbd0eb3b4d70d76c081d0823e9041748b324) 相对 B7 仅改变 tests/contracts/test_core_gate.py。Git 归档重算 SDK 配方和供应锁与 B7 一致。[M0](https://github.com/moorefu/qaplet/actions/runs/49374016737) 和 [M3 首轮](https://github.com/moorefu/qaplet/actions/runs/49374016389) 均来自候选分支 push。M3 首轮 [Apple Silicon](https://github.com/moorefu/qaplet/actions/runs/49374016389/job/151963504846) 在托管执行机分配前取消，未执行任何用例，详见 remote/check-151963504846.json。[第二轮](https://github.com/moorefu/qaplet/actions/runs/49382143251) 单独调度 native-and-soak，供应与原生原件限定为同一运行及同一次尝试。本地 b8、b9 目录用于区分这两轮，无新产品提交。

B8 五台原生 SDK 各通过 1,000 次生命周期，Windows 240 项包含符号链接，其他各 241 项。M2 在 Windows 通过 77 项，其他各 70 项。原始读取索引在 b8/ci/m1-m2-originals.json。首轮本地 Windows、Linux 上 Commander 与 Clack 共 4 份实测均通过 CLI 选择回读，见 b8/replay-cli。

原始来宾导出按脚本所在源码根保留夹具。在同一源码根内放置供应、Python、Oracle 缓存和应用归档会额外复制这些文件。运行通过后，严格平台读取器仍因 python.tar.gz 不在锁定路径而拒绝，见 b8/ci/guest-preflight.json。后续从 Git 归档执行导出，源码与供应、缓存、运行目录分开，重新启动来宾，没有改写先前的路径或报告。

### M0 Full、断网和 43 项条件合同

- [首次 64 KiB 作业](https://github.com/moorefu/qaplet/actions/runs/49374016737/job/151973686681) 在 2,400 秒超时。归档 16806208689 的串口有 97 条 CPU soft lockup，包含加载器和 BusyBox 任务，未生成 SDK 证据日志。单独的 M2 来宾成功，Full Core 虽可单独通过，未据此签发整个矩阵。故障记录为 b8/ci/first-guest-rejection.json，不能由此判定是某个 SDK 用例卡死。
- M0 的 [第二次尝试](https://github.com/moorefu/qaplet/actions/runs/49374016737/attempts/2) 重试失败及下游作业，14 个成功。仅独立 Fast 按 Full 路由跳过。按 ci_full.collect_actions 的同轮各名称最新记录规则，另核对第 2 次尝试成功状态、作业时间、三个确切 ID、ZIP 长度、CRC 与 SHA-256。Full 归档 16810745883 的 13 个内部原件含 16810821593，未选首次失败的来宾。矩阵归档 16810990308。原件选择及摘要见 b8/ci/attempt-2-success.json。
- 实测 ARM64 64 KiB 内核来宾 SDK 241 项全部通过，实际 SDK 作业步骤 28 分 42 秒。五原生的 pthread.tls 各析构一次，父线程保持 7，子线程从 17 变为 99，join 后键清理。见 b8/ci/observed-m0-pages.json。M0 的断网双构建与供应拒绝作业通过。独立 Windows SCM、Job 的原件取自 B7 同配方作业，另记真实来源，未代替 B8 Core 的任何原件。
- b8/ci/full-strict-1.json 的严格回归为 34 项，无跳过、错误或失败。另用原生 ARM64 启动报告实测缺页调度和强制跳过拒绝反例。上文的 43 项均为必需，已按 b8/conditional-43-readback.json 逐项核对来源。第 14、20–43 项使用 B8 证据，其余保留 B5 未受产品变化影响的原合同与输入，未授予旧产品运行结果。
- 三轮 M3 使用同一 Git 提交与配方。相对 M0 同提交的 m1-sdk-build 归档 16801293395，逐项读出四份供应的每个成员并验长、验摘要。三轮各有 942/958 项与 M0 一致，包括 CLI、静态库、公开头和 ARM64 ELF 加载器。另有 16 处差异，涉及映射、日志、清单、嵌入不同绝对 host-runtime.c 路径的 Host 相关产物。M0 和 M3 的 Host 分开验证。CLI SHA-256 为 `de61e199b84341099b20fea478dab98694cd2a2bca4866087f2e6544d1288f74`。三轮 M3 SDK SHA-256 均为 `eb717da157fcf6ea70f00775c29c69a4cfecc3ec7eec0b08c36988b41229626a`。见 b10/ci/sdk-identity-comparison.json。M0 与第三轮 M3 各自构建的 Mach-O 帮助程序有不同临时路径、UUID 和签名，10 个节的偏移、长度、内容一致，见 b10/macho-loader-comparison.json。

### M3 运行边界

首轮与第二轮的 Linux 和 Windows 混合均实测 10,000 次，各自持续运行超过 3,600 秒。每个平台的 10,003 次静止记录都已清零，持续运行各 2,406 批保持 OPEN 基线。见 b8、b9 各自的 ci/linux-windows-verified.json 和 ci/resource-observations.json。

第二轮 [Intel Mac](https://github.com/moorefu/qaplet/actions/runs/49382143251/job/151997492649) 在下载 Oracle 与 npm 前的 ListArtifacts 分别遇到 ETIMEDOUT、ENOTFOUND。进程诊断 07-warning-proxy 因找不到 oracle/acquisition.json 失败。跳过项未授予通过。见 remote/job-151997492649-errors.json 和归档 16808858281。另用本轮供应完成四组来宾合同及本地 Commander、Clack 的补充回读，见 b9/ci/guest-preflight.json。没有跨运行拼接。

[第三轮](https://github.com/moorefu/qaplet/actions/runs/49394159569) 再次单独执行 native-and-soak。b10/hosted/receipt.json 绑定 6 份来自该次尝试的 GitHub 供应归档。b10/ci/guest-preflight.json 的实际 64 KiB 耐久、公开合同、TTY 与应用、差分以及本地四次应用验证通过。

### Intel macOS 宿主摘要时限

第三轮仅 [Intel Mac 的独立根用例](https://github.com/moorefu/qaplet/actions/runs/49394159569/job/152032445190) 未通过。归档 16816723343 的 root-observations.json 显示，启动前 /usr/bin/shasum 处理 dyld 缓存及其暂存副本共 9,960,751,104 字节，在 120 秒时被监督器终止。输出 10/14 行，逐字节与预期前缀相同，stderr 为空。未取得后四行，未执行 CommonJS 断言。B7 的同规模前检曾完成 14/14 行，后检 4,980,375,552 字节完成 7/7 行。见 b10/intel-cache-b10.json 和 b10/intel-cache-b7.json。Cryptex 诊断因没有证明先前发生冷启动 SIGKILL，明确报告 not_run。

[1027869b](https://github.com/moorefu/qaplet/commit/1027869be543cd6d136423caa0767a65d62f55af) 只将 Intel Mac 双份缓存的前检改为 240 秒。单份后检、Apple Silicon 均为 120 秒。对应 Intel 作业在尚未执行断言和后检时已用去 69 分 18 秒，原 70 分钟仅余 42 秒。为完成断言、后检和归档，将该机器的总预算改为 90 分钟，其余四台仍为 70 分钟。保留每条摘要、属主、inode、前后顺序、退出和清理证明。未改产品或单个产品测试超时。SDK 配方重算一致。

旧观察器上先执行两项定向回归，分别因旧预算被拒。修改后 114 项中直接通过 107 项，五项依赖实际 POSIX 属主的 Cryptex 用例和两项离线用例另行补跑通过。仅映射 UID 0 的首次隔离试验无法构造 UID 1，失败记录保留。Ubuntu root 只用于专门的权限夹具。见 b11/before.log、after.log、posix.log、posix-root.log、offline-owner.log、offline-consume.log。额外核对六个历史 Git 采集器摘要与原 120 秒预算，在摘要齐全时注入运行中的组成员，零残留声明和承认残留的声明均无法签发完成。见 b11/intel-budget-audit.json。

### 独立审查追加记录

`out/reviews/m31-full-1027869b` 中 Standards、Spec 各自固定基点、提交和材料并分别校验。Standards 未发现硬性违规，提出一项命名建议，即 DARWIN_FIXED_HASH_COLLECTORS 可更明确地描述历史 120 秒预算。Spec 未见静态实现错误，要求补证外层预算、进程未退出的负例、旧版本覆盖和实际 Intel 验收。前三项证据见上，运行结果单列。

### 用新观察器回读旧原件

用 `1027869b` 的读取器绑定 `983ddbd0` 的第三次 M3 运行及同提交的 M0 Full，在独立挂载命名空间中对 18 份 M3 原件重新展开并回读。Linux x64、Windows x64、Intel Mac、Apple Silicon、Linux ARM64 分别实测通过 431、430、421、422、427 项。Linux x64 和 Windows 各一条登记差异另计。五台各执行 1,000 次生命周期。旧的 120 秒前检仍按原预算读取，`11-root-metadata` 为 not_run。其余八个请求范围通过，总结果为 incomplete，见 b10/replay-b11/native-evidence.json。两台长测均有 10,003 次混合静止清零及 2,406 个持续运行批次。未用这次回读签发新候选。

## B11 同提交重新供应

[本轮 M0](https://github.com/moorefu/qaplet/actions/runs/49411860268)、[首次 M3](https://github.com/moorefu/qaplet/actions/runs/49411860260) 和[单独复验的 M3](https://github.com/moorefu/qaplet/actions/runs/49416686498) 均在 `1027869b` 的候选分支上运行。首次及复验的 M3 各自产出六份供应归档，均为第 1 次尝试。两次分别记录在 b11 和 b12。没有新的产品提交。每次的 958 个 SDK 成员均按长度、SHA-256 和包内路径核对。每次与 M0 有 942 个成员一致，另 16 个仍涉及 Host 及相关构建产物。两个静态库、公开头、CLI 和 ARM64 ELF loader 与用于 A/B 性能及 ABI 对比的 B7 本地供应逐字节相同。Mach-O 帮助程序的 10 个节各自与 M0 一致。见两目录各自的 ci/sdk-identity-comparison.json、ci/ab-products.json、macho-loader-comparison.json。

首次 [Apple Silicon](https://github.com/moorefu/qaplet/actions/runs/49411860260/job/152093384632) 从 22:51:03 UTC 排队至 23:06:03，执行机名为空、零步骤即取消。没有授予成绩。首次本地补充的四项 64 KiB 范围和真实应用读取通过，见 b11/ci/guest-preflight.json。

### 完整矩阵与条件合同

M0 尝试 1 共 14 项成功，按 Full 路由跳过独立 Fast。Full Core 16824805223 的 13 份内部原件核验通过。公开构建回读三项、独立 ARM64 缺页调度、一项强制跳过拒绝测试和 34 项严格回归通过，后者无跳过。独立 Windows SCM、Job 保留 B7 原始指针与生产提交，不代替 Core。参见 b11/ci 的 m0.json、published.log、svc-origins.json、skip20-1.log 和 full-strict-1.json。43 项条件合同全部必需，第 14 和 20–43 项来自当前提交，其余 18 项保留 B5 未变的适用合同记录，详情见 b11/conditional-43-readback.json。

五台原生分别用同一份 M0 SDK 执行 1,000 次生命周期。Windows 240 项，覆盖原来本机欠缺的符号链接，其他各 241 项。M2 在 Windows 77 项，其他各 70 项。五台原生各自的 TLS 子线程从 17 变到 99，join 后有一次析构，父线程保持 7，键删除成功。ARM64 64 KiB 全系统来宾的 SDK 241 项通过，实际 SDK 步骤耗时 15 分 51 秒，归档号 16824015195。SDK Cross 归档号 16824570188。参见 b11/ci 的 observed-m0-pages.json 和 m1-m2-originals.json。

### Intel Mac 进程观测

[首次 Intel 作业](https://github.com/moorefu/qaplet/actions/runs/49411860260/job/152093384676) 的归档 16823292712 中，前检实际 61 秒，14 个输出与原件精确一致。首次 root-probe 退出 -9，签名检查和宿主预热都成功。root-probe-retry 的一秒 /bin/ps 前置观测未获得退出码，输出和错误均为空，监督器报告 descendant_observation_unavailable 并发送进程组 SIGKILL。事后存活数为 0，清理完成性仍未知。Cryptex 诊断如实返回 prior_sigkill_unproven 和 not_run。没有证明首次 -9 的内核原因，不归为产品成功。7 个命令及 28 份进程观测流均核验。见 b11/intel-watchdog-16823292712.json 和 b11/root-probe-observation.json。

### Intel Mac 复验与观测器复现

[同提交复验](https://github.com/moorefu/qaplet/actions/runs/49416686498/job/152110449088) 的 Intel 前检与后检分别用时 83.10、27.21 秒。14 行和 7 行均精确匹配，独立根断言通过。包外 C 的 14-staged-quota 也通过。11-resources 由监督器中止，未通过。/bin/ps 已写出 8,500 字节，但在 1 秒内没有返回退出码。监督器将其视为无法确认进程组，发出 SIGKILL，C 进程退出 -9，没有断言错误，也未到 360 秒上限。事后进程清零不补签成功。见归档 16826691812、b12/intel-interop-c.json 及 intel-watchdog-16826691812.json。首次相同 C 用例执行成功，见 b11/intel-interop-c.json。

复验中 [Apple Silicon](https://github.com/moorefu/qaplet/actions/runs/49416686498/job/152110449237) 原生 Darwin 24.6.0 的 sysctl.proc_translated 为 0。SYSLIB 11 的 ape-m1.c 归档成员、Git blob、源码 SHA-256、四个 pthread TLS 接口、Zig argv 和 Mach-O 启动前后的哈希均核对，签名验证退出 0。M3 单进程 1,000 次、混合 100 次，分别 152,280 和 16,681 ms。见 b12/apple-native-loader-tls.json。资源、同步和退出通过外部行为观察，未对 nsync 内部函数逐一插桩。

B12 的 18 件原始输入按 1027869b 冻结脚本回读，Intel 仍不完整，其余四台和八项补充范围通过。见 b12/replay-full/native-evidence.json。

## B13 Darwin 监督器

[e71e35c2](https://github.com/moorefu/qaplet/commit/e71e35c2b17811d06c520f3fa100a7ea5baa3d28) 仅更改 scripts/node_oracle.py 及回归测试。原来的 /bin/ps 时限既会使有输出但退出迟于 1 秒的进程观测丢失，又允许在命令期限之后才取得的退出样本直接签发成功。现在只有在外层剩余时间充足时，单次采样才可使用更长时间，上限为 3 秒。接近截止点仍保留原先最多 1 秒的采样窗口，实际停止监督可能晚于期限。即使拿到退出证明，只要过了命令期限也不能通过。缺失观测不重试签发，原有进程组、清理和物理退役门禁保留。

Ubuntu 用真实 ps 延后退出验证。第一版夹具触发 WSL 终端尺寸错误，改用独立会话。原版 1.2 秒完整输出被误拒、迟到的完整表被误收。修改后 3 种场景均按预期处理，包含已写出数据但永远未拿到正常退出的反例。原始输出在 b13/red.log、red-ps.log、green.log 和 observer.log。回归执行 153 项通过，另 1 项限真实 Darwin，交由两个原生作业执行。Ubuntu 的继承写端负例分别使用管道和普通文件，超时时各有一个存活成员，清理后为 0，均未签发通过，见 b13/inherited-writer。

### 送验前独立审查

两轴材料包分别生成和核验，位置为 out/reviews/m31-full-e71e35c2。Standards 未发现硬性违规，提出补核迟到退出时的实际表、注明观察窗口及合并相似的超时记录赋值。保留原监督循环结构。另核对 0.1 秒期限下，0.3 秒样本确实为主进程已退出且零存活，仍判超时。1.5 秒样本未取得退出码，约 1.05 秒后明确拒绝。见 b13/late-exit/observations.json。

Spec 指出临近截止的等待和历史读取器可接受迟到样本。原始时间合同按最后一次观察到存活的下限判定，保留既有 test_m3_package_cache_files 的历史回放。对本轮晋级单独加严核验两台 Darwin 的受管命令。每份原 ZIP 均核 ID、长度和摘要，逐条要求退出时间存在，运行下界非负，退出上界为正，运行下界不大于退出上界，退出上界严格小于有限时限。未把单凭最终存活数为零视为已通过。b13/darwin_times.py 另检查 10 种无效时间。b12/darwin-time-bounds.json 在每台各 1,041 条观察中准确发现 Intel 的一条缺失记录。

### 重新供应

监督器属于 SDK 配方。配方重算后仅 scripts/node_oracle.py 这一输入变化，新摘要为 `b59b575a5ecd5849b8d684dc6f9b2d022e676a0a1ab2d856ed29991a74ea5951`。工具链输入锁不变。[M0](https://github.com/moorefu/qaplet/actions/runs/49428564887) 和 [M3](https://github.com/moorefu/qaplet/actions/runs/49428564883) 重新供应。与上个提交的相同生产入口相比，958 项中各有 945 项不变，13 项变化是 8 份 map、4 份命令日志和 sdk/manifest.json。两个入口之间仍有 16 项差异。CLI、双架构静态库、公开头、ARM64 ELF loader 分别与 B7 本地对照逐字节相同。见 b13/recipe-check.json 及 ci 目录中的 sdk-vs-b11.json、sdk-identity-comparison.json、ab-products.json。

### 原件保管

b12/b2-rollback.log 复核 B2 保留索引 1,219 项。b12/rollback-archives.json 中 A、原 5.1.0、重发 5.1.0 各保留两份本地独立文件，成员数分别 3,043、3,229、3,242，长度、SHA-256 及 ZIP CRC 核对成功。未建立或声称已建立远程不可变镜像。大文件采用 NTFS 无损压缩并逐一复核。仅回收 B5、B7–B12 已与本地原始 ZIP 逐字节核对的 3,304 份临时展开副本。路径及摘要见 b13/staging-b*.json，恢复命令为 b13 下的 staged_copies.py restore 和 staged_previous.py restore，在仓库根目录用 Python 执行。

### ARM64 64 KiB 重试记录

[M0 初次来宾](https://github.com/moorefu/qaplet/actions/runs/49428564887/job/152157510604) 的 241 项中 240 项成功。qaplet-host.m2-process-js-terminal 运行 40.54 秒，在 sdk_process.c:1522 的 qaplet_run_once 返回值检查处失败。串口在该用例执行期间记录了 CPU 0 在写时复制路径停滞 25 秒。另有一次进程循环期间停滞 22 秒。保留失败归档 16831021484 及 b13/ci/first-guest-rejection.json，不能将内核停滞认定为唯一根因。

[第 2 次尝试](https://github.com/moorefu/qaplet/actions/runs/49428564887/attempts/2) 只重试失败和下游作业，最终 14 个成功，独立 Fast 按路由跳过。SDK 步骤 21 分 47 秒，241 项实测通过，相同受测清单的上述用例用时 0.24 秒。另有两次各 23 秒的 CPU 停滞，分别位于另一项进程循环和用例以外，不能据此声称全系统来宾完全稳定。两份串口及清单摘要见 b13/ci/sdk-terminal-guest-retry.json。

原件选择以同一运行、成功尝试的作业、时间、实际归档 ID、长度、CRC 和 SHA-256 核验。Core 16850089987 的 13 份传输记录中有新 64 KiB 归档 16848914789，不含 16831021484。Cross 归档 16850525878。见 b13/ci/attempt-2-success.json。五台原生的 SDK、M2 取自原成功尝试，Windows 240 和 77 项，其他各 241 和 70 项，五台各执行 1,000 次生命周期。见 b13/ci/m1-m2-originals.json。

### M3 的五原生与长测

[新一轮 M3](https://github.com/moorefu/qaplet/actions/runs/49428564883) 9 个作业都在第 1 次尝试成功。6 份供应、10 份原生及 Oracle、2 份长测全部按该运行号、尝试和提交选取。连接中断时的部分文件未作为输入，补取原件并核验完整长度和摘要，见 b13/recovered-transfers.json。

- [Intel Mac](https://github.com/moorefu/qaplet/actions/runs/49428564883/job/152151988268) 的 14 行前检和 7 行后检精确匹配，耗时 87.87 和 25.77 秒。11-resources 和 14-staged-quota 均退出 0，前后进程表均观察成功，组成员清零。两台 Mac 另在工作流中通过真实继承写端及延迟退出测试。每台各有 1,041 条计时记录，涉及 1,032 个 PID。全部通过追加核验，记录数包含多处收据对同一 PID 的引用。见 b13/intel-watchdog-16830764536.json、intel-interop-c.json 和 darwin-time-bounds.json。
- Windows 和 Linux 各 10,000 次混合循环，实际 1,951,273 与 1,111,103 ms，各 10,003 份静止记录清零。Windows 的批次 1836、5368 结束时观察到 3 个端点、4 个反应器注册，7 和 6 ms 后到达静止并清零。每台单独的持续运行验证均有 2,406 批，OPEN 基线为 1 个端点和 2 个反应器注册，辅助线程及物理操作为 0。两台分别持续 3,600,405、3,601,353 ms。见 b13/ci/linux-windows-verified.json 和 resource-observations.json。
- Windows、Linux 本地 Commander、Clack 使用本轮 Ubuntu 供应。ARM64 64 KiB 全系统来宾四个补充范围以及实际 CLI 均通过，按签名 Node 原件回读。见 b13/ci/guest-preflight.json。
