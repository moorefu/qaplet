# M4 client capability check

Local development only. No public API, ABI, dependency lock or automatic CI changes.

## Client

The private DNS work item uses the existing WorkPool. Its completion runs on the
runtime owner. The owner can now start the nonblocking TCP client from that result.
The client reuses the M2 descriptor ledger, cancellation and cleanup. The exercised
transport is IPv4 loopback only. The driver still owns socket readiness. Next,
integrate readiness with the Loop and lifetime accounting before exposing a JS API.
No remote TCP, TLS, HTTP or Fetch capability is implied.

Run `node examples/fetch-local.mjs PORT` against a loopback server returning
`{"message":"hello, Qaplet"}` at GET /hello. This is the reference client.
The current Qaplet CLI reports the missing Fetch binding. Keep npm acquisition
explicit and outside pack/compile.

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
