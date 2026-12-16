# M3.1 候选静态审查

2026-12-14。前三次比较基点为 `998e8a41c17e286e1b8e30e299a053a33f608087`。第四次仅检查 `88539679` 至 `78978db6` 的修复增量。每次通过 `scripts/review_packet.py` 分别生成并验证两份材料，隔离规范与任务书上下文。每轴均由独立审查者阅读。材料在 `out/reviews/m31-<head 前八位>/{standards,spec}/`。以下按审查时的文件和行号记录。修复及实测见[升级记录](qaplet-cosmopolitan-5.0.0-upgrade.md)。静态审查不产生宿主成绩或晋级结论。

## Standards

### bb31ad30

1. `sdk_node_endurance.py:483,682,732–734` 的 Darwin 运行与回读固定使用普通锁，候选会被拒。违反 `input-lock.md:17` 的受控验证范围。
2. `pages64k.py:85–103,117–130,154–168` 只核对外层锁，未核对 portable helper 的来源、补丁、配方和 loader 绑定。见 `input-lock.md:157–160,175–181`。
3. `commander_acceptance.py:337–343` 按组件文件名选择，`node_clack.py:126–140` 写死 Linux x64，未按实际宿主验证路由。见 `input-lock.md:180–181`。
4. `node_clack.py:195–201` 对缺失 input_lock 的 consumer 未拒绝。见 `input-lock.md:183–184`。
5. `nightly_toolchain.py:676–680,593,37–41` 未限制 Ubuntu，先判断存在再覆盖写入有并发窗口。见 `input-lock.md:7`。
6. 判断项 Repeated Switches。统一锁和启动加载器分别判断来源字段。
7. 判断项 Duplicated Code。ARM64、I/O、断网测试重复构造候选范围。

### e060c1c1

1. `commander_acceptance.py:334–342` 和 `node_clack.py:114–118,210–214` 仅在受控分支调用 consume_identity。普通 Commander、Windows Clack 与 CI 路径可能接受没有当前锁身份的旧供应。见 `input-lock.md:17,183–184`。
2. `nightly_toolchain.py:664–668` 在 verify 引入 workflow_support，统一锁与断网清单未覆盖该文件。见 `input-lock.md:113` 和 `evidence.md:199`。
3. `sdk_node_endurance.py:110` 丢弃 check_cache 实测的 DrvFS 权限记录。见 `environment.md:11`。
4. `qaplet-cosmopolitan-5.0.0-upgrade.md:3,40` 仍将 B2 称为当前锁。见 `agents/review.md` 的原件身份要求。
5. 判断项 Duplicated Code。native_io、pages64k、sdk_guest 均重复核对消费身份与范围。
6. 判断项。Release 优先与 ADR 0004 固定 Run 的生效边界需说明。见 `agents/domain.md`。

### 88539679

1. `nightly_toolchain.py:683–686,758` 拒绝本次输入别名，仍可能用选型报告覆盖上一次候选锁或报告。见 ADR 0013 的保留要求。
2. `m3_native_matrix.py:691–692,815–817` 允许重复指定同组。第二次复用原路径将首次结果改写为失败。见 `input-lock.md:31`。
3. 同文件的 `719,757,812–815` 在准备工作失败时没有标识受控范围。见 `input-lock.md:31`。
4. 判断项 Duplicated Code。`startup_loaders.py:248` 的用途判断与 `input_lock.py:226` 重复，同时指定 fetch 和受控标志时优先级不同。

### 78978db6 增量

未发现直接违反明文规范的增量。另有两个判断项。

1. Primitive Obsession。`pages64k.py:126–127` 接受仅含路径的清单引用，`core_gate.py:168–175` 只有在提供 SHA-256 时才校验长度和摘要。
2. Data Clumps。`pages64k.py:125,140,186,205` 分开传递报告和身份，回读与最终签发两次读取可能记录不同文件。

## Spec

### bb31ad30

1. §9 “规定的生命周期和混合资源循环”。Darwin 耐久工作负载无法读取候选锁。
2. §9 “Commander、Clack 真实应用”“五原生目标”。验收脚本未覆盖按平台选路的加载器。
3. §17.D “版本与来源报告”。`nightly_toolchain.py:709–721` 对缺件或坏缓存报告了 Nightly URL，实际未发生回退。

阶段缺口为 §9 五原生、长测和严格判定，§9.1 未取得冷缓存构建成绩。§16 允许提前执行的 U05 已调查 76 个提交和 15 个补丁。未发现 §20 所指的范围扩张。

### e060c1c1

1. §9 “同一个 APE 字节必须在各目标平台验证”。`pages64k.py:121–155` 只检查来宾持有产物，未逐条验证实际 argv、用例唯一性和原始输出。
2. §6 “保持内容寻址缓存、原子物化和坏缓存拒绝机制”。`nightly_toolchain.py:594–600` 在正式路径冻结及检查，失败会留下坏缓存。
3. §3 “保留每个基线的源码、配方、产物和实际执行结果”。文档和复建命令指向 B2，当前锁为 B3。

阶段缺口为 §9 五原生、长测、完整离线以及严格证据和独立审查。包内仅有 B2 部分原件的记录。用户确认继续本地验证，保留 B 候选。未发现范围扩张。

### 88539679

1. §3 “保留每个基线的源码、配方、产物和实际执行结果”。`nightly_toolchain.py:682–686,708,758` 在相同目录重试选型会覆盖上次成功的报告。
2. §9 “旧基线的通过结果仅作为对照”。`pages64k.py:122,125–146,163–186` 校验文件和命令，仍需将直接或合并导出的生产报告、锁和范围绑定于当前供应。否则字节相同时会错归历史记录。

阶段缺口为 §9 五原生与正式回读。未发现范围扩张。当前保留 B 候选，C 仍等待 B 的验收。

### 78978db6 增量

1. §9 “既有严格证据读取和必要独立审查”“旧基线的通过结果仅作为对照”。`pages64k.py:126,146` 对来宾清单和原始导出引用缺少完整性要求，缺少摘要时允许换件。
2. §3 “保留每个基线的源码、配方、产物和实际执行结果”。`nightly_toolchain.py:659,682–686,759` 选型与普通验证共用默认路径，后运行的 verify 可能覆盖选型回执。

未发现越界。§9.2 要求验收后晋级。此轮仅针对增量，未覆盖后续修复及完整原生验收。

四轮 Standards 共 19 项，最严重的是普通入口未完整绑定供应身份。Spec 共 10 项实现或记录问题，最严重的是 64 KiB 可能回读另一份 APE。各轮另列验收缺口。
