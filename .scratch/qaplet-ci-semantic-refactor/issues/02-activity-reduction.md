# 收缩活动中的验证面

Type: task
Status: claimed

普通 Push 的语义 workflow 使用一个 planner、一个 portable producer 和 Linux x64 target matrix。历史 M0/M3 workflow 保留为兼容入口，待 consumer executor 和供件证明完成后迁移。

## Comments

2026-12-22：新增 `.github/workflows/ci.yml`、`m3_groups.py` 和测试族入口。真实 M3 lane 迁移与旧 workflow 删除仍待后续批次。
