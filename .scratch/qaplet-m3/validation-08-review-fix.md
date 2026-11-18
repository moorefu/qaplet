# 08 independent-review fixes

2026-11-18. Fresh branch/worktree `codex/qaplet-m3-08-review-fix` started at integration `b658fbc99b2c377432bfc563097cb55eb1ddebc7`, then merged the complete, unaccepted candidate `04438ce2cdbad47f6ff1746447c9bf4bd1889ec8`. The original 08 branch/worktree was untouched. Both `review-08.md` and `validation-08.md` remain aggregate contexts. Ticket status remains `ready-for-agent` / `in_progress`, pending fresh independent review and root acceptance.

## Changes and observed red/green

The two Unicode legacy CLI catalog rows now exactly equal base `2f3aa6dcb85437e51e3ef543d0053d1022b14214`: supplementary-plane `😀` with embedded NUL and the application argument `参数 空格`. The current candidate catalog produced exit 1 from the supplied public `run-argv` case; the restored catalog passes both affected cases against the same e916 CLI. The non-ASCII audit of changed existing product/test files found only these two unrelated corrupted catalog rows. Their original inputs and expected outputs are restored, rather than changing the unchanged CLI fixture.

The private URL global snapshot loop is emitted from the existing generator `GLOBALS` list. The selected names, order and rendered JavaScript bytes are unchanged. The derived graph records the revised prelude/generator source digests. No parser/Oracle/engine pin or URL iterator behavior changed.

An additional real SDK guard check found Windows recipe ordering differed from the Ubuntu producer: all 457 path/hash/size rows matched by path, but the exact arrays differed. Base recipe declarations had the same native and portable order over the corresponding fixture groups; the new URL input range introduced mixed-case filenames. The two new dynamic recipe ranges now sort by case-sensitive relative path parts, preserving Ubuntu's existing tuple order. The production exact-array guard and all source/recipe enforcement remain unchanged. Final Windows and Linux checks execute `sdk.recipe() == producer["sdk_recipe"]["files"]` successfully for all 457 ordered rows. Linux also verifies native PosixPath ordering equals the new ordering.

## Frozen final supply

| Identity | Value |
| --- | --- |
| Product source | `95aca890ecea71c9477e86ca624a0cc311e494f4` |
| Authoritative SDK recipe | `bcc7be4a26a26cb023cc8615cd95e0446cd231de9bd4d00c92689be3ba731c27` |
| SDK content | `a73ba42baf2a4e0b3f5625e75484d93edb124e7908d7a5a4d69ba5c3eb9af8fa` |
| SDK ZIP | `35003bf8af0e7fe205b08fc4e26a2415a12de2d881a4808d34e4bf704fd3dc4a` |
| CLI | `f7f52542a3fa802a94e138e023ddd5c546070d95f8d6ec1358e7918396cd38c0` |
| Public header | `302170f3209548359913f2a292740b41bf256e3ccc5d9fac982e33af86b61aa0` |
| x86 SDK archive | `0b917b603e17b91a0e4a765c9fc89dcdda5987ac07111b387d972acf417749d5` |
| ARM64 SDK archive | `50a61afadbc7431e2980d3d2ca9abb8ac34e123c0b91c7644d765c6a041d6f48` |

The main Ubuntu entry supplied the immutable source into main `out/qaplet-m3/08-review-fix-sdk-final/`, using the established physical main `.cache`. Intermediate 8e source/recipe/supply remain separately recorded. The early `50d9504e…` value is explicitly a file-list-only digest, not an SDK recipe. Final source/recipe identities above come from the successful final producer.

The 304-item payload bridge verifies the CLI, M1/M2 APEs, public header, both static libraries and all supplied C fixtures are byte-identical to e916. Only the SDK derived-graph metadata, manifest and aggregate contract Host differ. The aggregate Host embeds its supplier-specific absolute `host-runtime.c` diagnostic path through the existing `__FILE__` macro; no byte identity or new execution of the prior aggregate Host is claimed.

## Actual validation and retained scope

Both affected final supplied public CLI cases pass on Windows and native Linux, with bounded waits, regular-file stdin/stdout/stderr and actual process reap. Linux uses the established explicit native APE loader. Each host's matching frozen-source package checks pass the ZIP, all 329 delivered members, 300 SDK components, manifest metadata and exact 457-row recipe guard. Final repository preflight passes. The earlier 8e native-filesystem full repository check passes and keeps its original source scope; the subsequent two-line ordering fix is covered by the final cross-platform exact guard and package checks.

Windows developer regeneration, embedded-header and retained-input closure checks pass. The extra Linux developer regeneration refuses the existing exact Acorn source pin: the fixed Windows Node embeds 6342 CRLF sequences, while its fixed Linux counterpart embeds the equivalent LF-only source. Both versions are original Node v24.21.0; the normalized parser hashes agree. This refusal is retained separately. Linux embedded-header/closure checks and the ordinary offline Ubuntu SDK supply pass; no pin was changed to conceal the developer-tool restriction.

Q5/Q47/Q53 remain the testing boundaries. The earlier e916 Path/URL, codec, public C ownership/GC, Process, CJS 1024-cycle and capability results keep their original source/recipe/consumer identities. The byte bridge supports retained unchanged-runtime scope, not relabelling those executions as final-source runs. No quota, ABI, engine, native ownership or lifecycle implementation changed. CLOSED, owner handoff, executor exit/join and native quiescence remain distinct; the held-executor WAIT_TIMEOUT/BUSY negative and retained ownership are preserved.

All raw results are under main `out/qaplet-m3/08-review-fix/`. The original catalog red, direct WSL `.com` route failure, Linux generation refusal, initial order-sensitive Windows SDK check and overstrong aggregate-Host identity assertion are retained. Preparatory 8e index material is explicitly superseded and was not dispatched. Own check/generation outputs have exact retained copies; one proven CRLF-only recipe-document preimage and normalization receipt remain retained. Frozen `.scratch` bodies and source-snapshot narratives are excluded from common review references.

The neutral final index is `out/qaplet-m3/08-review-fix/evidence-index.json`, SHA256 `c01cccbf073280abbca50b3f154d612217f2fcff4810ff750a64f6d1fd92a192`. Its read-only verification passes 11723 identity occurrences / 9275 unique files. It keeps 19 fresh reports, the previous 27 reports and their original scopes, and the five historical `/tmp` SDK mappings, each checked against its original e916 producer's 300 retained members. No new external SDK extraction context was created by the read-only package checks.

Fresh Standards/Spec packets and reviewers are root's next step. This implementer dispatched no self-review and makes no independent-review or ticket-acceptance claim. Unrun platforms, actual 64K and formal M3 gates remain unrun. No CI, push, PR or host-setting change was made.
