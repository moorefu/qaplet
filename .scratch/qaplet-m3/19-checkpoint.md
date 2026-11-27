# Ticket 19 safe checkpoint — callback fixes not yet supplied

Status remains ready-for-agent / in_progress. This is a deliberate safe yield to free a fresh review slot for root; ticket 19 is NOT complete or ready for acceptance. No CI/push/PR/settings changes or user permission flow. All live tools/processes started by this implementer have returned final exit codes.

## Workspace / source

- MAIN `D:/Workspace/dairn/qaplet`, integration `codex/qaplet-m3`, last merged MAIN `7462c13ad4fa2ffb3ae5a9c8d91942e6a17bab24` (merge reported already up to date).
- Own WT `MAIN/.cache/worktrees/qaplet-m3-19`, branch `codex/qaplet-m3-19`.
- Current PRODUCT source `eb04a536212057d44afa46a4440cf4c4ec780d0c`. It has only preflight PASS for the newest callback changes. DO NOT promote 044, 7599, 41c7 or e081 runs to eb04.
- Own `.git` is the portable relative pointer `gitdir: ../../../.git/worktrees/qaplet-m3-19`. Hidden Windows file required opening r+b, not CREATE_ALWAYS. No shared/global Git settings changed.
- Shared 512 KiB static capability display-cap prerequisite only was cherry-picked as `33336c1` from approved `64a039f`; no runtime limits widened.
- No subagents spawned. Skills implement-spec and tdd read; approved seams are parent Q5/Q47/Q53.
- Read docs/development, environment, issue tracker, triage, review, domain, GLOSSARY, ADR0005–0012, B03/B06/B07/B20–22, design/coverage and bounded prior exploration. Parent/spec/design/ADRs unchanged.

## Immutable engine input

See `.scratch/qaplet-m3/19-input-promotion.md`. New overlay0006 contains owner-only irreversible typed APPLICATION/CORE Runtime termination, independent of exception payload and Promise rejection, optional non-JS host core handler, call/class-call return and entry / interpreter unwind / job guards. No reset, no host libc exit/_Exit. Existing legacy behavior is opt-in unchanged (SDK handler installed only Node).

- Bellard commit remains `2833510432045f72915919cef680ba59e5153b16` / original tree.
- Patch `51ddcf6ac6ec771942ccefa86444cadcb3eaad1715152719b26600dbb7f0dc4b`.
- Patchset `cdf772a0183c312956028dc048c3e1e42de8c122c71058d53b3c1371d4518b8b`.
- Patched inventory `879b6abe07632ebcab7852981e3c713554bf3ed8a251af20ed4dbe2a88ecff4c`.
- Input id `806beec417cb4e5b1030304a38a029ce1b133a34eea55665c76fe534c0e5751b`.
- Canonical pinned, candidate `toolchains/m3-19-termination-candidate.lock.json` selected retained; old source lock byte copy under third_party/quickjs/history/source-before-m3-runtime-termination.lock.json.
- Full109 pristine then patched source rebuilt offline from original verified Git objects; new physical main cache ending `-cdf772a0183c3129/source`; old caches never modified.
- Controlled source exploration copy `.cache/quickjs/candidates/m3-19-propagation-1/source` has same final engine bytes; not canonical product grade.
- `out/qaplet-m3/19-input/engine-final/`: ASAN ordinary control, uncatchable red, durable18/18 short global-state cases (modules/TLA/static/dynamic import included) and core first-cause / no JS reentry / second Runtime. Frozen probe source is tests/native/engine_termination.c.

## Product implementation

- src/node_exit.js facade + generated node_process_source.h, installed by src/node_process.c. exitCode intrinsic setter uses captured Number.isSafeInteger, number/string conversion, Int32 readback, null/undefined clear, nonconfigurable accessor. Invalid setters preserve existing value. No-arg exit retains; explicit undefined/null clears. Type/Range + codes proven original Node.
- Successful exit emits synchronous exit once, then native exit_control commits node_exit_requested / app FINISHED / EXIT. Listener throw remains ordinary until successful emission; nested exit skips second emission. Caller can catch listener error and continue/re-exit.
- Existing Core first cause checked before and inside common Runtime publication mutex; application exit cannot override earlier stop. New QAPLET_APP_REASON_EXIT appended; public structure layout unchanged.
- SDK checkpoint/module/pump/CLI treat app terminal independently, no queued JS drain; CLI maps signed app code after close/quiesce and never masks native cleanup error.
- Most recent eb04: DO NOT clear root_settled during exit. Existing root history must survive a later callback. Native event/timer/work/js_async/js_io/Abort/warning exception capture skips application terminal rather than diagnosing the terminal NULL as ordinary JS. Warning early pump returns terminal checkpoint QOK; warning checkpoint stops; interval not rearmed after exit.
- Agent16 notified. It preserves root history, adds real entry_origin and only ESM eval Promise as entry_promise; CJS exports Promise does not become TLA/root. No engine changes in16. Merge later only from accepted integration, not unaccepted feature dependency. Resolve execution.c/exports overlaps carefully; add node_exit_requested guard to its tick stage.

## Actual evidence (MAIN/out/qaplet-m3)

1. `19-exit-exploration/index.json` remains original `05719a83ac03e0b9e022d75221800d218f6494f07355a2fa9845b3da1b163c19`; background only.
2. `19-input/`: source/patch reconstruction, selected refusal, engine red/green/ASAN. First module loader probe leaked compiled module ref; engine-18 raw abort retained, corrected JS_FreeValue per current QuickJS libc pattern. Initial patch-experiment failed before writing source; the first compile-green logs were superseded by a successful same-prefix rerun (retention gap; tool transcript only for that initial prototype failure). Never claim every exploratory command is sealed. Other explicitly separated failed/routing/prototype logs remain.
3. `19-controlled-sdk-e081081/`: exact e081 source producer PASS, recipe30eb49ba..., SDKdf3d73c7.... CLI21:20PASS/null46 vs Node0 red. C fixture wrong require(host:...) (unsupported accepted11); 2MiB factory heap insufficient. Failed raw consumer retained; not product acceptance.
4. `19-controlled-sdk-41c7ef6/`: producer PASS, recipe2102dea8..., SDK324a200f.... Corrected CLI24/24 Linux+normal-user Windows; C15/15 both (true mallocNULL -> sticky Memory11, heap cap separate, Stop23, held executor, second Runtime, no hooks on fatal/close). That C close case was OPEN, not PENDING; later fixtures add PENDING.
5. `19-controlled-c-linux-41c7ef6/consumer-chains.json`: actual source/header/archive -> actual x86+ARM .o -> single actual link -> repack -> run. Extra same-ABI adapter ONLY wraps external JS_Terminate with JS_Throw(NULL)+uncatchable, leaves same archive/layout and same public C assertions. Eight short async/executor/then/await/generator/module paths retain ~3MiB pure-JS global Uint8Array; public heap threshold fails. Windows `19-controlled-c-windows-41c7ef6/` same strong15 pass, raw weak C main statuses256. First reader wrongly expected1; old report retained, separate weak-sensitivity-reader.json reclassifies nonzero+actual storage assertion. No ordinary weak acceptance; weak processes reaped but no SDK cleanup success claimed.
6. `19-oracle-corrected-{linux,windows}/`: 24 same raw fixtures original Node24.21.0, archive member binding, three fixed flags, four cleared NODE_* variables with sentinels. `19-exit-argument-oracle`: noarg53, explicitundefined0, null0. `19-exit-getter-oracle`: cannot redefine exitCode. `19-large-code-oracle`: safe integer range. `19-safe-integer-red` and `19-safe-integer-preserve-red`: exact final boundary fixture old41c7 product1/Node0.
7. `19-ordinary-sdk-7599d70/`: ordinary producer PASS from exact7599, but still unsafe integer bug. Do not sign later source. `19-root-history-red/`: public-header-only external C on sealed7599, source/archive/header and actual objects/link retained, root_settled1 -> callback exit31 -> root_settled0, code0/appEXIT5/core0. Actual red and cleanup performed. No private fields.
8. `19-ordinary-sdk-044c40d/`: ordinary producer PASS, corrected safeInteger and preservation fixture. Actual session91171 exit0 reaped. DOES NOT contain eb04 callback fixes. No final current CLI/C/legacy suites run yet.
9. `19-m0-044c40d/report.json`: actual current engine M0 two fat probes built/audited and17 native Ubuntu cases PASS, session89783 exit0 reaped. ARM objects only, not ARM execution/64K. Same engine bytes as current; source scope044.
10. `19-check-044c40d-retained/`: completed full Ubuntu native-fs make check for044 source:527 tests,248 explicit skips, bootstrap PASS; session50287 exit0 reaped.25 files copied byte-for-byte from own WT/out/19-check-current-044c40d, retention-map recorded. Earlier MAIN output-dir refusal and wrong MAIN older-capabilities checker against WT preflight failures retained, are invocation errors. Use matching WT scripts/dev.py for check and WT/out then retain; ordinary SDK build still uses unmodified MAIN dev.py.
11. `19-warning-exit-red/`: authored wrong fixture used undeclared process.emitWarning, product TypeError vs Node54; not a product bug/proof. Correct `19-warning-callback-red/` uses accepted EventEmitter listener warning; old7599 product54 with stderr28, original Node54 stderr0. eb04 fix and committed warning-callback.cjs follow this actual red.

All live sessions have final actual tool results:91171/89783/50287/57577/95458/94788/27967 exit0; old failed consumer7256 exit1. No pending waits/children owned by agent. All actual product process cases have bounded waits/regular stdio; weak failures do not imply quiescence.

## Next work after root followup (do not ask user)

1. Re-read this file/skill context as needed, inspect clean branch and latest MAIN. Merge latest accepted integration before final freeze/handoff. Do not consume unaccepted13/16 alone. Root may use a fresh implementer if needed.
2. Current eb04 fixtures count26 CLI and20 C (19 normal modes + allocation). Four new post-root modes event/warning/timer/abort explicitly wait for root_settled1, post public qaplet:events, then drive until exit. Other C modes cover signed SDK -1, PENDING ESM close, CLOSED engine0 while held work running/data still charged, 0+5ms quiesce timeout/BUSY, actual release and input read after closure, subsequent real quiescence/destroy. NEW20 C NOT YET COMPILED/RUN. Watch post-root callback scheduling logic and special warning return carefully.
3. Freeze NEW current source and use unmodified MAIN `python3 scripts/dev.py --repo MAIN --source-ref FULL_SHA build-sdk --output-dir MAIN/out/qaplet-m3/19-ordinary-sdk-NEW --temp-root /tmp` under Ubuntu22.04, main physical caches. No edits to live supplied source. No current source/recipe grade from044.
4. External drivers under MAIN/out/qaplet-m3/19-drivers (all UTF8):
   - run_cli.py accepts supplier+output, normal user escalated Windows, WSL Linux; injects four sentinels. New environment.cjs explicitly asserts all four absent. Same fixed Node flags. Record actual hashes and case counts.
   - run_observed_consumer_with_weak.py accepts exits supplier output [--controlled]. Final pinned use no controlled flag for normal supplied SDK. It also emits explicitly controlled extra adapter chain and weak8 report. Keep weak additional engine header/object distinct from pure public C object. No SDK source/assertion/result mutations. Actual observer copies objects before TempDir exit. Current script was used with41c7 and is immutable; args generic.
   - run_windows_c_v2.py accepts supplier, Linux artifacts dir, new output; same ordinary strong20 plus weak8 if artifact exists. Raw negative C PE256 remains raw nonzero. Original run_windows_c.py was the wrong-reader version and must remain unchanged.
   - run235_files.py and run_profiles.py currently HARD-CODE044 supplier/out prefixes and have NOT RUN. Clone/adapt to NEW supplier in NEW driver files before running both OS. Profiles compare original45/68 catalog definitions only; no old grades reused. All regular stdio+bounded group wait/reap. Full235 has optional Windows symlink blocked scope unchanged.
   - run_observed_previous.py formats/files copied original12 observer, generic args, retains C compile/link/repack chains. Run accepted12 Node formats and26 files on new supplier; Windows supplied consumers via generic windows_supplied_c.py / windows_files_c.py with supplier and consumer report args. Keep original12 untouched.
   - run_files_public.py currently hardcoded044. Clone/adapt new; ordinary OS CLI plus explicitly product-only differences. Also run current node_format_acceptance.py default, preserve current12 typed format/URL/error behavior and actual Win5/-4048,32/-4082 JS normalization vs Native13. Do not fake unsupported symlink privilege.
5. Re-run required full local checks for NEW callback source using OWN `scripts/dev.py --repo OWN check --native-fs --output-dir OWN/out/NEW --temp-root /tmp`, then byte-retain logs under MAIN/out with explicit map. Previous527 belongs044.
6. Applicable new-input legacy SDK235 and registered engine45/loop68 Linux+Windows, plus current12/26 targeted cases, still pending. No arbitrary extra soak. M0 input changed source already tested044 engine; keep exact causal scope. Unrun native/ARM64/64K remain not_run; formal44–48 obligations not closed.
7. Finish immutable layered index: current raw leaves + sealed producer/old parent pointers; no recursive SDK/source/old packet copies. Verify input IDs, SDK recipe/ZIP/CLI/Host hashes, source/header/archive -> actual CPU .o -> single link/repack -> actual executions; ARM compiled only. Include failed/prototype routing, reader corrections, retention gap explicitly. Preserve original parent/ADRs bytes, use UTF8 read_bytes edits, no whole-tree restore/NUL heuristics.
8. Update ticket comments/implementation validation with exact source/finalHEAD and limits, but leave Status ready-for-agent/in_progress for root fresh full Standards/Spec packets/reviews and merger. No close/handoff claim until genuinely complete. No CI/push/PR/settings/other worktree cleanup or user approval questions.


## 2026-11-19 ordinary5da9 closed candidate

以上 eb04 next-work 为历史checkpoint，已由 accepted16 组合及405c八补丁/atomic首因镜像闭环取代。当前产品 source5da9ce3、latest integration c103 已合入401953c（仅三docs差异），全部供应/回归/M0实际reap，无live session。完整事实、旧负结果、物理责任、13实际链、stream与reader边界见19-validation.md。唯一当前证据入口 MAIN/out/qaplet-m3/19-final-evidence/index-v2.json SHA dcc3c0bf9a228860431fb4bd3fbdf8a4cdc76c4b81c67e7f9a3a61a18b1efef0。维持ready-for-agent/in_progress，交根fresh全双轴及merger；不自行验收。
