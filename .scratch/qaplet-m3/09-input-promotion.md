# 09 ArrayBuffer 存储观察输入

这是新增引擎 overlay 的局部输入验证与晋级记录，不是 Buffer 全票、普通 SDK、五宿主或正式 M3 验收。供应与探针均在 Ubuntu 构建，Windows 消费同一字节。原始报告保留自己的成功、失败和受控范围。

原 Bellard Commit `2833510432045f72915919cef680ba59e5153b16`、Tree `b2763aa1a9395672adc131322f17d7fad7383053`、VERSION、许可、原 upstream 内容及前两项 patch 不变。新第三项 overlay 为具体 ArrayBuffer storage observer，普通内部存储在实际 free 后退役、成功 resize 后更新实际 usable capacity，成功 transfer 后交付 owner；外部自定义存储与 SAB 不伪装为普通引擎 allocation。SAB 的实际引用由 Runtime 明确的 allocator callbacks 负责。

最终第三项 patch SHA `62b60a0fa687d8a15dda56c2ad504bdb5d6a36c3271476c172feda8619ced613`，patchset `b41422f0a5e074c7a4d0bb08afe5f8bc2ac239bc8565514f04a531a1ae20043b`，patched inventory `4923b11118e778d1cd62683ac9dffa6993880a93eec85d310d42b424fd3110c9`。新物理缓存为主 `.cache/quickjs/2833510432045f72915919cef680ba59e5153b16-b41422f0a5e074c7/source`；engine compatibility 为 `5ca3f7ea484238e8fa07babcfb28979c384ea64d86676cd932ca6a63c607258f`。

根从完整已验旧 Git objects 离线物化同一 Commit/Tree，独立比较全量 pristine inventory 后依次应用 patches，再验证 patched inventory；没有新官方获取成功声明，也没有改写旧 `d418e131993e6539` 缓存。原 source lock 原字节保存于 `third_party/quickjs/history/source-before-m3-storage-observer.lock.json`。首版 overlay 的独立 `b4b474ffcba3e2c5` 缓存、source lock 和 transfer-zero 探针 red 保留，不在原地修补缓存。

候选输入提交 `990ad57c987349e9452d1cd2e60cd0b2147b69fd` 生成 selected canonical lock 与 `toolchains/m3-09-storage-candidate.lock.json`。普通 build resolve 正确拒绝该候选；该原始报告仍为 fail，不改写为 build pass。新 input_id 为 `1fb84fe2700ecd0c97403a71bde8d0a7ce20e30458975b28963652deab1ead3a`。

## 实际受控证据

路径均相对主工作区 `out/qaplet-m3/`：

- `09-input/final-overlay/` 保存实际重建、候选 migration、controlled source verify 和 ordinary-selected refusal。
- `09-sdk-controlled-052244c/` 保存固定源码 `052244c9886741216b46552831fa30f13a8ef00d` 的实际 controlled SDK、前后相同的 immutable source inventory、工具链/原件/组件/模式/链接及双 CPU map/import audit。其 Buffer text fixture 当时仍 red，不以引擎输入验证签发 Buffer 完成。
- `09-input/native-probe/` 的实际 Ubuntu system-C 八项通过；`ape-probe/` 保存从 sealed SDK archive 与同身份引擎公开 header 构建的 fat APE。初次启动引用了不存在的分发 x64 loader，失败原件保留；`ape-probe-linux-corrected/` 使用实际已验 native helper，`ape-probe-windows/` 使用原生 PE，同一 APE 的八项全部通过，前后 SHA 相同。
- `tests/native/engine_storage_observer.c` 与上述 retained probe source 原字节相同，检查小块 alias 持有、resize 后实际容量、same/grow/zero transfer、失败 transfer 与实际引擎内存拒绝、detach、自定义外部/SAB 拒绝、Context/Runtime 关闭。数值从公开 storage info 取得，不断言 allocator 次数或私有 Qaplet 字段。首版 overlay 的同一探针在 `native-probe-initial-overlay/` 留下 transfer red，最终 overlay 通过。
- `09-input/legacy-controlled-linux/report.json` 实际运行 234 项并全部通过。Windows 同一 SDK 的 `legacy-controlled-windows/report.json` 仍为 fail：232 项通过，一项可选 symlink fixture 缺当前 privilege 而 blocked，一项 Node 文件例在继承 stdin/pipe 路由拒绝。`windows-node-route-control/` 对原已验 05 CLI 与新候选执行同一 fixture，二者该路由同样拒绝，显式 regular-file stdio 均成功。没有修改宿主设置，也没有把 Windows 完整 profile 改签为通过。
- `09-c-consumer-controlled-57dc371/report.json` 是改正公开枚举拼写后的独立受控包外 C source 对原 sealed candidate archive 的实际通过；其 Windows 同字节记录仍在 09 工作树 `out/09-controlled-windows-public-c/`。旧 package consumer 的枚举错误和后续 codec/provider tracers 保留各自身份，不重标为该供应运行。

根的 `09-input/promotion-inputs.json` 固定上述原件、探针、候选/source/SDK/archive 身份及 Windows profile 的具体未通过范围。候选验证后只将 canonical `lock_state` 晋级 pinned，input_id 不变；原 selected 文件保留原字节。该输入变更随 09 的后续独立审查交付，普通最终 SDK 仍须在晋级后用实际最终 provider/source 重新供应和消费。旧受控报告不转成普通成绩，后续 43–48 的平台、实际 64K、耐久和严格 reader 门槛保持未验。
