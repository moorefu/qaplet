# 0020. Separate ARM64 page-size checks from platform qualification

**Proposed amendment to [ADR 0015](0015-ci-verification-scope.md).**
The current required build, full guest jobs and release gates remain in force.

## Context

[ADR 0003](0003-m0-ci-qemu-validation.md) and [ADR 0004](0004-v15-platform-baseline.md)
require us to measure native Linux ARM64 pages and boot a locked system kernel
for a missing page configuration. Today a 4 KiB native host triggers separate
Core, SDK and OS probe boots for 64 KiB. Nine more boots run the independent
qualification workloads. An additional page configuration duplicates most
of the ordinary platform work.

## Proposed change

Keep both measured page sizes and all five native platforms. Assign each
assertion by the behavior it can detect.

| Evidence owner | Required behavior |
| --- | --- |
| Linux x64 canonical | Platform-independent behavior with matching inputs, execution paths, expected results and negative outcomes |
| Native ARM64 | Architecture, ABI, pointer representation, platform-specific resource and process behavior |
| Other native targets | Existing target dependencies, OS branches, platform-specific negative outcomes and cleanup |
| A missing 64 KiB page configuration | Real loader and shell startup, engine startup and teardown, mapping, allocation, archive offsets and page-sensitive pipe behavior |

Continue requiring the single-process 1,000 lifecycle and 100 mixed cycles on
applicable native targets. Keep full SDK, signed Node comparisons and public C
consumers under their existing product contracts. The proposed default page
check would no longer repeat those entire catalogs or continuous workloads.
Keep the full guest implementation available for explicit deep regression
and every unresolved historical or release obligation. Do not concatenate
short runs or migrate a host-specific assertion to a different OS.

The native ARM64 startup receipt decides the missing page. A measured native
64 KiB machine still needs a 4 KiB supplement. Unknown measurements block.
There is no emulated replacement for a missing native platform.

## Regressions to preserve

- [Loader and packer](../../.scratch/qaplet-m0/arm64-64k-validation.md) —
  a 16 KiB loader layout exited 139, then the repacked APE failed LOAD
  congruence with exit 127. Keep both the explicit ARM loader and a fresh
  shell launch with the embedded loader. Keep producer LOAD alignment and
  protection audits on the actual fat APE and both CPU outputs.
- [QuickJS context creation](../../.scratch/qaplet-m0/arm64-64k-validation.md) —
  the high address bit was lost on both page sizes. Keep the pointer round
  trip and object lifetime assertions in native ARM64 startup. The real
  Guest Host and CLI must still create and destroy a working runtime.
- [Deep page probe](../../tests/native/pages64k.c) — preserve all twelve
  observations, including real allocation across 65,536, mapping refusals,
  permission transitions, thread join, file deletion, ZIP page and EOF
  boundaries. The measured misaligned fixed mapping can refuse with EPERM
  or EINVAL. An accepted mapping fails.
- [Pipe backpressure](../../.scratch/qaplet-m2/03-stdio-validation.md) —
  draining 4,096 bytes failed to free a 64 KiB slot. Check a full-page
  drain, partial write, byte preservation and closure.
- [Process partial write](../../.scratch/qaplet-m2/16-js-process-validation.md) —
  a one-page Linux pipe could accept the entire original 64 KiB request.
  Retain the 1 MiB request to a pipe sized to one measured page, the 4,096-byte
  reader, bounded accepted byte count, child exit and completion-first cleanup.
- [CLI signal controller](../../.scratch/qaplet-m2/25-actual64k-validation.md) —
  keep observed blocking on final output and help, real SIGINT and SIGTERM
  sender and target records, child outcome and cleanup. A successful wrapper
  alone cannot prove any of these results.

Keep the [historical race and watchdog checks](../../.scratch/qaplet-m2/ci-main-native-regressions.md)
with their full executable paths until equivalent native evidence exists.
An emulator timeout by itself does not establish a page-size dependency.

## Evidence and adoption

The first experiment used five product and probe programs in nine
commands. The explicit loader and shell facts supplement twelve observations
in the deep suite. The stdio and Host cases exercise distinct pipe contracts.
Both blocked CLI routes run with SIGINT and SIGTERM. This yields sixteen
scenarios, twenty observations when startup controls and both signals are
counted separately. Preserve every observation in the original evidence.

Bind the selected plan and the same Ubuntu source, commit, run, attempt,
recipe, input and original artifact digests. The compact profile needs only
the selected payload files. The full guest path retains the six original
supply archives. Boot once with the locked QEMU system, TCG, machine, CPU,
kernel, configuration and RAM root filesystem. Require Linux AArch64,
both page measurements of 65,536 and smaps reporting 64 KiB. Keep the booted
init digest, sealed journal, pre/post payload hashes, serial bytes, captured
streams, monotonic timings and shutdown result. Replay the original bytes
independently. No user-mode emulation or physical performance claim applies.

The opt-in `verify-page-delta` result is scoped to the experiment. It cannot
satisfy the existing qualification or release reader. Adoption needs acceptance
of this amendment, assertion-level comparison with the current full suite and
same-source execution evidence for the replacement owners. Preserve independent
original-archive readback across jobs. Apply plan selection, evidence checks and
release consumption together. Keep the full path if any required evidence is
missing, including continuous cycles or historical failures. Restore the full
selection and replay for the same candidate if a gap is discovered.

## Coverage required before adoption

The same-source comparison at 8cdd130a counted 450 checks across 12 boots.
Ten assertions directly depend on page size. Fourteen check the environment,
startup and recovery. The Integration boot retains all ten direct observations and
all fourteen environment observations. Eight image facts supplement the
original sixteen assertions. The Host, Hello, QuickJS, native I/O, waker,
stdio, process and terminal probes must each report ARM64 and 65,536 bytes.
The four blocked-pipe signal commands remain mandatory. With 17 commands
and 12 observations in the deep suite the boot records 28 observations.

Native ARM64 owns architecture and OS behavior. Keep the 17 architecture,
250 OS, 133 common, 21 application and two continuous workload checks under
their actual owners. In Qualification the native Linux x64 consumer compares
the original 19-byte redirected Readline input and Writable asynchronous
destroy trace against locked Node. Both permission fixtures run as UID 65534,
including the metadata case. Read back the input digests, actual streams,
exit codes and file bytes during qualification and release rehearsal.

If native ARM64 measures 64 KiB, replay the three native deep probe commands
with their original output and the 4 KiB kernel's startup and I/O evidence.
Both page sizes use the producer's portable ARM loader in the guest.
Adoption still needs approval and same-candidate hosted evidence. Retain
the independent full Guest execution and release reader until then.

Each Integration page run uses the native startup measurement to select only
the other kernel. The shared Guest Base has its own locked, reproducible
archive and kernel identities. The dynamic overlay carries the supervisor,
current executable bytes and commands. No compiled product or prior result
belongs in the base. Retain raw serial, journal, initramfs and the independent
readback. Use the full jobs until all adoption conditions above are met.
