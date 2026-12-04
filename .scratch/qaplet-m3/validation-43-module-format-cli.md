# 43 模块格式 CLI 补充验收

Windows x64 和 Ubuntu WSL2 x64 在同一 Ubuntu 供应上通过了 #12 的三项普通 CLI 合同。受控的 loader URL 差异也在这两个声明目标上重现。所有进程均通过实际常规文件连接 stdin、stdout 和 stderr，使用同宿主的签名 Node v24.21.0。

| 合同 | 两宿主的实际观察 |
| --- | --- |
| `12-body-boundary` | 直接启动原始 CommonJS 正文，两端 exit 1 并报告语法拒绝。原断言入口加载同一正文，两端 exit 0、stdout/stderr 为空，观察到 SyntaxError 且逃逸语句无副作用。 |
| `12-unhandled-evaluation` | 原入口导入原依赖后，两端 exit 1 且 stdout 为空。Node 报告来自依赖的原始错误，Qaplet 记录 code 7 和相同的异常内容。 |
| `12-default-format-warnings` | typeless package 的原入口 exit 0，分别发出一次 `MODULE_TYPELESS_PACKAGE_JSON`。显式 CommonJS 的原入口 exit 1，分别在语法错误前打印一次无 code 的格式警告。Node 提供 PID、文件路径及建议，Qaplet 使用较短的诊断。 |
| `12-captured-url-service` | 修改公开 URL getter 后，Qaplet exit 0，断言检查 query/fragment 和求值序号。Node exit 1，原件记录该 getter 抛出的异常。矩阵在 `controlled-owned-loader-url` 下记录这项预期差异。 |

验收使用 `93dc8bf145eae88d0050cd2349c64a35b6b2777d` 的 Ubuntu 供应。SDK recipe 为 `ad7a688f564edf2b1317067bf0abc2adef94dfe405e24b8ade52cbd09f803b5a`，SDK 为 `7cadd74b8db383a642de8de5d755e9208debd3d4ff9f635fdebcde26c768a4d5`，两端 CLI SHA-256 同为 `dfad6c2cece5fdaf0ccbd4caf9d00c64f1bac195194f199980ec68f1baa50cb3`。文件审计逐字核对 CLI 与 ZIP 成员，并将十份入口及依赖同时与已固定的 Git blob 和 SDK ZIP 成员核对。[供件字节审计](F:/qaplet-m3-build-work-20261201/m3-module-format-remaining-proof/supply-audit.json) · [Node 签名收据](F:/qaplet-m3-build-work-20261201/m3-module-format-remaining-proof/acquisition.json)

普通 module-format Oracle CI 路线增加原始文件的补充采集和回放。三项普通合同适用于五个原生目标，实际 macOS x64、macOS ARM64 和 Linux ARM64 待运行。受控 URL 合同的声明目标为 Linux x64 和 Windows x64。OS alias、权限与其他 #43 项分别留证。本次仅运行两端的定向 suite，#43 的矩阵状态为 `incomplete`。[Ubuntu 原件](F:/qaplet-m3-build-work-20261201/m3-module-format-remaining-proof/ubuntu-release/index.json) · [Windows 原件](F:/qaplet-m3-build-work-20261201/m3-module-format-remaining-proof/windows-release/index.json)

文件回放重新核对命令、分离的常规文件及实际清理、固定输入、进程退出和诊断。复制的负向样本在重算摘要后仍分别拒绝正文侧效应输出、错误求值诊断、替换的 warning code、反序的警告、改变的受控退出码和伪造的管道路由。省略补充原件时，四项合同通过计分保留为空，既有套件原件仍按自己的范围回放。[两宿主文件回放](F:/qaplet-m3-build-work-20261201/m3-module-format-remaining-proof/release-file-only-matrix.json) · [负向样本与脚本](F:/qaplet-m3-build-work-20261201/m3-module-format-remaining-proof/)
