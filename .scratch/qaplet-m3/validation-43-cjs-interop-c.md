# Issue 43 ordinary CJS resource and staged interop evidence

Ubuntu 22.04 WSL2 x86_64 and native Windows x86_64 each passed the original
`11-resources` and `14-staged-quota` package-external C cases. Both hosts measured
4 KiB pages and used the same Ubuntu-linked, audited APEs. The native workflow
routes these cases to all five catalog targets. Linux ARM64, macOS x64, and macOS
ARM64 are pending for this lane.

The sealed supplier comes from `93dc8bf145eae88d0050cd2349c64a35b6b2777d`.
The validation tooling uses the reviewed standalone input support from
`13567e93c260d9906c5280a3c46bc58c46b59c1c`. Ubuntu linked the two original
consumers outside the source checkout using the public SDK header, the sealed
static archives, and no symbol wrappers. For CJS, the consumer, temporary-file
helper, and entry fixture come from the sealed ZIP and match the recipe. For
interop, the published `tests/native/sdk_node_interop_quota.c` comes from the
reviewed source snapshot and is independently SHA-256 pinned.

| Original | SHA-256 |
| --- | --- |
| SDK recipe | `ad7a688f564edf2b1317067bf0abc2adef94dfe405e24b8ade52cbd09f803b5a` |
| SDK aggregate | `7cadd74b8db383a642de8de5d755e9208debd3d4ff9f635fdebcde26c768a4d5` |
| SDK ZIP | `d279dd0001957bf9125a9146ab39c47d4088c88fd8828de0921c1b1c331e0910` |
| CJS resource consumer APE | `962ac5b27cb68f5742e479758414257ef45cad7270ee824ac5b3f8d64b04774f` |
| Staged interop consumer APE | `66693f6772e810ed501cd9bbf59779361183f2467b02b85526de6dd347d2ba20` |
| Native originals and Ubuntu build evidence ZIP | `ababf6796a112d7b18ac7133bcfabbbf9767f559819314b8a2da25fcfc1db92e` |

The CJS exit code and exact completion marker follow the fixture's wrapper
assertions, file repair and retry, held-cache ownership checks, finite budgets
and latched termination, 1,024 finite-heap lifecycles, and worker release after
close. The original C consumer checks close, quiescence, and destroy. Its
working directory contains only the retained anchor after the test, confirming
fixture cleanup and preserving the directory through file-only transport.

The staged consumer confirmed `ERR_QAPLET_LIMIT` under the single-file,
total-source, and module-count limits. Each trial recorded two public
checkpoints with source at 674 bytes and module count changing from 32 to 33.
After the refusal the fixture rewrote `temporary.cjs` and `preserved.cjs` on disk.
Its subsequent require returned 9 from the rewritten temporary file and 1
from the already retained module. A fourth trial confirmed `SyntaxError` for a
missing named export, no graph body execution, and preserved CJS identity across
require and import. The public source count increased from 584 to 677 bytes
and modules from 29 to 32. All trials closed, quiesced and destroyed their
runtimes. The native captures retain the exact final fixture files.

The strict matrix reader reopened originals from a file-only ZIP and accepted
both cases on both executed targets. Rehashed same-length changes to the CJS
completion marker, a rejected source charge, and the rewritten CJS file were
rejected on each host while the other case still passed. The original ZIP, raw
reports, and negative selections are retained under
`F:/qaplet-m3-build-work-20261201/m3-cjs-interop-resource/`. The first offline
replay is retained there as well. It exposed a lookup above the explicitly
mapped archive root, which the reader now opens directly.

The dedicated controlled allocation, uncertain fclose, and root namespace
cases remain pending in this lane. The formal five-platform matrix and
endurance requirements of issue 43 remain in progress.
