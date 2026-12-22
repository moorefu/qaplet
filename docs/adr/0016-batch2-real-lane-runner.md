# ADR 0016: Batch 2 real lane execution through the semantic runner

## Status

Accepted for Batch 2

## Decision

The contract catalog owns the mapping from a semantic `contract_id` to an
existing script and operation. `scripts/verification_runner.py` is the only
consumer entry point for migrated lanes. Its compatibility adapter may invoke
the existing script, but it does not select work from M0, M3 or `m3_ci.py`
stage fields.

Every receipt records the command, a digest of the selected inputs, producer
lineage, measured and expected target facts, workload and result status. A
passing receipt requires both a successful process exit and a passing raw
executor report. A preview receipt is `not_selected`, and the evidence gate
always rejects it for a required contract.

## Scope of this batch

The first adapters cover startup, SDK ABI, package-external SDK consumption,
resource-failure consumption, M2 process, M2 stdio and M2 socket wake. M3
public C lanes and historical Oracle, legacy, C9, endurance and soak lanes
remain in the migration checklist for later batches.

## Consequences

The ordinary semantic workflow now builds the shared M2 supplies once and
executes selected contracts through the runner. Missing supplies produce a
blocked receipt, which keeps the gate fail-closed instead of turning an
unavailable lane into a pass.
