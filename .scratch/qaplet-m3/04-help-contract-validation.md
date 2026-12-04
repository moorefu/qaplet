# Ticket 04: SDK help contract correction

The public CLI already advertises `qaplet capabilities --json` in
`src/cli.c`. The SDK consumer's exact `qaplet.help` expectation omitted that
line. Commit `e11c30917b32dacf716096727d2af27197a9690c` updates only the
expectation in `scripts/sdk.py`; product C sources and API behavior do not
change. The isolated branch starts at ticket 04 tip
`161686a71996c385d19a4f6f52ab8a514bff66a1`, contains the original product
`cf117635f4593286adcb07fb2e2bc95c28d89283`, and merges integration
`2afac0b63ff8aa564c06767930f9403c0b134dc7` in
`b8ee41cab861c7c16a40303ef038ff7607787de7` before the fix.

The existing public CLI contract is the red/green test at the approved
Q5/Q47/Q53 seam; no private implementation assertion or duplicate test was
added. Main-workspace `out/qaplet-m3/04-help-red-engine-posix-write/`
retains a fresh actual run of all 45 selected engine cases: only
`qaplet.help` fails, with exit 0 and exactly the additional capabilities
usage line. The original `04-engine-cf11763/` and `04-loop-cf11763/` failures
are also retained unchanged.

## Recipe and evidence boundaries

`scripts/sdk.py` is an existing SDK recipe input. Therefore this consumer
expectation correction changes the recipe and cannot reuse the old supplier
as current evidence. `04-help-old-supplier-refused/local-check.json` retains
the expected strict refusal: "Supplier recipe/source differs from current
checkout; no old SDK reuse". No recipe gate or supplier identity was relaxed.

The new Ubuntu-only immutable supplier is
`out/qaplet-m3/04-sdk-help-e11c309/`, built with the explicit source ref above,
main repository execution root, and main `.cache/`. Its producer and the
changed consumer have separate recorded identities. Original cf11763 package
consumption, Windows, Oracle and real-OS results remain evidence only for
their original inputs; they are not relabelled as this recipe's results.

## Validation

All paths below are relative to main-workspace `out/qaplet-m3/`.

| Report | Observation |
| --- | --- |
| `04-sdk-help-e11c309/{workflow,sdk-build}.json` | PASS: immutable Ubuntu build from clean `e11c309`, source inventory verified before and after. |
| `04-help-engine-e11c309/{workflow,local-check,selected-sdk}.json` | PASS: all 45 selected cases; `qaplet.help` passes; 1,000 lifecycle cycles; public C validation passes. |
| `04-help-loop-e11c309/{workflow,local-check,selected-sdk}.json` | PASS: all 68 selected cases; `qaplet.help` passes; 1,000 lifecycle cycles; public C validation passes. |
| `04-help-tests/preflight.json` | PASS: repository preflight including generated capability/declaration consistency. |
| `04-help-tests/local-check-tests.log` | 12 relevant tool tests: 11 pass; one pre-existing TTY-absence case skips because that catalog now exists. |

Both selected profiles use verified supply reuse, execute fresh commands and
retain actual raw logs. Their consumer commit is `e11c309`; their producer
commit is also `e11c309`, but the supplier report and each current consumer
contract are independently recorded rather than treating old runs as new.

| Identity | SHA-256 |
| --- | --- |
| Producer report `04-sdk-help-e11c309/sdk-build.json` | `68b14eac01d671caed5102dd4fa5f61c71e52c8fef52fc2229f4668a5567590e` |
| New SDK recipe | `341b214c5ae5884b98662054cf1f21b1a1043cacc9968c86682b264893b8239f` |
| New SDK aggregate | `ea8cb8c2de8ea4faacc5c22adb8bce6216ca94cac6f0cc73474722c2c1a0b1b4` |
| New sealed SDK ZIP | `012e503f7a27b6d388f71ea6977eee56c3871046582885d8d86a67cfdd7326d1` |
| CLI, byte-identical to original cf11763 CLI | `66589ca45925c6bf095d68d55e63fa08128650947a0444a459aa9e281984cc8c` |
| Engine consumer contract | `8e3e18a01799922e902e51ecd6e5017330efba7a3e5802a9550fca3fe3ed5010` |
| Loop consumer contract | `f2fe06ca20492358d7b3fef9651af80001a250d302b19762b7c10da74a77ed30` |

The broader ticket capability package/Windows/Oracle/real-OS revalidation
against this new supplier is tracked by the integration owner, independently
of these selected profile results. This document does not claim those reruns.

## Retained setup observations and limits

`04-help-red-engine/` and `04-help-red-engine-relative/` retain setup failures
before SDK execution: a Windows-created linked-worktree absolute `.git`
pointer was unreadable in Ubuntu; a Windows metadata write was denied. Only
the new worktree pointer was changed through Ubuntu to the existing relative
convention. Existing worktrees were untouched. The first build command was
rejected before creating output because the immutable build requires output
under its selected repository's `out/`; the retry explicitly selects the main
repository while preserving the fixed source ref.

This targeted correction does not complete parent M3, add platform coverage,
or satisfy the five-native/actual-64K/endurance/strict-final gates.
