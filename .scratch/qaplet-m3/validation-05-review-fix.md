# 05 independent review fixes and scoped validation

This aggregate record covers the two findings in [review-05.md](review-05.md)
and the once-wrapper notification identity difference found during their probes.
Ticket status stays `ready-for-agent`; execution awaits independent re-review
and integration. The parent specification is unchanged. No Full, other native
platform, ARM64/64K, soak, CI, publication or release result is claimed.

## Source and ownership

The independent fix worktree is `.cache/worktrees/qaplet-m3-05-review-fix`, branch
`codex/qaplet-m3-05-review-fix`, created from the untouched original implementer
handoff `a1dab565341a346a4ce19997262c1d427d985a91`. Its common integration baseline
with `dd9bff7e6f807eab2428cde46d5f328a21560d83` is
`5dec743a8572da4ead79baa0bcf83afa592231a1`; the unmerged ticket handoff is not an
ancestor of that integration head. The final merge adds only four integration
documents. Review-context classifications were merged by a unique-path union,
rejecting any disagreeing duplicate classification.

- `4092b08e65f776843a78f7d0451523bd927e5d2f` reserves queued warning bytes in the
  shared operation-data ledger on admission. Queue ownership transfers into the
  existing owned IO buffer path without a second charge. Failed admission frees
  new storage and returns its reservation; active IO retains its bytes through
  the existing physical retirement/join barrier. Queued shutdown frees the
  actual payload before returning its data capacity. The queue does not consume
  extra execution slots. The known-plus-uncertain native handle check remains.
  The concrete `submit_warning` helper also resolves the optional duplicated
  initial/retry submission observation without changing their error policies.
- The same commit preserves Node's bounded remove-all traversal: removing the
  final listener leaves the detached traversal array intact, and growing a
  singleton creates a new array. Public retirement happens once per actual
  registration; no unbounded traversal or blanket counter reset was added.
- `49dbe2cbf7b539c7bbb4bb8ea50775deafa24109` orders queued payload free before
  data-reservation retirement and adds the measured three-listener Node case.
- `81682f83cee94edad2398c8bdbf3ce1981429363` merges latest integration documents
  before the next immutable supplier.
- `dbc761063f3eeca9eaca28a73b18805756e2a82c` matches Node's removal notification
  identity: singleton removal unwraps the once callback, while array removal
  reports the requested callback, including an actual once wrapper. It is the
  final supplied product source.

The separate 06 mutable-default work and future CJS constructor-value cache are
excluded. No 06 branch was merged. The original implementation worktree,
016/6d suppliers, old failures, root's retained 513/239-skip/648-file check, and
their receipts keep their original identities and scopes.

## Public red and green observations

All paths below are relative to the repository root unless called worktree-local.
The confirmed Q5/Q47/Q53 boundaries are the unchanged public file CLI, public
SDK-only C application, and pinned original Node Oracle. No private-field,
allocation-count, fail-at-N, or full-error-message assertion was added.

Worktree-local `out/red-data-final/` runs the new aggregate-warning fixture on
the original supplied Windows consumer with real regular-file stdio. Original
admission accepts all sixty warnings (the earlier independent raw probe writes
4320 bytes under the 4096 cap); the fresh fixture detects missing refusal and the
original consumer returns nonzero. The final fixture checks ordinary intrinsic
RangeError/code, rejection rollback, the public aggregate current/peak limit,
admitted callback behavior, and successful same-instance registration after real
drain. It does not prescribe which allocation or registration must fail.

`out/red-reentry-corrected/` records original Node exit 0 and original supplied
CLI exit 1 for the identical fixture covering nested removal, addition,
remove-plus-add, and no-argument discard. The preceding `out/red-reentry/` keeps
an incorrect extra once-notification expectation, rejected by Node itself; it is
not that original product counterexample. A follow-up raw identity probe
confirmed an adjacent real B12 difference, so this pass also fixes it.
`out/red-three/` preserves a suggested three-item
variant: original Node and the 4092 development product both throw TypeError with
`ERR_INVALID_ARG_TYPE`. The final raw fixture explicitly catches this measured
Node rejection, checks the remaining middle listener, then cleans up. There is
no extra fix that diverges from this pinned Node behavior.

`out/red-once-notifications/` records pinned original Node exit 0 and actual
sealed 816 supplier CLI exit 1 for the same expanded fixture. It obtains wrappers
only through public rawListeners and checks singleton/multiple-listener
removeListener by original/wrapper, removeAllListeners, once dispatch and the
two-once LIFO transition. It compares identity, callbacks and remaining listeners.

Worktree-local `out/events-dev-notifications-catalog/report.json` passes all 26
final Ubuntu development cases. Public C additionally verifies that all reentrant
removal records have retired, then retains two normal listeners for close.
The original low-native 32 KiB, single-operation refusal, same-stderr BUSY/drain,
stop, allocator first-cause, GC pressure and controlled TLS-exit cases pass.
The TLS probe observes CLOSED with retained operation/data/helper, zero-wait
quiesce timeout and destroy BUSY; only actual TLS exit/join permits quiescent
zero operation-data and destruction. Its controlled scope is retained.

Development tracers compile only on Ubuntu from the prior sealed SDK plus
changed units, remain labelled development, and are not final SDK suppliers.
Their source manifests and logs are under this worktree's `out/`. Earlier tracer
outputs remain intact, including a separate MODULE_RESOLVE setup attempt in
`out/data-green.*`; only the complete public catalog is counted as green.

## Frozen supplier and final consumers

The earlier `out/qaplet-m3/05-sdk-review-fix-4092b08/` supplier passes with its
original source identity. It does not include the follow-up free ordering or
later three-listener fixture and is not relabelled as the final supplier.
The superseded 816 supplier, package-only Ubuntu consumer (25 cases), Windows
consumer (26 cases), both 11-case Oracle common suites and observers also pass
within their recorded scope. The standalone once identity probe then fails on
that actual supplier. Its already-started engine replay correctly refuses the
new local recipe; the runner exits before loop/TTY. That recipe-mismatch attempt
is retained in worktree `out/final-engine/` and is not a product failure or final
regression success. Both old runners exited; no old process remains to cancel.

Final command (normal Ubuntu user, process-local Git EOL setting, no GIT_DIR):

```sh
env GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.autocrlf GIT_CONFIG_VALUE_0=input \
  python3 scripts/dev.py --repo /mnt/d/Workspace/dairn/qaplet build-sdk \
  --source-ref dbc761063f3eeca9eaca28a73b18805756e2a82c \
  --output-dir out/qaplet-m3/05-sdk-review-fix-dbc7610 --timeout 1800
```

This uses matching main scripts, a separate frozen source snapshot, and main
physical `.cache/` inputs/build caches. Other hosts consume identical bytes.
The supplier reports a clean frozen source; the current worktree product recipe
was independently compared with the supplier recipe before replay.

| Receipt under `out/qaplet-m3/` | Result |
| --- | --- |
| `05-sdk-review-fix-dbc7610/{workflow.json,sdk-build.json,source-snapshot.json}` | PASS, frozen dbc7610 |
| `05-consumer-review-fix-dbc7610/report.json` | PASS, 26 sealed-package Ubuntu cases |
| `05-windows-review-fix-dbc7610/report.json` | PASS, 27 cases on identical supplied bytes, including Native3 |
| `05-oracle-review-fix-dbc7610/common.json` and Windows counterpart | PASS, 12 unchanged raw original-Node matches each |
| Both final Oracle `differences.json` | Two exact declared unsupported mismatches each, retained as mismatch/nonzero |
| `05-observer-review-fix-dbc7610/report.json` and Windows counterpart | PASS, missing export SyntaxError/code absence |

Final recipe: `a31ecf82fa80847727e4cdad1c49637b8dc3ac53c1b4201d75fdf6e63741b600`.
SDK: `8b7315a2c78ca2240a579c7001c511ab56d667877380ad0a438d377a6f75ac53`.
Sealed ZIP: `3d029fd042e701aa1f8af8d0356c702dd2b9dce2b12a704126041bee86f5385c`.
CLI: `f391c16bd386de3737f57c35c0718623d43650ec48f2cf5c67a0bc2aae2d9c06`.

Ubuntu and Windows consumers verify SDK/archive/fixture/binary identities before
and after execution. The C application compiles outside both checkouts using
only the extracted public SDK header/archive and ordinary system headers. Native
Windows uses normal-user execution and actual regular-file stdio, without any
compilation. Both measured hosts are x86_64 with 4096-byte pages. The original
Node version/profile/acquisition evidence, unchanged fixtures, launcher and raw
stream logs remain bound in each Oracle report; warning wording is not compared.

The sequenced helpers and exact argv are retained in this worktree's
`out/{validate-dbc.py,validate-windows-dbc.py,final-dbc-validation,final-dbc-windows-validation}`.
The final matching-source development replays all pass:

| Worktree-local receipt | Actual result |
| --- | --- |
| `out/final-dbc-engine/local-check.json` | PASS, 45 runtime cases and public C compile |
| `out/final-dbc-loop/local-check.json` | PASS, 68 runtime cases and public C compile |
| `out/final-dbc-tty/local-check.json` | PASS, 37 runtime cases and public C compile |

These retain development-only scope and false evidence/cross/full/release flags.
The root's old full-check originals remain unchanged. Final preflight and patch
whitespace checks pass; source ancestry and unchanged parent specification are
rechecked mechanically.

`out/qaplet-m3/05-review-fix-dbc7610-receipts.json` binds the final supplier,
snapshot, recipe, SDK, ZIP, CLI, Ubuntu/Windows consumer binaries, Oracle reports,
observers and development replays by exact identities and verifies each expected
status. It also checks Windows binary identities before/after, two declared
unsupported Oracle mismatches, unique context classifications and aggregate
classification of this record. Own worktree and all outputs are retained for
root cleanup; ticket remains ready-for-agent and pending independent re-review
and integration. No CI, push or PR was run.

## Integration acceptance

After the handoff above, both fresh independent delta axes returned zero
findings; see [the aggregate review](review-05.md). A fresh merger accepted
`0204757e3fe3157f79525eb35a71d218f329b1a1` with no-fast-forward merge
`eec8b230d44fcf89425e60afb1374a322e251d89`. Ticket 05 is now completed within
its stated scope; its ready-for-agent triage label stays unchanged and 07 is
unblocked. The supplier remains dbc7610, with all 188 recipe files byte-equal
to the supplied recipe and immutable snapshot. Main's Ubuntu preflight and
raw/source/recipe identity receipt are under
`out/qaplet-m3/05-merge-dbc7610/{preflight.json,initial.json,final.json}`.
No new full regression result or 06/11 combined-provider result is issued;
parent/platform/64K/soak/release scope remains outstanding. Retained worktree
output mappings remain in `out/qaplet-m3/05-worktree-retention.json`, separately
from the old root check's `05-check-retention.json`.
