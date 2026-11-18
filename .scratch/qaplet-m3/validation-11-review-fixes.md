# Ticket 11 independent-review fixes

Final frozen supplier source is `addd5d9ed320898322d825b16da2430fd2b4e7b3`.
The fix branch starts at the clean `a868889` handoff and merges latest integration
`dd9bff7e6f807eab2428cde46d5f328a21560d83` as `4d03f0a`; that merge changes only
five `.scratch` documents. Subsequent handoff changes are documentation only.
The identity check finds no supplier recipe-file mismatch in this worktree.
Independent re-review and root acceptance remain pending; this is local evidence,
not parent M3 completion or acceptance of the unstable ticket 05 integration.

All paths below are relative to the main checkout. Historical source3b supplies,
consumers and reports remain untouched and retain their original identities.

## Public red and green

| Finding | Red on the original source3b | Final evidence |
| --- | --- | --- |
| FIFO blocks before fstat | `out/qaplet-m3/11-review-red-cli-both/`: separately bounded entry and require both time out | `11-review-cli-addd5d9-linux/`: both reject without a writer; nonregular require preserves EISDIR |
| Dot-prefixed bare names load siblings | Same red CLI receipt observes a sibling side effect | Final CLI receipts on Linux and Windows reject `.hidden.cjs`/`...cjs` with unsupported code and no side effect, while `./.hidden.cjs` succeeds; Windows additionally exercises native `.\\.hidden.cjs` |
| First realpath ENOMEM is recoverable | `11-review-red-realpath/report.json`: new outside-source consumer compiled on Ubuntu against the old sealed archive fails its public memory-first-cause assertion | Final Linux/Windows consumer case `11-realpath-first-cause` passes: named realpath refusal is consumed, catching/reload cannot restore OPEN, later stop preserves MEMORY_LIMIT, close/quiesce/destroy and fresh Runtime succeed |
| Inherited writers mutate recorded logs | `11-review-supervisor-red-linux/summary.json` and `11-review-supervisor-red-win2/summary.json`: leader succeeds before a delayed writer changes stdout | `11-review-supervisor-final-{linux,win}/summary.json`: original .2s deadline yields timeout/run_failed, no late output, hashes remain stable after return |
| Oversized regular captures remain unbounded | Same red supervisor reports retain 2,000,000 bytes on Linux and 4,000,000 on Windows for a 1,024-byte budget | Final supervisor probes retain exactly 1,024 combined bytes, preserve output_limit/run_failed, and record temporary sizes, overshoot and truncation |

The CLI tests use actual files/FIFOs and supplied public executables. The named
realpath ENOMEM case is a separately labelled controlled allocation refusal at a
public C Host seam, not a real OS memory-pressure experiment or fail-at-N test.
Its original JS fixture bytes are unchanged. The supervisor programs and
comparator tests are controlled tool probes, not product API support evidence.

The source fixes are deliberately small: nonblocking open before descriptor
type checks; ENOMEM joins the existing permanent memory-latch branch; actual
relative prefixes replace the leading-dot heuristic. Known+uncertain shared
handle admission, root dirname, raw-source reservation, class finalizers and the
legacy ABI/frozen ESM path are unchanged. The optional duplicated-unwind smell
was not refactored: the existing explicit branches encode descriptor retirement
and reservation transfer, and the three fixes do not add a new ownership stage.
A broader cleanup refactor would require separate ownership validation.

## Supervisor ownership and capture scope

Windows reuses the existing service probe's Win64 Job/structure definitions.
It creates only the new child suspended, inherits only the explicit stdio handle
allow-list, assigns and verifies an owned non-breakaway kill-on-close Job, and
then resumes. Exact Job member IDs are inspected through verified waitable
handles. The runner's pre-existing Job is never assigned, modified or terminated;
there is no taskkill, process-name exemption or inferred-PID kill.

POSIX starts an owned session/process group. waitid/WNOWAIT keeps the leader
unreaped until group termination, preventing group-ID reuse before signalling.
Linux observes live group members separately from zombies. Neither adopted-child
reaping nor escaped POSIX sessions is claimed. Unsupported waitid/WNOWAIT contexts
reject before launch. The group fence is not a hostile-process sandbox.

Both profiles wait for the owned writers/processes within the original deadline
while enforcing output detection, then retire leftovers before final capture.
The public positive case with a writer finishing within its deadline succeeds
and includes its output. A short-lived actual Windows conhost exposed an early
implementation error: immediately classifying any surviving member as failure
caused false failures. Exact member/image receipts and the bounded tree wait
resolve that issue without a conhost exemption.

For regular files, temporary disk growth remains an explicitly reported polling
kill threshold, not an OS disk quota. It can overshoot the configured budget;
this runner does not claim a hard bound on arbitrary child disk writes. No
global RLIMIT_FSIZE was installed because it would change fixture-created file
semantics. The ordinary controlled file-effect case still writes its complete
2,000,000-byte file with a 1,024-byte capture budget.

After scoped cleanup, immutable final log paths receive only a combined
budget-sized prefix, in reads of at most 64 KiB. Temporary discarded tails are
not read in full or hashed and are removed. Pipe readers also write temporary
captures, keeping final logs stable if output-pipe cleanup fails. Overshoot,
truncation and supervisor cleanup facts are explicit; product_cleanup_claimed
always remains false. A capture-finalization failure is a separate run failure.

## Final immutable identities

| Item | SHA256 |
| --- | --- |
| Unified input | `f07f23c64bfcfb4a92722723e3e673213534a6fa81e690c401bd9fa10e0fd178` |
| SDK recipe | `474b9ddddc46a79704a7aa1d303f0babf356869a2d41cada47a5a7ce49127c69` |
| SDK ZIP | `12d11019eebe702b214d45c7bc6aa2e9bb663c22ab3da0ea93f8228bdfa156fa` |
| Static archive | `37f122302c3f1e4d4877e3e766242813e7b6cec968d295b52defa42429975d22` |
| CLI | `b19da5454ad87257cf44428aceb5bfa621e62564a3b058d75f54a30ff9e11109` |
| Outside-source ordinary C | `91bd3f8066bb427507fd5185f85be3dea2e1cc8d2a5fe93f79541d9c317b57e5` |
| Outside-source controlled calloc/realpath C | `91bb5f0d65e5a65b523360577b96cff58b1473e38a9471414beea5c00c39e82d` |
| Outside-source controlled fclose C | `883f9a45c3e4e1f4658e8de712c27cd87b99ca562f240392b5e34919e73f17e6` |

`out/qaplet-m3/11-review-identities-addd5d9.json` independently hashes the actual
files, checks every supplier recipe input against the handoff checkout, and
matches all three consumer artifacts to the Windows execution receipt. This is
an identity check, not an additional execution. Ubuntu alone builds SDKs and
consumers; Windows consumes those exact bytes in normal-user tool context.

## Actual final receipts

| Main `out/qaplet-m3/` path | Result |
| --- | --- |
| `11-review-sdk-addd5d9/{workflow,sdk-build,source-snapshot}.json` | PASS frozen Ubuntu supplier through MAIN/scripts/dev.py, --repo MAIN and full source-ref; main physical .cache; before/after source inventory |
| `11-review-consumer-addd5d9/report.json` | PASS four sealed-SDK outside-source C cases, ordinary/controlled labels separate |
| `11-review-consumer-addd5d9-win/report.json` | PASS same four cases and three Ubuntu-built artifacts on Windows |
| `11-review-cli-addd5d9-{linux,win}.log` and matching JSON/raw stream directories | PASS actual loader regressions; Windows FIFO is one explicit platform skip |
| `11-review-oracle-addd5d9-{linux,win}/{report,receipt}.json` | PASS five unchanged original CJS cases, fixed Node and identical supplied CLI, explicit regular-file stdio |
| `11-review-root-addd5d9/report.json` | PASS original root entry/dependency metadata on fixed Node and final CLI in owned controlled POSIX roots; product root contains no Node/npm |
| `11-review-all-addd5d9/{workflow,selected-sdk}.json` | PASS 156 final supplied engine/ABI/legacy ESM/loop/work/process/TTY-contract catalog cases |
| `11-review-oracle-contracts-linux-addd5d9.log` and matching evidence root | PASS all 16 public tool contracts, actual original Node comparator and GPG negative included |
| `11-review-oracle-contracts-win-addd5d9.log` and matching evidence root | 16 collected: 15 pass and one explicit optional GPG-tool skip; actual Node comparator executed |
| `11-review-supervisor-final-{linux,win}/summary.json` | PASS controlled timeout, bounded retained prefix, stable hashes and unaffected fixture file semantics |

The close-negative case remains intentionally cleanup-incomplete on both hosts:
unknown handles stay charged, CLOSED does not imply native quiescence, quiesce
reports its existing error/non-quiescent result and destroy stays BUSY. The
ordinary consumer also retains the executing-worker-at-close negative followed
by actual release/join/quiescence. No uncertainty is cleared to make tests pass.

The prior c7/169/dab suppliers retain their own source identities. Early Windows
comparator failures are preserved at `11-review-oracle-contracts-win*` paths
without the final addd suffix, including exact conhost member observations. An
early direct-pipe Windows CLI precheck failed with the already-declared
UNSUPPORTED; the corrected test uses declared actual file stdio. The first red
supervisor driver had relative-path setup failure at
`11-review-supervisor-red-win/`; the corrected absolute-path red is win2. An
invalid-ref invocation at `out/dev/333e44be423548a3b0853a382c27d708/` failed before
build and is not evidence for any product source. These are not relabelled as
final successes.

The test-only Windows/POSIX mechanisms follow primary documentation for
[Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects),
[process creation flags](https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags)
and [waitid/WNOWAIT](https://docs.python.org/3/library/os.html#os.waitid).
No CI, push, PR, dependency fetch, compiler switch, global configuration or cache
layout change occurred. macOS, native ARM64, actual 64K, Windows drive-root,
full native platform combinations and soak remain not_run here. Broader package
resolution, format decoding and CJS/ESM bridges remain tickets 12–15.
