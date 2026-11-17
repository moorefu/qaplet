# Ticket 04 query helper retirement review fix

The Standards and Spec P2 in `out/qaplet-m3/reviews/04-d5c41ef/` concern the
same boundary: a completed/cancelled request is not proof that its helper has
physically exited and been joined. The fix starts at accepted `eff0ff3` and
freezes the runtime/probe change as `0c1900e`.

Instance JSON now calls the fact `helper_retained`. It is derived from all
retained operations' join-backed ownership, independently of the pending
request, logical result, handoff, detach, and endpoint slot reuse. Each accepted
operation captures its immutable standard-stream and backend identity.
`attached`/`backend` describe the current live mapping; `retained_backend`
describes outstanding physical operations/helpers, including through CLOSED.
The existing operation POD's `helper_active` ABI/semantics are unchanged.
The pure query only reads budgeted records under the acceptance mutex: no
allocation, collection, JS, OS query, join or notification is added.

## Executed observations

Durable evidence is in the main workspace
`out/qaplet-m3/04-query-barrier-fix/`. Builds ran in Ubuntu-22.04 on the measured
x86_64 WSL Linux host; no Windows compilation, CI, push or PR was performed.

| Evidence | Result and scope |
| --- | --- |
| `red-eff0ff3-v2/report.json` | Both public cancellation and separately labelled controlled TLS-exit probes exit 1 against the original eff0ff3 supplied public header/archive. In each, public operation status retains its helper while instance JSON incorrectly reports `helper_active:false`. Every failed observation releases the gate and finishes native quiescence before releasing storage. |
| `targeted-0c1900e/report.json` | Frozen source extracted from Git; only `io.c` and `capabilities.c` recompiled using the supplier's exact compile arguments with source/output paths remapped. Those two paired-architecture objects replace corresponding members in a copied supplied archive. This is a targeted diagnostic overlay, **not** a complete SDK supply for the new commit. Source/SDK identities and commands are retained. |
| `green-0c1900e-v2/report.json` | Both package-only public-C probes exit 0 using that diagnostic archive and only its distributed public header. Public cancellation retains the unjoined helper. The independent pthread-create/TLS probe holds a real helper after successful physical I/O, then checks release, detach, same-slot/new-generation reattachment, CLOSED retention and BUSY destroy. It releases the gate, observes real quiescence/join and then verifies `helper_retained:false` and `retained_backend:none`. |
| `preflight.json` | Windows source preflight passes; explicit cache root is the main repository `.cache`. Python syntax compilation, capability-source contract test and `git diff --check` also pass. |

The first red attempt preserved a paired-archive fixture error (missing copied
`.aarch64` archive); v2 copies the complete distributed `lib/` directory and is
the authoritative semantic red. The first targeted green runner attempt used a
snapshot-relative helper cache and stopped before executing probes. Its
observations are retained; the runner now requires an explicit repository-root
`--cache-root`, and green v2 uses the existing root cache. No failed attempt is
counted as a semantic pass.

## Integration boundary

`scripts/sdk.py` ships the new standalone public consumer source.
`sdk_capabilities.py` compiles/runs its unwrapped and controlled variants
separately and labels helper-exit control independently of allocator faults.
Both variants use safe cleanup even on a failed assertion; HostNotify callbacks
are not used to block or enter SDK code. The controlled fixture tests a system
thread/TLS boundary, never private SDK state.

The main ticket implementer owns the final combined fixed-source SDK supply
and broad CLI/package/Oracle consumption. This targeted evidence does not
claim that final supply, ARM64 execution, Windows execution, or full-platform
acceptance. Parent spec and ticket acceptance status are unchanged by this fix.
