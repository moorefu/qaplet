# P2 降低日常开发等待

Status: needs-triage

产品变更见 [PR 33](https://github.com/moorefu/qaplet/pull/33)，Push 569 秒，PR 759、760 秒。三端 Integration 在 912 到 1046 秒之间，Development Full 1811 秒。日志显示 Linux x64 的 CommonJS、SDK、签名 Node 和生命周期执行耗时集中。按既有合同分别定位冷缓存、准备和实际运行，若涉及大规模重排，留到相应产品变更。不得减少必需断言或复用要求独立生命周期的进程。

验收使用真实产品样本，分开报告排队与执行，目标依次为 300、600、900、1800 秒。
