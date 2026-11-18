# Ticket 11: unknown process observation fix

This is aggregate local validation, awaiting independent re-review and root
acceptance. Ticket 11 stays `ready-for-agent` and `in_progress`; parent M3 and
unexecuted platforms are not complete. The isolated branch starts at clean
handoff `e798e28cf58e2b0e9fa8c65145cf9952e8e5d199`. The narrow fix is
`144c06a`; merge `6020188da5b07bb2f19643c195c0da6dbceb7a95` adds only current
integration `0a643c3` documentation, and is the frozen tool source used below.
The final handoff adds only this validation, ticket and review-context metadata.

All new raw paths below are relative to
`.cache/worktrees/qaplet-m3-11-proc-fix/` in the main checkout. Original supplier,
red/green/product receipts under main `out/qaplet-m3/` remain untouched.

## Fix and controlled red/green

POSIX completion distinguishes live counts, zero, and unknown observation.
Unknown after leader exit is `descendant_observation_unavailable`, a
`run_failed` side, never successful completion. Scoped SIGKILL is still sent
while the owned leader remains unreaped. Post-termination observation remains
separate: cleanup `complete` is null when that observation is unknown, false
for measured live members, true only for measured zero live members.
The pre-cleanup count also remains null when unknown. Directory enumeration
uses scandir so inspection errors cannot silently become an empty glob.

The public CLI's POSIX-only `--controlled-proc-root` is guarded by
`--controlled-probe` and labelled in its receipt. It substitutes only the
observation filesystem, never modifies host `/proc`, and makes no claim of an
actual product execution on Darwin or another host without `/proc`.

The regression launches a real Python leader and its delayed inherited writer
in the owned process group. Two controlled observation sources exercise missing
`self/stat` and an actual refused stat read (a directory at the expected stat
file). Each runs with both pipe and regular-file capture. The original 2-second
deadline would admit the child's 0.4-second write if completion were observable;
unknown observation instead explicitly fails and retires the owned group. It
does not kill that writer and sign success. The measured leader still exits 0.
Assertions preserve null cleanup facts, owned-group/escaped-session scope,
`product_cleanup_claimed=false`, <=1024 retained bytes, no late child output,
and stable retained bytes after another 0.5 seconds.

| Receipt | Actual result |
| --- | --- |
| `out/proc-observation-red/` | Four failures: old truthiness signed each side `executed`, reason null and unknown counts; raw reports/logs plus pre-fix runner/test copies retained |
| `out/proc-observation-green/` | Same four combinations pass after the minimal tri-state fix |
| `out/proc-fix-contracts-linux/evidence/observation-*/report.json` | All four re-executed at the frozen tool source; explicit failure and null cleanup completion |

Red and green commands ran on Ubuntu-22.04 from the dedicated worktree:

```sh
QAPLET_NODE_ORACLE_EVIDENCE_ROOT="$PWD/out/proc-observation-red/evidence" \
  python3 -B -m unittest discover -s tests/contracts -p test_node_oracle.py \
  -k unknown_owned_group -v
# Then the same command with proc-observation-green after implementation.
```

The unchanged positive within-deadline inherited-writer test passes on both
hosts for both stdio profiles and captures the complete child output. The
original owned Windows suspended/verified non-breakaway Job, exact-member
inspection, conhost completion wait and original tree deadline are unchanged.
No process-name exception, global kill or escaped-session cleanup claim was added.

## Product reuse audit and independent identities

`out/proc-fix-audit-win/receipt.json` audits **all 171** supplier recipe files,
including `scripts/sdk_cjs.py`: raw current checkout, retained supplier snapshot,
supplier commit blob, frozen tool commit blob and each recorded recipe hash
match. `scripts/node_oracle.py` is outside that recipe. No SDK/APE/product file
was rebuilt or relabelled. The source remains
`addd5d9ed320898322d825b16da2430fd2b4e7b3`, supplied at main
`out/qaplet-m3/11-review-sdk-addd5d9/`.

| Independent item | SHA256 |
| --- | --- |
| New `scripts/node_oracle.py` | `648d1a0b4714af3f5679a5b18262e068ae8ef35a4aeccc8bedda6ee4bc36b9d5` |
| Unchanged Windows supervisor | `a7b9c28822e99bf56a4ffdfd9b091277c11f550a90150ae74a29f3affe2667ec` |
| Original supplier receipt | `ca47b2280c79d96e6e55646f3b826ac9b1647caa1bb7db3f218319740e266461` |
| Original SDK recipe | `474b9ddddc46a79704a7aa1d303f0babf356869a2d41cada47a5a7ce49127c69` |
| Original SDK ZIP | `12d11019eebe702b214d45c7bc6aa2e9bb663c22ab3da0ea93f8228bdfa156fa` |
| Original static archive | `37f122302c3f1e4d4877e3e766242813e7b6cec968d295b52defa42429975d22` |
| Original supplied CLI | `b19da5454ad87257cf44428aceb5bfa621e62564a3b058d75f54a30ff9e11109` |
| Unchanged original five-case suite | `513921fccd28093a6490bc1154ede39040ea269906ebdec1f8185d384e88340b` |

Each new execution receipt binds tool commit/hash separately from the original
supplier identity. Each Oracle report retains the same raw fixture and companion
input identities. No product private fields, full error messages, allocation
counts or fail-at-N assertions were introduced; Q5/Q47/Q53 remain unchanged.

## Final executions

| New raw directory under this worktree's `out/` | Result |
| --- | --- |
| `proc-fix-contracts-linux/` | 17/17 pass, actual pinned Node comparator and controlled GPG rejection included |
| `proc-fix-contracts-win/` | 15 pass, 2 explicit skips: POSIX observation source and absent optional GPG tools; actual pinned Node comparator executed |
| `proc-fix-oracle-linux/cases/` | Five original CJS cases match pinned Node v24.21.0 and exact original supplied CLI; regular-file stdio |
| `proc-fix-oracle-win/cases/` | Same five cases and supplied CLI match actual Windows pinned Node; regular-file stdio |
| `proc-fix-supervisor-linux/cases/` | Owned-descendant timeout, bounded prefix/overshoot and unaffected 2 MB fixture file all pass; retained logs stable |
| `proc-fix-supervisor-win/cases/` | Same controlled Job/capture probes all pass on Windows; retained logs stable |

Driver `out/validate-proc-fix.py` preserves argv, host, environment selections,
stdout/stderr, tool inputs, original supplier and report hashes in each
`receipt.json`. Its modes `audit`, `contracts`, `oracle`, `supervisor` were run
with `C:/Python314/python.exe -B` on Windows and `python3 -B` via the installed
`C:/Program Files/WSL/wsl.exe -d Ubuntu-22.04 --cd WORKTREE` on Ubuntu. Windows
actual APE validation used the normal-user escalation context. The Oracle mode
uses original main `out/qaplet-m3/11-diff.py`; the supervisor mode uses original
`11-review-supervisor-probes.py`. Their full child commands and raw output are
retained. All reusable Node inputs and loader bytes come from physical main
`.cache/`; no compiler selection, cache layout or global configuration changed.

The unchanged supplier's 156 product regressions, four package-external C cases
on both hosts, root metadata evidence, and cleanup-incomplete close-negative
remain at their original source/report scopes in
[prior fix validation](validation-11-review-fixes.md). They were not repeated or
claimed as new-tool executions. Unknown native handles stay charged and destroy
BUSY in those historical negative receipts. This harness's cleanup facts concern
only its owned fence; they do not establish product physical cleanup.

No CI, push or PR. Native Darwin/ARM64/64K, Windows drive-root, broader platform
combinations and soak remain not_run here. The dedicated worktree and all new
`out/` evidence are retained for the root coordinator's re-review and cleanup;
original worktrees and supplier receipts were not mutated. Its `.git` pointer
is the verified relative `../../../.git/worktrees/qaplet-m3-11-proc-fix`.
