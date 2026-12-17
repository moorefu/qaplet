# Install Bootstrap

第三个应用是独立的可信离线资源释放器，见 [源码](../../examples/install-bootstrap/main.mjs)。使用 QJB 或独立 APE 交付，同一入口只依赖通用 JS 文件接口。示例不改系统配置、不联网、不调用安装器。版本范围见 [资源示例](../../docs/specifications/qjb-v1.md)。

验收要求包括嵌套目录、逐字节复制、已存在目标保护、路径拒绝及部分写入清理。并发修改目标、升级及卸载均不在本轮支持范围。
