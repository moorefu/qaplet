# M3-40 Commander file CLI validation

The application loads pinned Commander 15.0.0 as a real ESM file from the
original offline `node_modules` closure. `Command.exitOverride()` lets the
application use `process.exitCode` and drain pending output as it finishes.
Commander constructs `CommanderError` even on help/version, so Node mode now
exposes `Error.captureStackTrace` with function-identity frame selection and the
QuickJS stack format. The new method is installed only in Node mode. Captured
strings and temporary formatting use the existing engine heap budget.

## Exploratory validation

The Windows fixed Node v24.21.0 test for `Error.captureStackTrace` passed before
the change. The supplied `ef332b1` baseline exited 1 at the missing method, as
recorded in `out/qaplet-m3/40-commander/stack-red-win/report.json`. The
Ubuntu exploratory relink matched after adding the intrinsic. Its Windows report
is `stack-overlay-win/report.json` in the same evidence directory.

The relink uses the prior `ef332b1` SDK archive plus rebuilt QuickJS and Runtime
objects. The source commit, tree, license and upstream bytes of QuickJS match
the existing Bellard selection. The new ordered patchset starts `62f4c6c1f7b43b86`.
The verification and independent source receipts are `quickjs-candidate-v2.json`
and `input-lock-resolve-v2.json`. The Ubuntu exploratory CLI SHA-256 is
`d0fa3f895c4478ce68647213f163ccdafcca0a2208a5a9fd23c133f3d1a45dfd`.

The exploratory original-package differential matched 12 cases each on Linux
and Windows x64. The reports retain commands, the signed Oracle identity,
the npm materialization receipt, raw stdout/stderr and retained file bytes.
An early Windows run used a path beneath a regular file and observed `ENOENT`
on the Oracle and `ENOTDIR` on Qaplet. Qaplet also reported a Windows rooted
path without a drive prefix. That mismatch is retained at
`overlay-win-v2/report.json`. The final example reports the operand from the
argument list and the actual system error code and syscall. The invalid
destination case uses an existing directory and verifies `EISDIR`.

The exploratory C Host ran the original application under missing input,
8-byte whole-file admission and SDK stop after a read was admitted. It verified
an absent destination, normal exit code 2 for handled errors, preserved core
stop on cancellation, quiescence, zero outstanding operation/byte/handle counts
and host survival. Linux and Windows consumed identical exploratory Host bytes
with SHA-256 `726d2ed622b8bbe83062f24c9ac341d5bc9db2d53a9d77c4ceca99b7aad00df9`.
Raw observations are in `host-overlay-linux/` and `host-overlay-win/`.

## Composed exploratory checks

The `2ebdb4f` SDK substrate includes the current readline, signals and execFile
candidate. The stack-capture method name, arity, static descriptor and
construction rejection agree with the pinned Node. On a target, Node exposes
an accessor and QuickJS eagerly defines non-enumerable writable data. The
initial descriptor observation also found that Node rejects a non-extensible
target with an existing stack. The red test preserves that observation, and
the corrected patch rejects the target before replacing the existing stack.
The Bellard original remains byte-identical and the corrected patchset starts
`b9157ad166409d89`.

The expanded stack fixture passes on both hosts in
`stack-extensibility-green-{linux,win}/report.json`. The public legacy CLI
checks confirm the intrinsic is absent from legacy `Error`. The composed
Commander application repeats all 12 cases with empty product `PATH` in
`composed-overlay-{linux,win}/report.json`. The updated C Host repeats missing,
file limit and stop in `host-overlay-v3-{linux,win}/report.json`.

Separate controlled resource runs in `host-stack-v3-{linux,win}/report.json`
retain captured stacks under an 8 MiB engine heap ceiling. The smaller workload
finishes normally. The larger workload enters `QAPLET_MEMORY_LIMIT` and a later
stop preserves the first cause. Both close and destroy with zero retained
engine bytes and native operations/handles.

## Fixed Ubuntu supply and two-host replay

Ubuntu built and sealed source `23fe2889f6ee42b1617dca7f9ad7b879b5c41562`
from a clean snapshot. The SDK recipe is
`10ec3f4d395048f6d85d8489551bb5216768782a069ae9a137011a10d4030682`
and SDK content is
`87dc84348848ba4139f21c7a4060622ae67cd54511ce340572f35382e0941efb`.
The unified input ID is
`3b637c113fd1ad2fb2ecef9ce6a45bdd30f9a8f1fdc7a0e290e47e52d3386f8c`.
The locked engine amendment appends the stack-capture patch after the exact
previous ordered manifest. Its source inventory changes only `quickjs.c` and
`quickjs.h`. The Bellard repository, Commit, Tree, original file inventory and
license agree with the prior engine selection.

Linux x64 and Windows x64 consumed the same `qaplet.com` and each matched all
12 Commander cases against the signed Node v24.21.0 Oracle. The cases cover
long and short options, Unicode names and text, help/version, unknown and
missing options, missing files and parent directories, a directory passed as an
output path, a read-only destination, and original package/builtin identity.
Actual pipes and regular files carry stdout and stderr. Both successful
conversions produced SHA-256
`a8e9a95cc3d5ccadae43511a8234ed74ac364b26bbc28164cb47fa4551ac6cbf`.
Linux reports `EACCES` and Windows reports `EPERM` on the read-only file, in
agreement with their respective Oracle. The reference bytes survive both
failures. The supervisor observed zero retained product processes before cleanup
in every application case.

The locked npm inputs were materialized offline separately on both hosts. Both
receipts bind npm lock
`9a2d9aafbafe4fdb814114ce7fbebcd8298da28f7c4e809b968ab24886acdb95`
and the original Commander 15.0.0 archive
`632c1e039b31e98fa79c4fae5b10a5ffbbf9df0f21c9ffb3d74e95734b30696f`.
The actual distribution is loaded from `node_modules`, including its original
`node:child_process` import. The product has an empty `PATH` in these cases and
reports the Qaplet/QuickJS identity. The Node interpreter is a separate Oracle
process. The fixed Node-mode stack fixture and public legacy-mode absence check
pass on both hosts.

Ubuntu extracted checksum-verified public headers and archives from the sealed
ZIP and compiled the independent C Host outside the source checkout. Both hosts
ran the identical C artifact for 3 ordinary cases and 2 controlled heap cases.
The ordinary cases prove missing-input and file-limit exit code 2, stop after
read admission, an absent destination, and physical retirement before destroy.
The controlled cases preserve the primary engine memory reason and retire the
engine heap and native resources. TypeScript 6.0.3 reports zero diagnostics for
the sealed stack declaration and a typed call-site fixture with both library-check
settings. A separate full SDK declaration check passes with `skipLibCheck` and
reports the existing `QapletBuffer` TS2430 when checking every library.

### Retained original receipts

The producer files below are under the Ubuntu build output
`C:/Users/moorefu/AppData/Local/Temp/qaplet-m3-validation-20261129/out/37-40-sdk-23fe288/`.

| Producer file | SHA-256 |
| --- | --- |
| `workflow.json` | `f5d3872e0dc42a85d98cac811295330f655b7a9c95933bd798787f53ee12b76f` |
| `sdk-build.json` | `f8e2ed4eb073bf97e4001d284dc468d848651cbe265c8925cd69fb9c52aab1fe` |
| `source-snapshot.json` | `a502e851a9a026518431949269366ce4b0dad5d21e3ed15136034c0e50287d8f` |
| `artifacts/qaplet.com` | `222f7f0b4bd663dd49f0ad2eda3628222ee713d46fc66becacfa20b0247145f5` |
| `artifacts/qaplet-sdk.zip` | `5884d73176589bb0d648f3b9b724b0840f376fb9b7fb842fcfcbee2a2f9a7345` |

The following paths are under the main workspace `out/qaplet-m3/40-commander/`.
Raw streams, Node identities, npm receipts, package data, case arguments and
cleanup observations are adjacent to the reports. Replay scripts are in
`commands/`.

| Consumer file | SHA-256 |
| --- | --- |
| `final-23fe288-linux/commander.json` | `f0441dfacb682d864033ab6200133c8e92ee758b364d21bb9a69c400112e486d` |
| `final-23fe288-win/commander.json` | `fa3a2b174aec241596c8d1245dce7dccd75c2d2f3a518f550a5a4a20cf23bbda` |
| `final-23fe288-linux/stack.json` | `c661125748e25842542bd35b0779f2d8ed10f4e6f89af73a9c233f670a3a7a36` |
| `final-23fe288-win/stack.json` | `0f1adfb3013fcdb449a498cebd751144307c2481d1a744b1d62d93b7001031fe` |
| `final-23fe288-linux/legacy/report.json` | `1e7ac23a0867c69f38869a92e5d171d928cf0459b32622969ccd08e7b60154cb` |
| `final-23fe288-win/legacy/report.json` | `84728b2f9c5fc1cbdc5277193446ba09c544c38a03f6e6718c312df16abccc9f` |
| `sealed-host-23fe288/sealed-inputs.json` | `40511f1c7dfc0ee86ea64e4e225a997da157ebb3ae6f521849c5cf99ee389a7a` |
| `sealed-host-23fe288/commander-host.com` | `27cd5289eb97591a0dc220a360a66d1a60f50b2f4750a058a9f9f02354b8dff9` |
| `final-23fe288-linux/host/report.json` | `04662d492f8fd3ccf219c490126225498c12363f84649527fa3d3e87a5f44cac` |
| `final-23fe288-win/host/report.json` | `c11e2a4029f258cc73bc7a5c5626d93959af1e4dbab6cb2a15482e58cd230347` |
| `final-23fe288-linux/heap/report.json` | `c6948bd73b33c4073ac4463e3ec50557681a642698dd766ae99ea90e278aabf7` |
| `final-23fe288-win/heap/report.json` | `586fbe45bc76f97614eedc7f0c8f8f737c4d271eac58ba4d4161e8248d146b85` |
| `final-23fe288-win/types.json` | `5bd7fb36c9f13f1d5f71912f57ee2a0b01b81ec88def4ffd75b7f72d23df90b3` |
| `types-23fe288/report.json` | `f2985e852d84aa4dabee13e472cc9412b68d1380b0ebdb90824ead3e5165dd15` |

## Review follow-up and two-host replay

Test source `c59daf6ef93dcba10a7539a34fb86d202134035c` uses the same SDK
producer `23fe288`. The retained path mapping binds the original C-drive
producer receipts and artifacts to their byte-identical D-drive copies.
Ubuntu compiled the revised C consumer from its Git blob against the public
headers and static archives extracted from the retained ZIP. The four
ordinary cases and two controlled heap cases use the same new Host binary on
both hosts. All 12 application cases also match on both hosts with the revised
runner and unchanged CLI bytes.

The older Host left stderr ignored. The new stderr assertions fail against
that Host for both the missing and file-limit cases. The revised consumer
opens the input to verify readability and that at least nine bytes are
available before the over-limit run. Public stderr proves the budget case
reported `ERR_QAPLET_LIMIT` for `input.txt` and the missing case reported
`ENOENT` with syscall `open` for `missing.txt`. The matching control reads
exactly eight bytes under the same limit, succeeds, and writes `ABCD123`
followed by a newline. Stop after read admission preserves the absent
destination. Each case retires the operation, engine and native resources.

The controlled heap fixture attempts to write `stack-caught.txt` in a
JavaScript catch block and `stack-completed.txt` on normal completion. The
smaller workload produces only the completion marker. The over-limit case
produces neither marker, preserves `QAPLET_MEMORY_LIMIT` through a later stop,
and retires all resources before destroy. The control uses the same SDK as the
ordinary C cases and has its own controlled evidence scope.

The same raw `fs/promises` fixture records the rejection class/name and the
presence and values of `code`, `errno`, `syscall`, `path` and `dest`. The cases
use a missing source and a nested path beneath a regular source file, then a
directory destination, a missing destination parent, and a read-only
destination. The permission evidence covers a denied write and verifies
unchanged destination bytes. Linux matches all five raw observations. In
Windows each side is checked against the exact operand and its measured case
directory. Node reports a drive-absolute path and Qaplet reports a rooted path
without the drive. The nested-file read also differs as Node `ENOENT/-4058`
and Qaplet `ENOTDIR/-4052`. Windows reports these as documented differences.
The raw report retains each original field and confirms `dest` is absent for
these single-path operations. The application keeps reporting the requested
operand in its own diagnostic.

The public CLI capability JSON, static C query, and C instance queries on both
hosts bind the same sealed capability matrix. The stack method has Node mode,
callable and TypeScript shape entries and is absent in the legacy runtime.

| Review evidence relative to `out/qaplet-m3/40-commander/` | SHA-256 |
| --- | --- |
| `../fixed-23fe288-retained/path-mapping.json` | `c4a65dc4d564f59c692fc3b7887bbd3c2f6b30d803cfb4c72205f966a4ee28bf` |
| `review-application-linux/report.json` | `98c1ef34fcd3bf838a6cd86b674cccee444d4013f644adcfb38f48b18612dad7` |
| `review-application-win/report.json` | `fe5a3f384c7a14171e02b5e4856bb3d37fe5528912b4efff61da35ad477185b2` |
| `fs-fields-exact-linux/report.json` | `14b6103b06ce85e737cd973466471f00aa9ec9395b4f2c081509d0498b5a0e88` |
| `fs-fields-exact-win/report.json` | `b07f89e4d4017f6703901031ef332041347b8b6810a08997ee664ec4a1238b3e` |
| `review-host-red-linux/report.json` | `ead841f86280d9c2ef7f2139ab294f44d530e9335ba88994fd37c4090502a61f` |
| `review-host-red-win/report.json` | `2e1e54e8511be65b8f2d7f45c423b58693a719e12aa947166c7677c56bd82384` |
| `review-sealed-host-c59daf6/sealed-inputs.json` | `e18e9c61dadbee36fe10818e6a1f660f7a357b6ed88d439e5cae2debc3545f4f` |
| `review-sealed-host-c59daf6/commander-host.com` | `89ec9b326d065c6b3f02e93950db444decbbc16fcf325abc20f5ae315c60575d` |
| `review-host-c59daf6-linux/report.json` | `7b84efcdbb36d50390f248f69a60de70a51bcd211fd4eb2e6922d284bc0ab799` |
| `review-host-c59daf6-win/report.json` | `175d6558e74f1d592c278e1233f40f8eae39027e30d108dafcec710ed0d61595` |
| `review-heap-c59daf6-linux/report.json` | `61ee3cfa4c500052ce33efe34c817f8f1c674b9d40fac65bdb32206e4851857e` |
| `review-heap-c59daf6-win/report.json` | `05c6c249b7e7d92f75f583320259fcc5097c6fa764e4ea0ade7132cbdddc2641` |
| `capabilities-23fe288-v2-posix/report.json` | `2b6651300eea8398b6210a99bcd6d7e2f2810a700ca9b6955ec6b16ba56920ca` |
| `capabilities-23fe288-v2-nt/report.json` | `00722897e404edf2bd3d689872b0ee71cad8799238134bd8d8e64bfab47e3aed` |

Other native targets, actual 64 KiB, endurance and formal M3 gates remain
pending.
