# B1-embed

Status: ready-for-agent
Resolution: implemented and locally verified

依赖 B0。原始 UTF-8 和装载顺序不变，生成漂移可拒绝。

## Comments

命令及风险见本目录上级的验收索引。

2026-12-18 已落地，勿重复实现。43e47df0。原 1,721 字节工厂等价迁移。python scripts/embed_builtins.py --check 及反例通过，生成器后续收紧至 b62d67a9。
