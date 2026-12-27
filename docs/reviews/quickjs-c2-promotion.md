# QuickJS C2 晋级记录

维护者批准使用 Bellard QuickJS `05ea3cca30c3219fa6fa279ddddad37bb1b6c40f` 和[顺序清单](../../third_party/quickjs/patches.json)中的全部 16 项补丁。Cosmopolitan 保持 5.1.0，SDK ABI 保持 1。此次批准只涉及引擎输入，未签发发行资格。

| 角色 | 旧基线 C | 受验候选 | 正式输入 |
|---|---|---|---|
| 锁 SHA-256 | `fc4572c56a308ed9577bf9415067e56971ae8081fc78eec9d6df86adf0a5f5af` | `35cceacc486d6a292d39d3f9f17dc1ec6cb4861f91d6c97565773a693d7238cb` | `74217a958f7b7129f0d505eb0fa9e2478c5d226b6535ff49da3ef345e3d10c6c` |
| input_id | `191a6edf8e3b44a7457a37d4c47b01e7c8084dfd3c96e9f7a41c0571353c3a76` | `fb84bf2e5c518492773bc043ab96d6f675651791665f87652e87fefe0ed3add4` | `23a0518b80490acad93a67c0f9052f55ce2c7a4ae7b7acb12ba26cccc8ffcbb3` |

## 来源

- 产品提交 `82f50a93f6bd11da6335287102e7c337bf737713`，树 `43d18e837032ba856d4b00b2d87ddfb116af7fe6`。
- [候选资格 52112863312，第 1 次](https://github.com/moorefu/qaplet/actions/runs/52112863312/attempts/1) 的实际提交 `30f4fcfeab6cfd74e2559e659e601a4357a538c7`，树 `4e7bfc132c8e864e3e9c9012912cf7b3abea29a0`。临时入口仅涉及验证工作流、受控准入脚本、离线验证环境传递、合同与说明。未合并这些变更。
- 证据包 17979841267 的 SHA-256 为 `c1f0022242a1389363d2069363a4942d530860a0e0dd7678ccb38163e7a7d105`。原候选五平台 187 份原始回执，181 项必需判定及 191 项全部判定通过。原受控产品和 SDK 保留其构建身份。
- 从[原候选锁](../../toolchains/quickjs-05ea3cca-c2.lock.json)到[正式锁](../../toolchains/qaplet.lock.json)只修改 lock_state 并在 selection 加入 promotion。原有选项、组件清单、元数据、补丁和构建配方均不变。selection 参与 v3 的 input_id 摘要，单独修改 state 无法区分这两次供应。

## 验证及回滚

普通解析器核验组件与配方，原样记录 selection。promotion 是可审计的来源声明，不授予执行权限。独立的 [InputLock 合同](../../tests/contracts/test_input_lock.py) 对照冻结候选、受信字面值和精确锁字节，拒绝缺项、错误来源和摘要。迁移工具只生成待验证候选，不继承晋级记录。后续升级需核准自己的来源并更新相应的正式输入合同，历史输入保留在对应提交。

Ubuntu 中不设置任何候选变量。运行 `python3 scripts/input_lock.py audit --purpose build --report out/pinned.json`、`python3 scripts/dev.py check` 及普通供应。验证新的产品、独立重建、SDK 和五平台原件。正式供应结论由该次独立运行签发。

回滚基线为 `1a2dded2e07cc84502cd9ed6aa8c10b1025e2584`，QuickJS `1cbb32a0b5d235b04cfffb55889958b4ea147fed`。以新提交整体撤回本次引擎、锁、派生头、矩阵和相关合同，保留其他变更。使用原锁重新构建并核验两架构 SDK、旧新应用和网络行为。不得改写受验提交、发行资产或缓存身份。
