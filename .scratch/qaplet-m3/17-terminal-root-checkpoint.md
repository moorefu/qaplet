# 17 terminal timer roots and logical I/O checkpoint

Ticket 17 remains ready-for-agent and in progress. Root requested a safe yield for the ticket 13 review while ticket 18 holds the next SDK supply slot. The integration base is `586d27561f29ee1a7743960a36de345958a50712`. The previous combined checkpoint still identifies the supplier and the ordinary timer regressions.

## Observed before the repair

Ubuntu 22.04 WSL compiled the independently frozen public C source `42bd72a9115c6b03f15309d0733125933f6f75cd` against the sealed `03759ab7badd6b44ecc0ce71bd23bfb9f0777b83` SDK. The six Linux executions used the observed external Host image `d0d1027a462cf1126eff29024440451265eb396bda50e5ed6384d2168be937f6`. The x86_64 and aarch64 objects are retained separately. Execution was x86_64 only. The terminal wrapper exited 1 after recording the semantic failures. All 38 observed subprocesses were waited and reaped, including the six cases below. No compiler or runtime process is outstanding.

| Mode | PID | Result | Backing bytes after drive and before close |
| --- | ---: | --- | ---: |
| fired-exit | 838 | Fail | 3,145,728 instead of 0 |
| owned-exit | 839 | Fail | 5,242,880 instead of 2,097,152 |
| immediate-exit | 845 | Pass | 0 |
| active-stop | 846 | Fail | 3,145,728 instead of 0 |
| owned-stop | 852 | Fail | 5,242,880 instead of 2,097,152 |
| fired-close | 853 | Pass | 3,145,728 before close, then 0 after close |

Every mode observed the expected application guard, zero live timer records after the relevant delivery, actual zero engine and backing bytes after close, native quiescence, and a usable second Runtime. The close case records pre-close state and actual close retirement. It does not observe a JavaScript continuation after close. The four reds isolate 3 MiB of SDK-owned callback data, distinct from independently user-owned backing.

Raw evidence lives in the main workspace under `out/qaplet-m3/17-terminal-root-red-03759ab/`. The `report.json` SHA-256 is `5042119f1035d619768653c15e6be7d2b8cf4de6740b66384d4db54b9fddcad7`, `consumer-chains.json` is `b9b1726e5cdb5a9f08a723ecce30392c7aed136774a62a9f4c6d19f7b9b3efc9`, and `observed-before-execution.json` is `53b9ee7d46dc90f11cfb895d05b04d42ebbcbde74144613d3eac664ec7452d1f`. The existing inputs and driver are retained in `17-terminal-root-inputs-42bd72a`.

## Source pending execution

Product repair `e4f552e17a8cea1888301085986a7894f3f4d849` stores each callback and argument array on a native timer token with an explicit GC edge. The owner list can release those references at shutdown without cleanup JavaScript. It does not itself hold JS handles alive. Refresh keeps a stable token and obtains a fresh public timer record when required. The receiving call frame retains its callback data through return, and a fired Immediate releases the token payload before invoking the callback. Generated facade source and whitespace checks passed. The fix has not been compiled or exercised.

This checkpoint also adds sealed-package `io-small` and `io-roomy` source cases and the `host-io-phases.mjs` fixture. The cases exercise one actual 64 KiB logical write with a copied input, one public completion and an exact external stdout byte check. A nextTick and microtask in the completion checkpoint have to finish before delivery, and the newly scheduled immediate must precede the timeout even after the timeout has become eligible. The C observations check acceptance, completion and transferred bytes and verify close, real quiescence and the surviving borrowed stdout handle. These cases and their SDK consumer additions are uncompiled. Python syntax for the consumer passed.

## Resume

Recheck integration, coordinate the next supplier with root and merge any newly accepted integration before the final source freeze. Historical matching-source supply took 386 seconds, with a 6–8 minute estimate for a new build. Use the ticket's own Ubuntu entry point and its own `--repo` and output location, with process-local `core.autocrlf=input` as previously recorded. The cache stays at the main workspace `.cache/`. Rerun the frozen six-mode terminal test with a fresh manifest binding the same test bytes to the new supplier's header and both archives. Then run the matching-source ordinary CLI/Node matrix, capacities, and package consumer on Linux and Windows with the same supplied bytes. Confirm the new logical write modes before grading them.

Controlled GC cycles, named allocator NULL and sticky control/stop first-cause orders, the held worker through close/timeout/actual join, the remaining budget and type/shape cases, and matching-source accepted 06/16 and legacy check coverage are still pending. No source preparation is recorded as a green result. Keep the historical build and selected evidence as defined in the prior checkpoint. No worktree was removed.
