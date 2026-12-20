# M4 client development kit · 网络客户端试用

The opt-in Network profile reports `0.3.0-dev`. The regular SDK and published Alpha.3
binaries stay on their existing configuration and ABI 1. Use Node compatibility
mode for individual scripts. A packaged application gets the same bindings from
its own Network host.

这是本地开发包。使用 Windows 或 Linux x64，保留 IPv4 回环。独立文件模式使用
`run --compat=node`。应用启动不需要 Python、Node、npm 或原始应用目录。
只使用受信任的本机测试服务或获准的目的地址，运行时不提供网络沙箱。
不要把测试证书用作生产根。下面的命令假定当前目录包含试用包，端口和摘要需取自你的测试服务及独立可信清单。

## Try it · 快速开始

For a loopback JSON smoke test place a file named `hello` containing
`{"message":"hello, Qaplet"}` in a new empty directory. In that directory the
test server can be started with `python3 -m http.server --bind 127.0.0.1 --protocol HTTP/1.1 8765`
(Python 3.11+ on the test server only). Run the clients from the kit directory.
For HTTPS, supply an explicit trusted PEM root file, the correct DNS hostname and
a server negotiating HTTP/1.1 ALPN. The HTTPS examples below assume that service
on port 8443. No default system roots are loaded.

在空目录创建名为 `hello` 的文件，内容为上面的 JSON。在该目录运行上述
Python 3.11+ 测试服务。在试用包目录运行客户端。HTTPS 示例另需本地支持
HTTP/1.1 ALPN 的服务、SAN 包含 localhost 的有效证书和受信任的 CA 文件。
Windows PowerShell 把 `./` 换成 `.\`，跳过 chmod。

```sh
chmod +x qaplet.com m4-download.com
./qaplet.com --version
./qaplet.com run --compat=node examples/fetch-local.mjs -- 8765
./qaplet.com run --compat=node examples/http-client.mjs -- http://127.0.0.1:8765/hello
./qaplet.com run --compat=node examples/http-client.mjs -- https://localhost:8443/hello issuer.pem
./qaplet.com verify m4-download.qjb --portable
./qaplet.com run m4-download.qjb -- https://localhost:8443/payload issuer.pem first.bin "$SHA256" "$SHA512"
./m4-download.com https://localhost:8443/payload issuer.pem second.bin "$SHA256" "$SHA512"
```

Use a private staging directory and a new filename for each download. Pass
lowercase hex SHA-256 and optionally SHA-512 from a trusted source. Only consume
a file after exit 0 and retain the accompanying licenses. A normal failure
removes the new file. Abrupt process termination can leave a partial file.
The independent example streams to a descriptor, computes both hashes and syncs
the file. It rejects redirects and encoded payloads. No download occurs in
`pack` or `compile`. A separate native fetch command would duplicate this
policy, so acquisition is explicit in the example.

在私有暂存目录使用全新目标文件名。摘要用小写十六进制，SHA-256 必填，
SHA-512 可选。进程异常中断可留下部分文件。只有退出码为 0 时才交给离线工具。
安装、升级和回滚由独立 Onedir 示例负责，健康检查仅检查文件、入口和版本。
不启动 Salt 服务。Windows 不承诺目录同步，未验证断电持久性。

## Client contract · 能力边界

| Package | Implemented subset | Limits |
| --- | --- | --- |
| N4-01 | `node:net` connect, createConnection, Socket, half-close, pause/resume, drain | TCP clients plus ephemeral `127.0.0.1` listeners. 64 sockets maximum per Runtime, 64 KiB high-water mark and 1 MiB write queue per connection, subject to lower host limits. |
| N4-02 | `node:dns` and `node:dns/promises` lookup, family, all, timeout, signal | ASCII names, 64 distinct addresses. TCP prefers IPv4 and tries one address. A cancelled resolver can retain a worker until the OS call returns. |
| N4-03 | `node:tls.connect`, PEM trust, SNI, time, hostname, chain, HTTP/1.1 ALPN, TLS 1.2/1.3 | No trust-store discovery or insecure fallback. HTTP/1.1 required even for raw TLS in this profile. |
| N4-04 | `node:http`, `node:https` request/get, streaming chunks, bounded opt-in Agent | Single-use by default. Agent keeps up to 8 idle sockets for 1 s. No pipelining. |
| N4-05 | `node:http.createServer`, request events, response write/end, sequential keep-alive | Port 0 on 127.0.0.1 only. Maximum 100 consecutive requests per connection. No pipelining. Server manages framing. Response writes up to 64 KiB. |
| N4-06 | Fetch, Headers, Request, Response, text/json/arrayBuffer, body reader, async iteration, gzip | 16 KiB headers, 16 MiB default body and read-all limit. Explicit streaming limit up to 256 MiB. Pass a positive timeout in ms for a total request deadline. |
| N4-07 | Single-session EventSource, WebSocket client, local WebSocket test server | No automatic reconnect. SSE lines up to 16 KiB and events up to 65,536 JS code units. WS/WSS client with no extensions, subprotocols or credentials. Frame up to 65,535 bytes. Message up to 256 KiB and 128 fragments. |
| N4-08 | `node:crypto.createHash` with SHA-256/384/512, explicit local fixtures | HMAC and random are private. No public timingSafeEqual. |

HTTP/1.1 parsing is incremental JS over bounded socket reads. The historical C
probe only recognizes a fixed Content-Length response, so it is unsuitable for
chunked or streaming requests. No new parser dependency. Fetch supports the
documented subset, without the complete Web Streams or Node Agent contracts.
ARM64 link evidence alone establishes no platform
qualification. No public registry or production TLS qualification is implied.

## Local service experiment · 本机服务实验

Use a build containing the server factories. The earlier client-only kit
at `56be676d` does not include them. The following example starts its own
ephemeral loopback server. It requires no external packages.

```sh
./qaplet.com run --compat=node examples/connected-local.mjs
```

该示例在一个进程中运行 HTTP 服务、Fetch、SSE 和 WebSocket 回显。
服务端只接受 IPv4 回环地址及系统分配的端口。HTTP 按顺序复用连接，
不处理流水线。EventSource 在本次连接结束后关闭，需由应用决定是否重连。
`WebSocket.createServer` 是本地测试扩展，限定根路径，不接受浏览器 Origin、
子协议或扩展。不能用作对外服务。二进制消息按 Buffer 交付。WSS 客户端
使用 `new WebSocket(url, {ca: pem})`，必须提供根证书。握手仅在固定协议
输入上调用现有 PSA 摘要，不新增通用 SHA-1 API。

The default socket inactivity deadline is 30 seconds. Supply an explicit
total timeout for Fetch. Fetch buffers outgoing bodies up to 16 MiB. Use
`node:http` or `node:https` for streaming uploads. Do not use these
development profiles for untrusted services.

## Build and verify in the checkout

Use the [complete 4.1.2 source release](https://github.com/Mbed-TLS/mbedtls/releases/tag/mbedtls-4.1.2)
including TF-PSA-Crypto 1.1.2. Place the tar.bz2 named in
`toolchains/m4-tls-candidate.lock.json` under `.cache/sources/mbedtls-4.1.2/`.
The builder checks size, SHA-256, both versions and both dual-license texts.
Use Ubuntu with the existing producer inputs, CMake (tested with 3.31.6),
Ninja and OpenSSL. Choose a fresh output directory.

```sh
python3 scripts/qjb_preview.py build --m4-provider --installer --check-builtins -o out/m4-client
python3 scripts/m4_tls_test.py out/m4-client/tls-client.com
python3 scripts/m4_client_test.py out/m4-client/qaplet-one.com
python3 scripts/m4_socket_test.py out/m4-client/qaplet-one.com
python3 scripts/m4_ws_test.py out/m4-client/qaplet-one.com
./out/m4-client/qaplet-one.com run --compat=node tests/fixtures/network/server.mjs
./out/m4-client/qaplet-one.com run --compat=node tests/fixtures/network/ws.mjs
python3 scripts/m4_application_test.py out/m4-client/qaplet-one.com --cache .cache --output out/m4-apps --salt
```

Omit `--installer` for the Network-only host, which reuses the gzip codec
privately and excludes libarchive and XZ. Use the combined host for Onedir.
The optional Salt trial requires both locked host archives under
`.cache/sources/salt-VERSION/`. To run Windows fixtures use a working OpenSSL
configuration. Tests generate ephemeral credentials and bind only to loopback.

The same WorkPool and owner poll drive all public client callbacks. No worker
holds JS values. C handles nonblocking sockets, poll interests, monotonic
transport deadlines, queue reservations, TLS calls, and cleanup. TLS/X.509
allocations are charged through the runtime allocator. PSA-wide allocations
use a separate allocation path and are outside per-runtime accounting.
The runtime owns queued copies and lends only bounded chunks per JS call.
Factories capture private services before user scripts. ABI and default host
rollback require only omitting the optional build flags.

The producer checks all four link maps. The provider directory contains
the M4 delta SBOM, source inventory, license materials and complete upstream
archive. Installer builds retain XZ's internal SHA-256 checksum, checked against
the locked liblzma archive. The old Mbed TLS subset is excluded.
No upstream signed build attestation is inferred.

## Earlier private probes and measurements

### Commander loopback transfer

With the existing Commander 15.0.0 fixture in the cache, run the following
from the repository root. The destination must be new.

```sh
python3 scripts/m4_tls_test.py out/m4-client/tls-client.com \
  --commander-cache .cache/npm-m3-02 --received out/m4-received
```

Python supplies the local HTTPS server, expected SHA-512 from the npm lock,
and output directory. The native probe sends a fixed GET and accepts a single
HTTP/1.1 200 response with one exact Content-Length. Headers are restricted
to printable ASCII, at most 16 KiB and 64 fields. The probe buffers at most
64 KiB for the entire response. Encoded or partial responses, redirects,
chunked transfer and extra bytes are unsupported. The native probe verifies
SHA-512 before returning the binary body. The fixture also compares it to
the locked input before writing it. Use the resulting directory as
`--npm-cache` with the DX tool. This tests the transport and offline handoff.
These results concern the original native probe only.

Windows and Ubuntu x64 exercised TLS 1.2 and 1.3, AES-GCM and TLS 1.2
ChaCha20-Poly1305. Rejections covered trust, hostname, ALPN, truncation,
capacity, deadline and cancellation. ARM64 has link evidence only.

### Development measurements

For comparison only, the M4 changes through `99c8f256` were applied to a
temporary copy of the DX source at `598bf4f9`. The release kit excludes M4.
The table gives file sizes in bytes.

| Image | DX | DX with provider |
| --- | ---: | ---: |
| Runtime | 6000621 | 6889057 |
| App host | 5988856 | 6811889 |
| Tool including host | 8214861 | 9550780 |
| Commander app | 6203073 | 7026106 |

Three Ubuntu launches with fresh loader directories gave median tool startup
of 84.93 and 83.84 ms, with peak RSS of 3072 and 3328 KiB. Commander took
158.24 and 156.78 ms with 11432 and 11832 KiB. OS page caches were retained.
The local TLS 1.3 probe used a one-byte pump budget. Its server measured
48.01 ms for the handshake and the entire client peaked at 3328 KiB.
That RSS includes the runtime. Per-connection memory remains unmeasured.

## Locked Cosmo 5.1.0

The source reference is 3b5cef4ad7a0c6b5e7517491d97eaeae9565278c.
The Mbed TLS fork identifies 2.26.0 in third_party/mbedtls/README.cosmo.
The toolchain asset and upstream source tree have different roles.
Inspection of the pinned x86_64 and aarch64 libcosmo.a symbol tables and the
source configuration gives the following engineering boundary.

| Feature | Available evidence | Decision |
| --- | --- | --- |
| SHA-256 | Existing pinned QJB subset and digest tests | Reuse the streaming digest |
| SHA-512 and HMAC | Source config enables SHA512 and MD. No corresponding public Mbed TLS digest or HMAC symbols found in either archive | The optional Network build uses TF-PSA-Crypto |
| Randomness | getrandom, getentropy and arc4random_buf symbols on both targets | Check runtime error handling and platform support before binding TLS entropy |
| X.509 and TLS 1.2 | Source config enables certificate parsing, client and TLS 1.2. No public parse or handshake implementation found in the shipped libraries | Do not use this legacy backend |
| TLS 1.3 | No matching protocol configuration in this fork | Unsupported by this candidate |

Do not enable the legacy protocol configuration. Reusing additional source would
expand the locked source set and license inventory and require both architecture
builds, an update policy, trust store selection, hostname and chain validation,
timeouts, cancellation and negative fixtures. A maintained separate backend would
also add an independent dependency and build matrix. Compare those costs before
any lock change. Keep the digest boundary independent of the TLS adapter.

## Offline inputs

Cosmo supplies inflate, uncompress and CRC32. The DX tool uses bounded gzip
inflation of exactly locked npm archives with the tar member ranges derived from
the checked source inputs. This does not expose a general tar extractor. The QJB
reader still requires STORE, checks CRC and SHA-256 and bounds the complete archive.
Do not treat availability of Deflate as enabling compressed QJB entries.
The explicit Python registry path verified Commander 15.0.0 over HTTPS including
SHA-512 integrity. Its local archive SHA-256 is
`632c1e039b31e98fa79c4fae5b10a5ffbbf9df0f21c9ffb3d74e95734b30696f`.
Neither native application packaging nor the default tests contact a registry.
