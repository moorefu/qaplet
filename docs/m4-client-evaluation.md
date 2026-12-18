# M4 client capability check

Local development only. The separate M4 candidate lock is opt-in. Default builds,
SDK ABI 1 and automatic CI are unchanged.

## Client

The private DNS work item uses the existing WorkPool. Its completion runs on the
runtime owner. The owner can now start the nonblocking TCP client from that result.
The client reuses the M2 descriptor ledger, cancellation and cleanup. The exercised
transport is IPv4 loopback only. The Loop drives socket readiness and TLS on
the owner thread. There is no public TCP, HTTP or Fetch binding.

Run `node examples/fetch-local.mjs PORT` against a loopback server returning
`{"message":"hello, Qaplet"}` at GET /hello. This is the reference client.
The current Qaplet CLI reports the missing Fetch binding. Keep npm acquisition
explicit and outside pack/compile.

## Opt-in provider

Use the [complete 4.1.2 source release](https://github.com/Mbed-TLS/mbedtls/releases/tag/mbedtls-4.1.2)
including TF-PSA-Crypto 1.1.2. Place the tar.bz2 named in
`toolchains/m4-tls-candidate.lock.json` under `.cache/sources/mbedtls-4.1.2/`.
The builder checks size, SHA-256, both versions and both dual-license texts.
Use Ubuntu with the existing producer inputs, CMake (tested with 3.31.6),
Ninja and OpenSSL. Choose a fresh output directory.

```sh
python3 scripts/qjb_preview.py build --m4-provider -o out/m4-client
python3 scripts/m4_tls_test.py out/m4-client/tls-client.com
```

This build routes streaming QJB SHA-256 through PSA and excludes the old
subset. Private primitives include SHA-512, HMAC and random bytes.
The client consumes a connecting TCP socket for one bounded exchange. It
requires explicit PEM roots, checks hostname and chain, sends SNI and requires
HTTP/1.1 ALPN. Only consume the response after successful TLS shutdown.
There is no system trust-store policy yet. The default test compares a fixed
HTTP reply byte for byte.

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
Registry access, native cache publication and a public fetch API remain open.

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
| SHA-512 and HMAC | Source config enables SHA512 and MD. No corresponding public Mbed TLS digest or HMAC symbols found in either archive | Keep SRI SHA-512 verification in the existing explicit acquisition tool for now |
| Randomness | getrandom, getentropy and arc4random_buf symbols on both targets | Check runtime error handling and platform support before binding TLS entropy |
| X.509 and TLS 1.2 | Source config enables certificate parsing, client and TLS 1.2. No public parse or handshake implementation found in the shipped libraries | No TLS backend admitted |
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
