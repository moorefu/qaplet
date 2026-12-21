# M4.1 手动网络实验

在仓库根目录运行。使用独占的新输出目录。不要把私钥、原始日志或实验程序装入发行包。实验工具只使用本地环回。预先准备仓库的固定 Cosmocc 5.1.0、QuickJS、M4 Provider、Installer、Node Oracle 和 npm 缓存，按 [开发说明](../../docs/development.md) 核验执行环境。App 和 Fat APE 在 Ubuntu 构建。Windows 只消费同一文件。

## 构建与短测

```sh
python3 -B scripts/qjb_preview.py build --m4-provider --installer --check-builtins -o out/kit
python3 -B -m unittest discover -s tests/contracts -p test_m41_ws.py -v
python3 -B scripts/m4_socket_test.py out/kit/qaplet-one.com
python3 -B scripts/m4_client_test.py out/kit/qaplet-one.com
python3 -B scripts/m4_ws_test.py out/kit/qaplet-one.com
python3 -B scripts/m41/api.py out/kit/qaplet-one.com .cache
```

短合同通过仓库 make check 的 unittest discovery 运行，缺本机 Node 时显式 skip。它注入真实 JS 工厂、失败计时器和假传输，不能代替 Qaplet 双端回环。以下所有命令只手动触发。

## 事件等待和真实宿主

```sh
lab=$PWD/scripts/m41
cache=$PWD/.cache
tool=$PWD/out/kit/qaplet-one.com
out=$PWD/out/measure
mkdir -p "$out"
bash "$lab/build.sh" "$out/bin" "$cache"
python3 -B "$lab/readiness.py" "$out/bin/reactor.com" "$out/poll"
python3 -B "$lab/readiness.py" "$out/bin/epoll.com" "$out/epoll" --backend epoll
python3 -B "$lab/split.py" "$out/bin/split.com" "$out/split"
python3 -B "$lab/split.py" "$out/bin/split-bounded.com" "$out/bounded"
for bin in reactor reactor-bounded; do
  for n in 1 62 63 64 65 128; do
    bash "$out/bin/$bin.com" "$n" 3 wait
  done >"$out/$bin-idle.csv"
done
python3 -B "$lab/hold.py" "$tool" "$out/tcp.json" tcp
python3 -B "$lab/hold.py" "$tool" "$out/tls.json" tls
python3 -B "$lab/hold.py" "$tool" "$out/recycle.json" tcp --steps 64 --rounds 20
python3 -B "$lab/layers/run.py" --tool "$tool" --cache "$cache" --out "$out/layers" --layers tcp tls http fetch sse ws file --sizes 64 1024 --counts 1 4 16 --repeats 3
python3 -B "$lab/layers/run.py" --tool "$tool" --cache "$cache" --out "$out/bulk" --layers tcp tls http fetch file --sizes 16384 65536 1048576 --counts 1 4
```

- Windows 用 python 替换 python3，直接运行 .com。单独运行 iocp.com，退出 77 表示不适用。Windows 的完整就绪矩阵会返回非零，必须逐项检查 summary.json 的退出码和错误。默认 14 档并发。双端同进程消耗两个 fd，split 每条连接仅占被测端一个 fd。测试机需要足够的临时端口和 fd，Linux 本轮上限 10240。
- wait 输出列为等待项数、轮次、墙钟 ns、进程 CPU µs。-1 预热。split 记录往返扣除对端实测停留时间后的剩余延迟，包含收发和调度。少量重复下 P99/P999 常为样本最大值。readiness 的 ru_maxrss 保留 OS 原始口径。hold 的 RSS 用字节，Windows 用进程句柄，Linux 用 /proc 文件描述符。hold 的 OpenSSL 只生成临时测试证书。
- ARM64 回环使用已有解包 guest，在 Ubuntu 设置 TOOLS 为固定工具链 bin 目录，再执行 `bash scripts/m41/event/guest.sh "$out/bin" "$TOOLS" "$cache/guests/unpacked/ubuntu-noble-6.8.0-147-4k" readiness`。使用外置加载器测试同一 APE 的 ARM64 分片。虚拟机关闭外网。
- 启动实验在 WSL 挂载盘运行 `python3 scripts/m41/startup.py out/startup "$tool" /path/to/comparator.com`，需要 /usr/bin/time。用 `strace -f -tt -e trace=poll,ppoll,epoll_wait,clone,clone3,connect -o out/trace.txt /bin/bash "$tool" run --compat=node examples/connected-local.mjs` 比较就绪调用。把 ppoll 参数为零的调用单列。不要用 strace 下的墙钟推导吞吐。
- 详见 [libevent 和 libuv](event/README.md)、[libev 和 c-ares](others/README.md)、[原生传输](native/README.md)、[JS 分层](layers/README.md)。第三方实验输入与产品锁独立。
