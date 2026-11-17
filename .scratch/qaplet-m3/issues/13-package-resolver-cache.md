# 13: 包解析、条件与配置缓存

**What to build:** node_modules/exports/imports/main/自引用、createRequire/resolve 与固定条件工作；缓存失败分类及 realpath 经过验收。

**Blocked by:** [12 Node 文件判型与完整 ESM URL 身份](12-node-format-esm-identity.md)

**Status:** ready-for-agent
**Execution state:** not_started
**Parent:** [正式 M3 规格](../spec.md)
**Decision coverage:** Q8、Q33、Q34、Q35
**User stories:** US-019、US-020、US-025、US-028
**Contract coverage:** B08、B09、B20、B22
**Acceptance coverage:** AC-M3-02、GX-04、GX-05

## Acceptance criteria

- [ ] 真实文件包通过node_modules、exports/imports/main、自引用及bare legacy-main回退加载；ESM exact与require扩展/目录搜索不能互相套用。
- [ ] 提供声明的createRequire/require.resolve核心选项，import/require条件与node/module-sync/default对象规则分别验收，node-addons禁用及Oracle对应flags明确。
- [ ] 默认realpath及symlink成功/失败按实际OS证明；preserve-symlinks系列、自定义conditions、loader hooks、.node和隐式网络安装明确拒绝。
- [ ] package首次成功/缺失元数据固定，CJS删除不清元数据；普通缺文件、无效JSON配置、已建ESMjob失败逐层probe，不统一永久负缓存。
- [ ] 单package.json256KiB、缓存256作用域/2MiB、resolver1024项/1MiB均在native16MiB内；淘汰仅重算允许项，不改变固定身份/配置。
- [ ] 声明API/选项的正向与缺失/非法/越界case、错误通道和缓存重载资源计费齐全；未持有source可释放、逃逸对象保留，不提供ESM图重置。
- [ ] 沿用Q5／Q47／Q53接缝，以公开CLI/包外纯C及适用固定Oracle验证外部结果、错误字段、偏序和实际资源责任，不绑定私有字段/分配次数/全文消息；真实OS与受控故障/引擎probe分开留证。
- [ ] 本票首次接入的资源同时执行B22有限预算、B20错误/首因、B21能力/类型及适用stop/close/物理退役合同；39/38是组合核验，不是延后实现这些责任的理由。

## Verification and handoff

本票验收对应纵向行为的公开正负闭环及适用定向检查；全范围平台/耐久门禁由43–48汇总，未实跑平台保持not_run/partial，不外推支持。记录实际source/recipe/SDK/APE/消费者/Oracle/npm输入、命令和raw日志及清理事实；没有取得/运行的证据不填成功。构建/SDK供应在Ubuntu，其他宿主消费供应字节；复用既有本地入口与仓库根缓存，不隐含新增CI/推送授权。

完整要求以[父规格](../spec.md)为准，逐项分工与完整预算见[覆盖表](../coverage.md)，领取顺序见[任务索引](../README.md)。本票不修改父规格或扩大已确认范围；旧M1/M2合同与正式欠项保持原范围。

## Comments

2026-11-07：用户确认48张拆分后发布；本票仅创建为ready-for-agent，尚未领取、实现或取得新增产品验收。
