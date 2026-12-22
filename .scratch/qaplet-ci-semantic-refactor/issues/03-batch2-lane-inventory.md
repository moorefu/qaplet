# Batch 2 lane inventory and first runner adapters

Status: in_progress

## Scope

Inventory the real M0/M3 lanes and migrate the first producer-backed group to
`scripts/verification_runner.py`. Historical reports remain readable only at
the archive seam.

## Inventory result

- M3 workflow directly invokes 54 unique `m3_ci.py run --lane` lanes.
- `scripts/m3_ci.py` directly exposes 36 public C consumer builds.
- M0 directly invokes startup, SDK, packaging, resource-failure, M2 process,
  M2 stdio, M2 waker, guest and aggregation paths.
- No independent network lane was found in the M0/M3 workflow inventory. It is
  recorded as not implemented and cannot be represented by a passing receipt.
- The full old-to-new mapping is in
  `docs/plans/qaplet-ci-batch2-lane-migration-checklist.md`.

## First migration

The catalog now has compatibility adapters for `runtime.startup`,
`sdk.public_abi`, `packaging.sdk_external`, `runtime.resource_failure`,
`process.child_lifecycle`, `host.stdio_borrowing`, and `host.socket_wake`.
The semantic producer workflow builds the M2 supplies once. The runner records
the command, input digest, producer lineage, target facts and workload, then
converts the underlying report to a pass only when the command and report both
pass.

## WSL2 verification

The unique producer was built in WSL2 from the locked QuickJS, Cosmopolitan,
APE helper and startup-loader inputs. Core APE, loaders, SDK and all three M2
supplies passed their producer reports. The seven P1 contracts passed the
semantic evidence gate on `linux-x64`.

The lineage summary is retained under
`out/batch2-wsl/results/linux-x64-final/lineage-check.json`. It verifies the
source commit, producer manifest file and body digests, input digests, command
presence, target facts and workload for every receipt. Negative cases retained
`blocked`, `fail` and `not_selected` receipts for missing input, raw executor
failure and preview execution.

The input digest is canonicalized to producer-relative input identities so
`/mnt/d/...` and hosted checkout paths do not change it. Each receipt also
stores `artifact_lineage.consumed_inputs` with SDK/Core/M2 artifact digests and
the loader directory digest.

The hosted Ubuntu job is wired in `.github/workflows/ci.yml` with the same
seven-contract command and an independent gate. Run `51048408585` completed the
producer, all seven real contracts, hosted gate, lineage check and negative
checks. The downloaded evidence is retained under
`out/batch2-hosted-run6/`, including `results/linux-x64/`, `gate.json`,
`lineage.json` and `negative/summary.json`.

The latest authoritative comparison uses source commit
`6639fc8b6024dd7207f29d443bcd0ab9702b5feb`, the same fixed
`SOURCE_DATE_EPOCH`, WSL2 receipts under
`out/p15-wsl-epoch/results/linux-x64/` and hosted receipts under
`out/p15-hosted-epoch/batch2/results/linux-x64/`. The report
`out/p15-repro/wsl-vs-hosted-epoch.json` classifies all seven contracts as
`mismatch` with `difference_kind=build_non_reproducible`. Contract status,
source commit, workload, result cases and lineage checks agree. Producer and
consumed artifact digests still differ, so reproducible equality remains open
as a build-input and filesystem/toolchain-output finding rather than a contract
result failure.

## Follow-up

M3 public C lanes remain P2 and were not started. Oracle, legacy, C9, endurance
and soak lanes stay qualification-only until their contracts, target matrices
and receipts are registered.

## P1.5 failure inventory

The full qualification evidence bundle from run `51055925126` contains 41 gate
failures. The gate recorded every item as `required receipt missing` because the
merged consumer evidence was not visible at the gate's
`out/verification/results` path. The downloaded target reports show that this
is a mixed set, so it is tracked separately from the seven-contract hosted gate.

`out/p15-failure-inventory/failure-inventory.json` has one record per failure and
retains the gate status, observed report status, command, target facts, producer
lineage and next action. The current inventory has no unknown records.

| Classification | Count | Interpretation |
|---|---:|---|
| `workflow_orchestration_failure` | 29 | A pass receipt exists or the cancelled darwin-arm64 report was not available to the gate. |
| `not_implemented` | 5 | The contract report explicitly has no migrated executor. |
| `release_scope_failure` | 2 | Release-manifest validation is outside the current qualification executor set. |
| `platform_expected_failure` | 5 | Linux ARM64 native-loader identity differs from the sealed manifest. |

This inventory does not authorize P2. The workflow path issue and the native
loader difference remain open until a new producer and consumer run proves the
required scope and receipts independently.
