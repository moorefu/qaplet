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

The authoritative comparison uses the original WSL2 producer receipts under
`out/batch2-wsl/results/linux-x64-final/` and the hosted receipts under
`out/batch2-hosted-run6/results/linux-x64/`. The report
`out/batch2-receipt-compare-source-mismatch.json` classifies all seven
contracts as `mismatch` with `difference_kind=true_input_mismatch`. The WSL
producer source commit is `a8964e999024827b8ac9ff4b73f7acfff0bd1576`, while
the hosted producer source commit is `4b203d7af4699331acbf25fb0c04b9b628156aca`.
Input and consumed artifact digests therefore cannot be claimed equal. The
contract status, workload and result cases agree, so this is recorded as an
input/lineage mismatch rather than a contract result failure. The intermediate
resealed comparison under `out/batch2-wsl-hosted-plan/` is retained for
diagnosis and is not used as the authoritative same-source proof.

## Follow-up

M3 public C lanes remain P2 and were not started. Oracle, legacy, C9, endurance
and soak lanes stay qualification-only until their contracts, target matrices
and receipts are registered.
