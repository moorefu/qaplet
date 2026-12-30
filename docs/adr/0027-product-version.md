# 0027 由源码根目录 VERSION 决定产品版本

状态为 Beta 发行准备决策。沿用 [应用编译器](0026-composable-application-compiler.md) 的 Profile 和 Host 边界。

## 问题与决策

此前默认 SDK 和 Network 由不同位置赋值。同一源码会显示两种产品版本，测试也可能只验证旧常量。现在仅手工维护源码根目录 `VERSION`。它包含一行 ASCII SemVer，结尾可有一个 LF，不含前缀、空格或 BOM。解析入口为 `scripts/version.py`，以脚本所在源码树为准。构建不查询最近标签，也不拼接时间、目录、分支或提交号。Git SHA、树、配方、输入锁和构建时间由独立来源记录承载。

| 身份 | 来源与消费者 |
| --- | --- |
| 产品 | `VERSION` 派生能力矩阵中的 identity.version、Runtime、CLI、App Host、编译器与 SDK 的产品版本。默认和扩展 Profile 通过能力矩阵区分 |
| JS | 保留已有 `process.version` 的 v 前缀及 `process.versions.qaplet` 的裸版本。它们不代表 Node.js 兼容级别 |
| 协议 | Embed SDK ABI 1、QJB v1 分别受自身兼容合同控制。应用自身的命令行版本由应用决定 |
| 第三方 | 引擎、补丁、编译工具和库读取各自的输入锁。产品升级不改动依赖及缓存身份 |
| 发行 | 标签必须精确等于 v 加产品版本。版本入参只能用于核对。无发布演练验证受验提交的 VERSION，不创建标签。历史发行以原始快照及清单为准 |

## 升级和验证

只编辑 `VERSION`，在仓库根目录运行以下命令。生成器只派生矩阵中的版本字段并更新受控输出，提交时将有差异的派生文件一并纳入。不要手改生成头，也不要更新历史测试摘要。

```sh
python3 scripts/version.py --generate
python3 scripts/version.py --check
python3 scripts/version.py --json
python3 scripts/version.py --tag
python3 scripts/version.py --archive desktop-starter
python3 scripts/dev.py check
```

在 Ubuntu 的独立构建目录运行正式产品配方，复核实际 CLI、内嵌 Host、独立 SDK 和各模式应用的身份。SDK 仅内部核验。跨版本旧缓存不能替代重建。

```sh
python3 scripts/qjb_preview.py build -o out/release-product --m4-provider --installer --large-archives --app-modes --check-builtins
out/release-product/qaplet-one.com --version
```

构建前检查生成文件漂移。源码归档要带 VERSION、生成文件和构建所需的源码，离线依赖放在根目录的物理 `.cache/` 下。无 Git 的本地构建不推断提交身份，正式 CI 仍要求可追溯的 checkout。浅克隆、分离 HEAD 和 PR 测试合并执行同一版本解析。以受验源码重新核对来源、产物摘要和声明平台后，才可绑定发行身份。

普通产品资格和完整平台资格都要求消费同一份扩展产品 CLI、内嵌 Host 与矩阵。在各原生目标实际编译运行三种显式启动模式，读取外置 STORE 样本，核查模式、版本、退出状态、摘要与供件归属。基础 SDK 重建和其他平台合同仍单独执行。资格成功不能代替许可核定或正式发行授权。

回退时按提交恢复 VERSION 与相应派生输出，重建受影响产品，独立核对输入和版本。保留原始资格及历史发行材料。

## 仅本地增量验证

日常开发中若下一次只改产品版本，在修改前给上述扩展产品构建命令追加 `--local-deps seed`，记录 `out/release-product/logs/local-deps.json` 中的 sha256。独立 SDK 另用一组输出和摘要。

```sh
python3 scripts/sdk.py build --output-dir out/sdk-seed/artifacts --report out/sdk-seed/build.json --local-deps seed
```

SDK 的摘要位于报告的 local_deps.sha256。升级后按上节重新生成，在同一检出中保持原配方、换用空输出目录，将 seed 换成本人保存的相应摘要。复用键绑定检出、锁定依赖、编译器和配方。两个入口各自检查双架构对象，重新编译产品源。输入变更、摘要错误或文件缺失均须重新生成种子。勿采用外部提供的缓存或摘要。

这项优化仅用于开发复验。常规命令仍独立编译，正式资格和可复现构建不得使用本地种子。
