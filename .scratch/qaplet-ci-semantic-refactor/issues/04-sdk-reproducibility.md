# 定位相同源码树下三份 SDK 产物的字节差异

Type: task
Status: ready-for-agent

比较 [Integration 51630073806](https://github.com/moorefu/qaplet/actions/runs/51630073806) 与 [Qualification 51630083678 第 2 次运行](https://github.com/moorefu/qaplet/actions/runs/51630083678/attempts/2) 的 Ubuntu SDK 供件。两者源码树均为 `479e98fdb94b9b2910b5cc5b083695a4f14d9f94`，提交分别为 `67f8c45b` 和测试合并提交 `876d9a31`。提交时间和构建参数需要单独核对。

| 文件 | Integration SHA-256 | Qualification SHA-256 |
|---|---|---|
| qaplet-host.aarch64.elf | c6254c4a01c124a7c37b8049672bd3fe801a74792a916884c164917c1ed9a087 | 6142081d85a8d48f40990e144692eb9188dae935a0fb1517cdbfe44383de22c3 |
| qaplet-host.com | 2da04d92dab6dd16e93766e0068620d6839329e00aa122427d098293dfff9901 | c52ba1d025ba70caa82f504c9de2df12d09d9dda402840cdb6710d9f4df7dd63 |
| qaplet-sdk.zip | 47ab216d3e2cb15d067d81f1a0c80fd8f80c1382193c30937fbc3f06f4cd91f8 | e6e4301628207f270743034eca7243dc499cf7aa5b1ac01371fcd4a974015c42 |

1. 固定相同提交、锁、构建时间及构建参数，在 Ubuntu 两个干净目录独立构建，分别核对原始文件与 ZIP 成员、顺序、权限、时间戳。
2. 单独改变提交身份和 SOURCE_DATE_EPOCH，区分允许的版本标识、归档元数据与可执行代码差异。保留首次差异的偏移、段和构建命令。
3. 固定输入的每项字节比较必须一致。由独立消费者核对 ABI、启动和离线重建，保留原始摘要和失败日志。

这三项独立于 Core 离线双构建。完成前不得据此声明 SDK 可复现或授权发布。
