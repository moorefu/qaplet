# Ticket 04: builtin discovery and capability queries

The implemented ticket slice is complete at product input
`cf117635f4593286adcb07fb2e2bc95c28d89283`. It includes the independently reviewed
physical-helper query fix and evidence-admission fix. Final evidence is under
the **main workspace** `out/qaplet-m3/`; `04-final-validation/receipts.json`
binds the report bytes. This is not completion of parent M3 or its later gates.

## Delivered behavior

`compat/matrix.json` is the checked capability source. Its closed schema and
semantic checks bind the Oracle/engine identities, exact known versus provided
builtins, case sources, selectors and actual export kinds. Generated C data,
Node-mode declarations and CLI runtime version are checked before SDK recipe
evaluation and preflight. Controlled allocator/helper/system probes and absent
APIs cannot enter verified support; six public generator CLI contracts cover
the admission boundary. No current matrix entry is promoted to verified.

`qaplet capabilities --json` and independent `qaplet_get_capabilities` copy the
same static supply JSON without constructing a Runtime. Independent
`qaplet_get_instance_capabilities` copies actual mode, configured stdio, current
attachment/backend, retained operation/backend, helper retention and native
cleanup facts. Queries allocate nothing, run no JS or OS inspection, preserve
size/ABI/tail and bounded-buffer/diagnostic contracts, and work from foreign
threads, during a Host callback/drive and through CLOSED. Existing public
structures, enum values, old ABI and old run/eval semantics are unchanged.

Only a real partial `module`/`node:module` provider is registered: frozen
`builtinModules` and noncoercing `isBuiltin`. Aliases share one identity;
prefix-only names have no bare alias; roots/relative files are not intercepted.
Known unprovided modules reject before same-name npm fallback. Unimplemented
exports/methods remain absent, preserving natural SyntaxError/TypeError shapes.
No default Module constructor, future function, Proxy or Node/V8/addon identity
is fabricated. Static registration does not promise initialization or attachment.

`helper_retained` remains true through real physical exit/join, including after
logical completion, cancellation, release, detach, endpoint generation reuse
and CLOSED. `backend` describes a current mapping; `retained_backend` separately
describes old outstanding work. See [the review fix](04-query-retirement-validation.md).

## Frozen supplier and identities

Ubuntu alone built the SDK and artifacts. Windows consumed the identical bytes.
The immutable source, pre/post source inventories, full build commands, raw logs,
sealed component inventory and PE/ELF audits are in `04-sdk-cf11763/`.

| Input/output | SHA-256 |
| --- | --- |
| SDK recipe | `de942c1cad9d89ff991c8e8fb28bc2d0aa450638da343848ea5b21e46f7caad1` |
| SDK aggregate | `3b41cb85337b7b7d1a6b22d37572fb73022b28f886af7ebdf1aac7a672b36cbd` |
| Sealed SDK ZIP | `150a4f90390b41105f21508937e1cce1f3e2dcf0795325277165f4be560b4f29` |
| CLI | `66589ca45925c6bf095d68d55e63fa08128650947a0444a459aa9e281984cc8c` |
| Capability matrix | `3d4304dbc9358b5bbadec162833aa1952ea0d797df65810cd385b5b8e9ec6020` |

Reusable inputs and build caches remain in the main repository `.cache/`.
The umbrella input identity, actual compiler/toolchain/helpers, engine source,
source recipe and every delivered C/header/archive/type/fixture byte are bound
by the supplier/consumer reports. No npm tarball is executed by this ticket;
the same-name package is an owned local fallback-marker fixture. Actual npm
application gates retain their own tickets.

## Final executed checks

| Report under main `out/qaplet-m3/` | Observation |
| --- | --- |
| `04-sdk-cf11763/workflow.json`, `sdk-build.json` | PASS: immutable Ubuntu supply, source verification and sealed package/audited APEs. |
| `04-consumer-cf11763/report.json` | PASS, 19 cases: actual ZIP extracted to `/tmp/qaplet-sdk-consumer-tqpynvoi` outside source; supplied public C sources/header/archive compiled and audited there. Copied static/instance queries, ABI/tails/short/exact buffers/diagnostics, foreign/CLOSED/live-drive reads, mode isolation, public low module/native/engine limits, actual file attachment, real close/quiesce/destroy and fresh Runtime are exercised. |
| Same consumer, `04-controlled-allocation` | Separately labelled controlled allocator refusal: real explicit backing allocation, first memory cause survives catch/stop, queries allocate nothing, close/quiescence and fresh Runtime succeed. No allocation-count assertion. |
| Same consumer, `04-public-query-retirement` / `04-controlled-query-exit` | Public cancellation and separately labelled native TLS-exit gate both pass. Terminal result, release, detach, new endpoint generation and CLOSED/BUSY destroy retain actual helper ownership; gate release/physical join retires it. |
| `04-windows-cf11763/report.json` | PASS, 20 native Windows x64 cases on the same audited Ubuntu C/CLI bytes. Actual inherited synchronous regular files are supplied; the distinct synchronous Node-output-pipe case explicitly rejects. No Windows compilation. |
| `04-oracle-cf11763/common.json` | PASS: 2 matches on fixed original Node v24.21.0 Linux x64, original flags, unchanged raw file fixtures. |
| `04-oracle-windows-files-cf11763/common.json` | PASS: 2 matches on the fixed Windows Oracle and identical product bytes. A recorded launcher only supplies actual regular-file stdout/stderr and forwards their raw bytes; it never transforms fixture source. |
| Both Oracle directories, `difference.json` | Deliberate **mismatch**, retained nonzero: Node has a callable default Module; Qaplet's default export is absent and linking fails naturally. This never counts as supported default. |
| `04-static-os-cf11763/report.json` | PASS, 3 real POSIX cases: closed stdin still permits static querying; `/dev/full` output fails; actual SIGINT under undrained 4 KiB pipe backpressure terminates with shared flags restored. Ordinary backpressure itself has no invented completion deadline. |
| `04-final-validation/preflight-04-combined.json` | PASS; generated source/declarations/version consistency and explicit encoding checks. Six generator CLI contracts also pass. |

Case-source mapping: matrix `04-sdk-copy`/`04-budget` are observed by
`04-package-c`; `04-discovery` by public file CLI plus Oracle
`04-builtin-common`; `04-missing` by the package companion's explicit exception
class checks and the self-contained Oracle link-rejection case;
`04-rejection` by CLI rejection and same-name fallback marker cases. All exact
argv/cwd, stdout/stderr, timestamps, fixture hashes, acquisition receipt and
source/recipe/SDK/CLI/consumer identities are retained in those reports.

## Retained red attempts and limits

`04-red/` public-header compilation proves the baseline lacked the two APIs;
`04-red-ubuntu/` proves baseline CLI exit 2/discovery exit 1. The initial original
cosmocc compile invocation and restricted Windows baseline timeout are not
treated as product red evidence. The accepted original supplier remains intact.

`04-consumer-d5c41ef/` is a blocked snapshot-cache lookup; the explicit main-cache
retry retains two failing fixture assertions. Diagnostics corrected inconsistent
native sublimits and replaced an unobserved import allocation with an explicit
backing request. `04-oracle-eff0ff3/` retains a wrong-cache not_run; its cache
retry retains the single-file runner's missing companion fixture mistake.
The final Oracle suite uses a self-contained missing-export file, while packaged
tests separately assert its exception class. These originals are not relabelled.

`04-oracle-windows-d4d5fe0/` retains the direct synchronous-pipe mismatch, which
is the declared M3-03 refusal; file-profile matches do not promote those pipes.
`04-windows-d4d5fe0/` retains the C tmpfile-mode fixture failures. The portable
fixture overlay in `04-portable-diagnostics/` is diagnostic-only; the final sealed
cf11763 package reruns all corrected probes. Earlier no-signal undrained-output
timeout is a fixture expectation error, not a finite-cleanup product failure.

The immutable matrix conservatively records `not_run` execution rather than
promoting every future build/platform. Current executions above are independently
input-bound; rejection success proves refusal, not API support. Other native
hosts, Linux ARM64, actual ARM64 64K, five-platform gates, soak/long runs and final
strict M3 evidence remain not_run/partial under tickets 39/43–48. CJS/default
Module, future builtins and Node Stream/TTY objects remain their owner tickets.
No CI, push, PR, service deployment or release-readiness change was performed.
