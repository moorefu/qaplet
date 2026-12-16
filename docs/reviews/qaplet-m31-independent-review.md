# M3.1 重发包的独立审查记录

各轮意见按当时的送验范围保留。B11 与 B13 两轴意见、审查后复验及最终判定见[完整验收](qaplet-m31-full-validation.md)。

## B5 送验前独立审查

固定的两轮材料分别位于 `out/reviews/m31-full-6892e8b4` 和 `out/reviews/m31-full-269b4e3e`。两轮均对 Standards、Spec 独立生成并验证材料，再由四名独立审查者静态阅读。实测和作者复核单列。

### Standards

**221a3bc0 至 6892e8b4**

- scripts/native_io.py 的直接运行和来宾导出在 64 KiB 下可能接受官方文件，违反 docs/development/input-lock.md 对另行构建加载器的要求。
- 同一文档的冻结示例仍选择 B4，与 ADR 0013 要求每轮对应输入的原则冲突。
- 判断项为多处遍历路径字典重复查找，建议统一直接按键取值与身份判断。

**6892e8b4 至 269b4e3e**

- 报告指出 startup.py 第 170 行的受控分支可能在 64 KiB 无清单执行中选用官方文件，需核对 sdk.py 第 1441 行的调用。
- 三项判断涉及官方文件命名重复、探针 argv 与摘要转换重复、测试只断言文件长度。建议统一查找和身份断言。

**作者复核**

第一轮两项已修复。第二轮的官方文件选路问题未复现。startup.py 第 154–159 行在受控且无清单时先核对生产报告和 helper 来源，再选该派生物，最终比较实际摘要与长度。无清单的正式执行被拒绝。使用两份真实文件与模拟的 65536 页事实调用上述函数，受控仅接受派生物，正式入口两个都拒绝，见 `loader-route-tests/evidence.json`。此为函数级对照，没有原生 ARM64 声明。别名目标的完整记录比对在 test_fetch_locked_toolchain.py。可读性判断留作维护参考。

### Spec

**221a3bc0 至 6892e8b4**

- 任务书第 343 行要求的最小 QuickJS APE、CLI 和 SDK 尚缺 B5 执行记录。第 1128 行明确五原生与 Full 在推送后完成。其余未发现超范围或实现偏差。重发的收据、组件、统一锁与六份工作流一致，未提前晋级。

**6892e8b4 至 269b4e3e**

- 任务书第 1082 行要求刷新受影响的供应和证据。startup.py 和 sdk_matrix.py 在 SDK 配方中，需重新供应并回读。M2 四份报告需要核实 portable_helpers_sha256 字段。未发现增项或包内可确认的错误。

**作者复核**

首轮 QuickJS 17 项、Fast all 159 项和包外 C 编译通过。修复后 19 项 I/O 合同已用新生产报告复测，四个 M2 生产脚本都写入 build.portable_helpers_sha256。全量执行须另验。已从 269b4e3e 重新检出 SDK 源码，后续结果以该供应实际报告为准。

Standards 两轮共 7 项，主要风险为 64 KiB 选路。Spec 两轮共 2 项，主要风险为变更后缺少同配方的 SDK 验收。

## 重发 5.1.0 的 B5 至 B7 增量审查

`269b4e3e` 后依次审查 `6b370952`、`87efcf3d`、`10816d46`。各轮分别构建和校验 `out/reviews/m31-full-<短提交>/standards` 和 `spec`，各由独立审查者静态检查。早期两轮结论保留在 `out/m31-full/b5/independent-review.md`。另对 `983ddbd0` 的两个独立材料包完成相同程序。本记录将作者的执行核对单列。

### Standards

- `6b370952` 未发现硬性规范问题。建议将来宾输入列表的 imports 命名具体化，属可读性判断。
- `87efcf3d` 未发现硬性规范问题。建议将 Windows 探针中的权限掩码命名。上游源码、归档目标文件和运行行为需要分别陈述，不能由源码推导分发二进制逐字节对应。
- `10816d46` 未发现硬性规范问题。tests/native/sdk_node_files_faults.c 选择截止时间和预期错误码时重复判断两种 deadline 模式。tests/native/sdk_node_endurance.c 的 “rejects any helpers” 注释过宽，必须清零的是 process_helpers，在 OPEN 时 helpers 与 endpoints 可保留基线。未改变原等候期限与 stable_open 检查。取消负例仍要求执行者未退出时保留 physical_pending、pending_handoff 和额度，并拒绝竞争请求。材料不足以单独确认完整夹具摘要、__fix_enotdir 原型及 stable_open 全函数。
- `983ddbd0` 复用 selection() 处理可迁移路径，沿用旧串口与 v2 协议选择规则，变异只作用于副本。未发现需修改的规范偏差。

### Spec

- `6b370952` 未见范围扩张或实现错误。需在真实 64 KiB 来宾执行同一套平台对照。
- `87efcf3d` 未发现静态阻断。新只读打开实现须重做错误码、实际 NTFS 与原合同对照，不能沿用旧产品的成绩。
- `10816d46` 未发现静态阻断。entry_expecting 只控制预期故障诊断，保留实际返回码断言。只读路径补回父路径错误分类并拒绝写入。端点超额时在原期限内继续驱动回收，保留 OPEN、事件数及资源基线检查。材料无新运行原件，预热阶段没有基线时须确认未把待回收端点计入基线。
- `983ddbd0` 保留 7 个 I/O 与 64 KiB 变异及 8 个离线变异。v2 更新 protocol.log，旧协议更新 serial_log，仍须明确拒绝执行记录缺失。该项仅针对来宾，不替代原生 64 KiB 机器。未发现静态缺陷。

### 作者实测核对

B5 两个 ARM64 64 KiB 平台来宾用修复后的观察器重新运行，29 项通过。B7 冻结源码包外 C 消费者在 Windows 14 项、Linux 6 项通过，Windows 公开文件合同 14 项、40 轮真实变更及 40 轮 Node 对照通过。Windows 短测 300165 ms、206 批，包含 52 load、102 cancel、52 error。每个 batch 的 reactor、endpoints、helpers 都是 2、1、0，与 B5 原 OPEN 基线相同。原 verify_logs 已回读。该测试只做敏感性验证，正式长测单列。仅为消除可读性建议而修改已冻结的 C 源文件会改变验收身份，故保留这些低优先级意见。

回读夹具变更后，原 B5 M0 Full 归档的 34 项严格回归全部执行通过，其中包含 15 项变异子用例和日志封口检查。原失败保留在 b5/ci/full-strict-1.json、full-strict-2.json 及 serial-1.log。B7 原件须独立验证。

Standards 有 4 项非阻断建议，最值得注意的是 OPEN 注释未区分辅助线程类别。Spec 有 0 项静态缺陷，4 轮均需补运行证据，主要风险是缺少同身份正式长测。
