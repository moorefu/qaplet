# B2-registry

Status: ready-for-agent
Resolution: implemented and locally verified

依赖 B1。规范身份、私有注入、逆序清理、失败缓存与双实例隔离。

## Comments

命令及风险见本目录上级的验收索引。

2026-12-18 已落地，勿重复实现。094735e7。跨上下文、重入、失败和释放见 deliver/logs/factory-test.stdout.log、deliver-abi-nt.json。
