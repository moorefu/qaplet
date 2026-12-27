# M4.5 B1 and B4 · npm failure diagnostics

Windows x64, 2026-12-19, local source trials only. The [runner](../../scripts/m45/diagnose/diagnose.py)
uses the [M4.4 scan](m44-matrix.md) and cached originals. No package edits, shims, installs,
builds or release qualification. Ubuntu replay is pending.

| Input | SHA-256 |
|---|---|
| eco8-matrix/compatibility.json | `71fa8eda59c2c6ec5e51121f8e2fc30f5c91ffa78077c6d9124e5a2fb5e0f49e` |
| eco8/qaplet-one.com | `1c99d06da2a2a51063c9d27a0eb0bae108a8905c56214356c248e186d8929fe1` |
| Node v24.21.0 win-x64 | `ba4e6d110e8c1592a1ecd390f6b05f3da124b13871a5be62b341a07a853c6c32` |

## Repeat offline

Run from the checkout root with Python, OpenSSL, the original host Node archive and
its extracted executable in the oracle cache. Keep the original JSON bytes on both hosts.
Each run needs a fresh output directory. The supplied CLI may be replaced to test a
candidate. Compare `cli` with `scan_cli` before attributing the frozen static findings to it.

Windows PowerShell

```powershell
$r = 'D:/Workspace/dairn/qaplet'
$d = "$r/out/m45/diag45"
python -B scripts/m45/diagnose/diagnose.py --cache "$r/.cache" --scan "$r/out/m44/eco8-matrix/compatibility.json" --tool "$r/out/m44/eco8/qaplet-one.com" --out "$d/win-01"
$env:TEMP = $d
$env:TMP = $d
python -B scripts/m45/diagnose/test_diagnose.py -v
```

Ubuntu with the same inputs mounted under /mnt/d

```sh
r=/mnt/d/Workspace/dairn/qaplet
d="$r/out/m45/diag45"
python3 -B scripts/m45/diagnose/diagnose.py --cache "$r/.cache" --scan "$r/out/m44/eco8-matrix/compatibility.json" --tool "$r/out/m44/eco8/qaplet-one.com" --out "$d/linux-01"
TMPDIR="$d" python3 -B scripts/m45/diagnose/test_diagnose.py -v
```

The runner verifies the scan digest, host Node bytes against the locked archive, package
integrity, project closures and original main probes. It reuses M4.3's 10 s child
limit, stripped environment and platform loader. Peers listen on IPv4 loopback.
Use only trusted inputs. This harness provides no network sandbox.

A failed Node control or collection error exits nonzero. Candidate failures remain in
`report.json` even on exit zero. Inspect `exit`, `passed`, `records`, `peer` and `unrun`
alongside per-process command JSON, stdout and stderr. A caught load error can exit
zero with all request cases unrun. Windows evidence is under `out/m45/diag45/r5`.
The four regression tests cover cycles, shortest paths, unknown provenance, incomplete
trials, rejected TLS requests reaching HTTP and required peer receipts.

## B1 · Evidence for the first failure

`projects.*.static` covers all nine locked projects. Breadth-first search starts at
`main.mjs` and follows resolved literal file edges, including conditional and dynamic
literal imports. Each gap and failed import carries one shortest path to its file,
with request, mode and importer line. The terminal site is recorded separately.
An empty path denotes the entry, null an unreachable file. Unresolved expressions,
unvisited files, native leads and unverified shapes stay separate. The frozen
`static_ranking` estimates reach across projects. It cannot predict execution.

`scan_results` retains the Windows scan observations. Only the four original failures
have fresh `replay` data. All four passed on Node and failed on eco8. For each failure,
a second process catches dynamic import of the unchanged probe. `provenance.status`
confirms only stack frames matched to installed files and lines in that closure.
`package_frames` follows stack order. `static.to_trace` is computed independently.
Without a package frame the site stays `unknown`, even if an isolated import failed.

| Project | Windows runtime evidence | Next check |
|---|---|---|
| Express 5.1.0 | `depd@2.0.0/index.js:268:34` calls `callSite.getFileName()` and reports “not a function”. The stack includes router/lib/layer.js. | Check structured call sites, then repeat listen and GET. |
| Undici 7.16.0 | `lib/core/util.js:15:53` reads `split` on undefined in `process.versions.node.split`. Stack includes dispatcher/client.js, bypassed by the shortest static route via index.js:13. | Resolve version semantics before retrying request and body read. |
| ws 8.18.3 | “HTTP upgrade unsupported”, one peer request, EOF before the close header. Package frame unknown. | Verify upgrade handoff, buffered bytes and close ownership. |
| Axios 1.13.2 | Original ESM probe reports UNSUPPORTED, dynamic trace has no frame. | Compare independent entrypoints below. |

The shortest Axios ESM lead is `main.mjs:2 → axios/index.js:1 → lib/axios.js:18 →
lib/adapters/adapters.js:2 → lib/adapters/http.js:8 → http2`. The separate `isolated`
probes reject both modes of bare `http2` and ESM `axios/lib/adapters/http.js` with
`ERR_QAPLET_UNSUPPORTED`. They cannot identify the first rejected ESM dependency.

## B4 · Axios 1.13.2

Each row runs in a fresh process with the same 23-package closure. The full clients
select `adapter: 'fetch'` at request time. The last row calls the published adapter
function directly. All six Node controls passed load and nine request checks each.

| Entry | eco8 observation |
|---|---|
| `import('axios')` | Load rejected without a package frame. |
| `require('axios')` | CommonJS request rejected at `dist/node/axios.cjs:10:22`, confirmed `require('http2')`. |
| `require('axios/dist/node/axios.cjs')` | Same confirmed frame and error. |
| `require('axios/dist/browser/axios.cjs')` | Exported browser bundle loads. Seven request checks pass. |
| File import of `dist/esm/axios.js` | Shipped ESM bundle loads by relative path, outside the exports map. Same seven passes. |
| `import('axios/unsafe/adapters/fetch.js')` | Exported through the unsafe wildcard. Six request checks pass. |

Both browser bundles and the standalone adapter passed GET, POST body echo,
request and response headers, HTTP 418 with `ERR_BAD_REQUEST` and retained body,
explicit-CA HTTPS and TLS rejection. The full bundles also returned a canceled
Axios error with `ERR_CANCELED` on in-flight abort. Choosing Fetch cannot skip a
failed top-level import. No HTTP/2 implementation was substituted.

| Case | Node | eco8 browser bundles | eco8 direct adapter |
|---|---|---|---|
| Peer closes without a response | ERR_NETWORK | ERR_HTTP_INVALID_RESPONSE | ERR_HTTP_INVALID_RESPONSE |
| 150 ms request timeout | ETIMEDOUT | ABORT_ERR | ABORT_ERR |
| AbortController after 150 ms | ERR_CANCELED | ERR_CANCELED | ABORT_ERR |

The delayed peer waits 800 ms. Both timed cases require a received request.
The timeout cause still contains the Axios timeout, and the direct abort cause
contains CanceledError. Check Fetch signal reason propagation. For disconnect,
`lib/adapters/fetch.js:248–257` maps selected TypeErrors to ERR_NETWORK.
The observed premature EOF takes the generic error path. These checks do not
measure precise cancellation latency, native retirement or concurrency.

The TLS peer uses disposable credentials from the existing TLS fixture.
Qaplet receives `fetchOptions.ca` per request and rejects an unrelated root.
The separate Node process selects the test CA with `tls.setDefaultCACertificates`
and rejects an IP that does not match the localhost certificate. These are
distinct negative controls. Neither accepts an HTTP request on the rejected
connection. No verification bypass or persistent trust change is used.

## M4.5 follow-up · `proxy-from-env` and Windows startup

The fixed `proxy-from-env@1.1.0` closure imports `require('url').parse` from
`index.js:3`. The M4.5 runtime previously registered `node:url` without that
export. The resulting error was a generic `TypeError: not a function` at
`index.js:25:53` in the source, QJB and APE forms. This is a shared
`node:url` compatibility gap, so the repair adds a bounded legacy decomposition
function and does not special-case the package.

The repair exports `parse` from `node:url` and the bare `url` alias, records the
surface in `compat/matrix.json`, refreshes the generated URL bundle and
capability declarations, and adds an assertion-only fixture for absolute and
relative URL fields. `parseQueryString` remains deliberately unsupported as an
object conversion option. The broader deprecated URL API remains outside this
change.

Local checks for this repair passed with `node --check src/node_url_bundle.js`,
the embedded-source and capability generators in `--check` mode, and the M4.5
packaged-identity contract. A rebuilt Qaplet artifact was not available on the
current Windows host, so the new runtime behavior remains pending product
execution evidence.

The requested 28-case replay was attempted with the original scan digest
`71fa8eda59c2c6ec5e51121f8e2fc30f5c91ffa78077c6d9124e5a2fb5e0f49e` and the
matching `eco8/qaplet-one.com` digest
`1c99d06da2a2a51063c9d27a0eb0bae108a8905c56214356c248e186d8929fe1`.
The runner accepted the identities, but all 28 candidate invocations timed out
without stdout or stderr on this Windows host. The result is retained at
`out/m45/sample-new-win/report.json` as `pass=0`, `gap=0`, `unknown=28`.
It is a platform or supplied-artifact startup failure until a compatible
Ubuntu build or verified Windows artifact can reproduce the cases.

The separate Windows pressure probe also remains unresolved. A direct replay
of `edges.mjs` with the recorded `dev8/qaplet-one.com` artifact timed out after
20 seconds without output, matching `out/m45/ar13-runtime.log`. Direct
`--version` invocation on the same artifact did not complete either. This
prevents a product attribution and keeps the failure in the runner/artifact
investigation queue rather than changing the network contract.

### Latest replay after the shared `node:url` repair

The same identity-locked Windows replay was run again after the source and
generated bundle update. The runner completed all 28 cases with `pass=24`,
`gap=4`, and `unknown=0`. The four remaining gaps are `proxy-from-env`,
`etag`, `http-errors`, and `iconv-lite`.

`proxy-from-env` still reports the old `TypeError: not a function` because the
replayed `qaplet-one.com` digest is the pre-repair artifact
`1c99d06da2a2a51063c9d27a0eb0bae108a8905c56214356c248e186d8929fe1`. The
source-level generated bundle now passes the six legacy parse assertions for
empty query, empty fragment, protocol-relative URLs, opaque schemes and empty
usernames under Node. This is bundle evidence, not QuickJS or product-artifact
evidence.

The latest raw report is
`D:/Workspace/dairn/qaplet/out/m45/sample-new-win-982/report.json`. It retains
the scan digest `71fa8eda59c2c6ec5e51121f8e2fc30f5c91ffa78077c6d9124e5a2fb5e0f49e`
and the CLI digest above. The current code applies the existing `path_bytes`
bound as one total budget to the complete `url.parse` input. ADR 0022 and the
boundary contract tests make this explicit without changing the existing
32 KiB boundary. A separate larger URL budget remains out of scope.

### Resource contract and rebuild gate

ADR 0022 now defines the effective `path_bytes` value as one total `url.parse`
input budget. The budget covers the normalized complete input and is checked
once. It is not reapplied independently to pathname, query, fragment or auth,
so the implementation keeps the existing 32 KiB boundary without multiplying
it across components.

The boundary fixture is registered as `m45-url-parse-budget` and the local
bundle contract now covers 0, 1, 32 KiB - 1, 32 KiB, 32 KiB + 1, and oversized
query, fragment and auth inputs. These are source/bundle checks only.

A strict rebuild of the current commit
`cc5ee5957959b2b5e8c63159ec55b6b6699efad8` was attempted with
`scripts/dev.py build-sdk` using the repository cache and a D-drive temporary
root. It stopped before any compiler command with the recorded reason
`Frozen builds and native checks require Ubuntu`. The raw report is
`out/m45-rebuild-cc5/workflow.json`. No old CLI, QJB or APE has been promoted
as evidence for this commit.

## Local HTTP response lifetime

A peer FIN after the request can mean cancellation or a reader waiting for
a delayed response. Like the locked Node runtime, HTTP servers default to
`server.httpAllowHalfOpen = false`. They close the write side on FIN. An
already submitted response end still flushes, and upgraded sockets retain
their own lifetime. Normal requests with the read side still open have no
additional response deadline. FIN is observed only when reading is enabled.

Set `server.httpAllowHalfOpen = true` to accept half-closed requests and
send delayed responses. The application must then end the response or
destroy the socket, including when the peer no longer needs the response.
Calling `server.close()` stops admission and waits for active peers.

The server fixture exercises an unanswered request on a reused socket,
fresh pool acquisition after cancellation, Fetch cancellation during a
backpressured reply and delayed replies with and without peer FIN.
