# M4.2 手动复现

本目录不增加日常长测。与 M4.1 共用固定 npm 输入、Node Oracle、Ubuntu 22.04 构建机、工具链和测试服务。保留各次输出，重放使用新目录。两端先核对 qaplet-one.com 摘要。网络实验只访问本机回环。应用和探针只消费已核对的项目输入。

## 生产与短测

在固定产品快照执行预检后，在 Ubuntu 使用仓库原有缓存。源码 e73c25e3 包含网络和安装器产品代码。其后的提交提供本手册和附加测试脚本。T 为原生路径，K 是供件目录，O 是该平台独占的输出目录。Windows 使用相同的已生产文件、python 和本机路径。

```sh
python3 -B scripts/qjb_preview.py build --m4-provider --installer --check-builtins -o out/trial
K="$PWD/out/trial"
T="$K/qaplet-one.com"
O="$PWD/out/replay"
mkdir "$O"
python3 -B scripts/m4_socket_test.py "$T"
python3 -B scripts/m4_client_test.py "$T"
python3 -B scripts/m4_ws_test.py "$T"
python3 -B scripts/m42/resources/audit.py "$K" "$O/audit"
bash "$T" --timeout-ms 14000 run --compat=node scripts/m42/pressure.mjs
bash "$T" run --compat=node tests/fixtures/network/sse-bounds.mjs
python3 -B scripts/m4_application_test.py "$T" --cache "$PWD/.cache" --output "$O/apps" --salt
python3 -B scripts/m42/parity.py "$T" "$O/apps" "$PWD/.cache"
```

按 [镜像应用说明](apps/README.md) 先在 Ubuntu 生产镜像，再在 Windows 消费。第五个示例用开发 ZIP 内的 connected-local.mjs、connected-local.qjb 和 connected-local.com。下载器、安装器及 Commander 使用本机回环与新建的临时目录。Onedir 需要已锁定的本平台 3006.23、3008.6 两份原件。

## 手动计时

先用普通制品。wake.py 采样 62、63、64 条真实连接，Windows 用 wsapoll 替换 epoll。旧制品必须显式指定 --legacy-timing-only --backends poll。不要把强制模式与平台默认混合统计。旧版 wake0 数据仅有时间意义。

```sh
python3 -B scripts/m42/wake.py "$T" "$O/owner.jsonl" --backends poll auto epoll
python3 -B scripts/m41/layers/run.py --tool "$T" --cache "$PWD/.cache" --out "$O/bulk" --layers tcp http fetch file --sizes 1048576 --counts 4 --warmup 1 --repeats 3
```

单独编译插桩副本，基线使用 ac181424 的脚本与源码，新版样本使用 c53c48f7。禁止混用插桩与普通制品速度。原始输出行中的 stderr 保存累计样本，汇总读取器使用最后一份，检查运行批次、成功数、P95、摘要格式与计数器一致性。

```sh
python3 -B scripts/m42/profile.py out/profile
python3 -B scripts/m41/layers/run.py --tool "$PWD/out/profile/qaplet-one.com" --cache "$PWD/.cache" --out "$O/profile" --layers tcp tls http ws sse file fetch --sizes 1024 --counts 1 4 --repeats 3
python3 -B scripts/m42/counters.py "$O/counters.csv" "$O/profile"
```

[容量脚本](capacity/README.md) 的 C 抽取输入必须是 5364e285。独立 [IOCP](iocp/README.md)、[TLS over IOCP](iocp-tls/README.md) 使用本地 Ubuntu 生产，Windows 原生执行。计数器、CLI 暴露的资源快照和进程层观测分开分析。完整口径见 [技术报告](../../docs/development/m42-report.md)。
