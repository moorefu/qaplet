# Ticket 07 tmpdir path-budget repair

This independent repair addresses the P2 Spec finding recorded by the root review: POSIX `os.tmpdir()` accepted a selected environment override beyond the configured `path_bytes` budget. Ticket07 remains `ready-for-agent` / `in_progress`; root review and parent acceptance are unchanged.

The own branch/worktree is `codex/qaplet-m3-07-tmpdir-fix` / main `.cache/worktrees/qaplet-m3-07-tmpdir-fix`. It starts from integration `bde57c4` and merges full07 `705fbed9b4a9a570e079517c729ded8da35516c6`. The only merge conflict preserved both sides' aggregate review-context entries. Parent spec/design bytes remain unchanged. Only the verified own `.git` pointer was rewritten to `../../../.git/worktrees/qaplet-m3-07-tmpdir-fix`; no backlink/config/global settings changed.

## Product and public seam

The single product change checks the selected native tmpdir override's UTF-8 byte length after its existing one-separator normalization, before constructing the returned JS path. Refusal is the ordinary recoverable `RangeError` / `ERR_QAPLET_LIMIT`. Env storage retains its separate 1MiB budget, and selection precedence, empty-value fallback and root behavior retain the fixed Node contract.

The task already authorized the TDD seams: public file CLI assertions and a sealed package-only public C host. The initial required-error assertion fails on the29a supplied APE (`07-tmpdir-red/`), then passes on frozen minimal source `b39f8753f981a433d4771c946942f8ffe4296ad8` (`07-tmpdir-green-b39f875/`). Expanded assertions also fail on prior29a and pass on b39; ordinary assertions pass on b39 and original Node separately (`07-tmpdir-expanded-b39f875/`). The initial red fixture is retained byte-for-byte in the b39 frozen supplier source even though the own working fixture was subsequently extended.

Final product/test freeze is `61897787661e3e92d0bedbcea1f581c9f83f302a`. The added budget cases cover each selected override, exact/one-byte-over ASCII and UTF-8 boundaries, normalized exact/over boundaries, unused oversized lower-priority values, empty higher-priority selection, unchanged env values after refusal and later reuse. Public C exercises both default32768 and configured512; the latter queries effective limits, verifies OPEN/no first cause after caught refusals, then explicitly stops and closes/quiesces/destroys. Default close and a subsequent fresh Runtime are also checked. No private fields, allocation counts/ordinals, fail-at-N or full error messages are asserted.

Ordinary tmpdir precedence/fallback and trailing-root assertions are a distinct unchanged fixture supplied to original Node v24.21.0 with the pinned three flags. Qaplet resource-limit cases are never counted as Oracle compatibility comparisons.

## Validation scope

Ubuntu immutable supply uses the main `scripts/dev.py --repo MAIN --source-ref FULL_SHA --output-dir NEW_MAIN_OUT --temp-root /tmp`; all reusable caches remain under main physical `.cache`. Final supply: main `out/qaplet-m3/07-tmpdir-sdk-6189778/`. The minimal supply remains in `07-tmpdir-sdk-b39f875/` with its original source/recipe/SDK identities. Pure final-source preflight is recorded separately; its computed unused default cache path is not a build/cache write.

Final platform receipts and neutral evidence index are added after actual execution. No CI, push, PR, shared worktree modification or cleanup of other work was performed. Unrelated original broad profile, native-warning, other component and platform receipts retain their29a scopes; they are not relabelled as executions of this source. Fresh axis delta reviews and integration acceptance belong to the parent.

## Preserved618 results before numeric integration

The618 supplier and matching frozen-source preflight passed. The corrected ordinary Oracle invocations matched22 cases on each actual host, in `07-tmpdir-oracle-{linux,windows}-6189778-final/report.json`. Earlier helper attempts remain unchanged: the first Linux attempt used the parent of the version-specific Oracle cache and reports `not_run`; the next Linux/Windows attempts omitted the CLI's explicit application-argument separator and retain the actual argv-case routing mismatch.

The618 public process consumers actually ran29 Linux /32 Windows cases. The new tmpdir default and configured512 JS assertions passed, as did the existing physical warning-copy retirement/BUSY negative. Each complete report intentionally remains `fail`: the lower C case then incorrectly asserted immediate STOPPED after `qaplet_request_stop`. The public API reports STOP_REQUESTED until owner execution. The test is corrected to assert request acceptance before its existing close/quiesce/destroy barrier. This fixture repair changes no product code; neither618 report is relabelled as a pass.

Accepted numeric10 integration will be merged before the actual final union supply. Its existing NaN sign/payload difference remains partial and separate from ordinary parity.
