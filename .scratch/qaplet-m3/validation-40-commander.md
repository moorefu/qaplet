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

The exploratory relink and C Host establish local behavior before the fixed
Ubuntu SDK supply. Fixed supply and exact package-external C consumption remain
pending. Other native targets, actual 64 KiB, endurance and formal M3 gates
retain their existing scope.
