# Fixed Node Oracle tooling

`scripts/node_oracle.py` is a test-only Python CLI. Node is not added to product
build recipes, SDK runtime dependencies, or application launch paths. The lock at
`toolchains/node-oracle.lock.json` fixes original Node v24.21.0 archives for the five
M3 native targets, SHA-256 values, the release signing primary fingerprint and
the `--require-module --no-addons --unhandled-rejections=throw` profile.

Acquisition is offline verification by default. Explicit `--fetch` obtains missing
originals from Node's release directory. Existing corrupt originals are refused;
downloads use distinct partial files and exclusive final publication. Failed or
interrupted partials remain separate from verified originals. Reusable inputs
belong in the main workspace `.cache/node-oracle/v24.21.0`; reports belong in new
`out/` paths.

```sh
python3 scripts/node_oracle.py acquire \
  --target linux-x64 --target linux-arm64 --target win-x64 \
  --target darwin-x64 --target darwin-arm64 \
  --cache /path/to/main-workspace/.cache/node-oracle/v24.21.0 \
  --fetch --report out/oracle-acquisition/report.json
```

The receipt records independently computed archive hashes and checksum/signature
sources. `signature.obtained` and `signature.verification` are separate facts.
Pass an explicit local Node release keyring with `--keyring FILE` to run `gpgv`;
verification additionally requires the primary fingerprint pinned in the lock.
Key retrieval and its source receipt are separate from signature verification.
An archive checksum pass without a keyring does not claim a verified signature.
Reports and raw logs refuse input collisions and original-report overwrites.

Run identical raw fixtures through the pinned Oracle and an explicit public CLI:

```sh
python3 scripts/node_oracle.py run \
  --suite tests/fixtures/node-oracle/bootstrap-suite.json \
  --cache /path/to/main-workspace/.cache/node-oracle/v24.21.0 \
  --target linux-x64 --acquisition-report out/oracle-acquisition/report.json \
  --product-command '["/path/to/qaplet", "run", "--compat=node", "{fixture}"]' \
  --product-inputs /path/to/independent-sdk-supply-report.json \
  --report out/oracle-bootstrap/report.json
```

`--product-command` is a JSON argv array, never shell text. `{fixture}` and `{cwd}`
select the unmodified fixture copy and isolated side directory. The report binds
the original suite/fixture, archive/executable, product launcher and separately
supplied product source/recipe/SDK/APE provenance document. The provenance
document remains available for the strict evidence reader; its inclusion is not
a claim that this tool verifies an SDK supply chain. Oracle host kernel, native
architecture, page size and flags are independent of product platform or 64K
evidence. A runtime probe checks actual version, synchronous require(ESM), and
conditional exports choosing `module-sync` ahead of default with `node-addons`
disabled. Ambient `NODE_OPTIONS`, `NODE_PATH`, `NODE_EXTRA_CA_CERTS` and
`NODE_ICU_DATA` are removed and their names recorded.

Select `tests/fixtures/node-oracle/interop-suite.json` as `--suite` for the
declared ESM and CommonJS interop cases. It lists each syntax, load order and
failure branch with its exact companion files. Run
`tests/fixtures/node-oracle/interop-nul-boundary-suite.json` separately. It compares
`observation.json` for the named slot whose key contains U+0000, the corresponding
property on the CommonJS default export, and the separate prefix export.
Qaplet uses the full property atom to register and populate the named slot.
The fixture's `known_difference` records the historical behavior. Earlier
Qaplet builds omitted the named slot and preserved both the default property
and the prefix export. The SDK quota cases use
`tests/native/sdk_node_interop_quota.c` with the supplied public header and
archives in a fresh writable directory. They exercise per-file and aggregate
source limits, module count, and retained source after a link failure.

`scripts/node_interop_acceptance.py` supports local development comparisons
with an unverified executable and a separate `--core-deadline` probe. Both
reports mark fixed Oracle eligibility as false.

The `tests/fixtures/node-oracle/child-process-suite.json` route identifies the
child-process Oracle template. Both the native matrix and the standalone
`node_child_process_acceptance.py` command resolve it into regular-file cases
with exact child, loader, and fixture arguments before invoking the Oracle. In
the native matrix, the child comes from the selected Ubuntu SDK ZIP. The
standalone `inherit-pipe` case runs separately with an actual inherited pipe.

The Buffer native Oracle suite links each method to the fixture that exercises
it. Numeric aliases link their function identity to the canonical method's
behavior coverage. The package-only `09-buffer-public-c` case runs `backing.mjs`
to check `Buffer.allocUnsafe` clearing and retains its separate product scope.

Each case has a unique simple `id`, `api`, `option`, `fixture` and `contract`.
The contract states expected `exit_code` and a comparison mode for each stream:
`empty`, byte-exact `raw`, parsed `json`, or explicitly `present` diagnostics.
Diagnostic presence does not prove error fields or compare complete engine error
messages. JSON errors retain every observed field and absence is significant.
`files` lists relative file effects to compare by bytes or absence; both sides'
raw files and logs remain available.

JSON `normalizations` select exact JSON pointers and either `cwd-root` (prefix
must match the measured side directory) or `pid` (must equal the actual child).
`ranges` select numeric fields and inclusive `min`/`max`; `allowed` selects
explicit value sets. `event_orders` states a complete allowed event set and
causal `before` pairs, allowing independent events to race. These rules never
delete unselected result/error/path fields. `known_difference` may document a
specific case/API/option/profile/platform difference but cannot turn mismatch
into pass or suppress other cases.

`not_run`, `run_failed`, and `mismatch` remain distinct case outcomes and all
return nonzero for the suite. Missing either endpoint cannot produce a match.
Each side preserves its outcome even when the other is missing. Subprocesses
use an identically empty retained regular file for stdin and default to pipes for
stdout and stderr. A case may explicitly select `"stdio":"regular-files"`;
both profiles capture outside the fixture cwd and record their actual profile.
This avoids
conflating Windows NUL or POSIX character-device behavior with file-entry
semantics; device/Console/TTY mapping remains separate actual OS coverage.
Subprocesses
have a finite deadline and combined stdout/stderr limit (defaults 30 seconds and
8 MiB). For regular files, temporary disk growth is a polling kill threshold,
with observed temporary sizes and overshoot recorded, rather than an OS disk
quota. After scoped process cleanup, only a combined budget-sized prefix is
copied in blocks of at most 64 KiB to the retained logs; discarded tails are
neither read in full nor hashed. `capture.truncated` identifies incomplete logs.
The limit does not change fixture-created file semantics.

Windows starts a new suspended process, assigns and verifies its membership in
an owned non-breakaway kill-on-close Job, then resumes it. Inability to establish
that fence rejects the execution before fixture instructions run. On Linux and
Darwin the session leader stays unreaped through the final group observation, so
the group ID cannot be recycled first. Linux reads live members through `/proc`.
Darwin retains native `ps` tables for the owned group. It omits the signal when
the tables show that the leader has exited and no live group members remain.
Unavailable or refused process observation is unknown:
the run fails with `descendant_observation_unavailable`, and cleanup `complete`
remains null if no reliable post-termination observation is available. Sending
SIGKILL alone does not establish group retirement. Escaped POSIX sessions and reaping adopted descendants are outside that
group's cleanup claim. Both fences retire inherited writers even after a normal
leader exit, waiting for that tree within the same deadline; descendants still
running at that deadline are a run failure. Final log paths are separate
from writable temporary captures and remain stable after return.

Supervisor timeout, output limit, spawn failure and retained output processes/pipes
are explicit failures; forced termination never proves product stop/close or
physical resource retirement. No new Runtime resource or budget is introduced
by this test harness.

The bootstrap assertions exercise existing pure ESM results, JavaScript error
shape and local causal order through exit status before Node console exists.
The uncaught-error case proves exit/diagnostic presence. Wider Node APIs, OS/TTY
resource behavior, SDK ownership and product budgets keep their own public
tests; this baseline does not claim those contracts.

Runner fault/comparator probes use `--controlled-probe` and are labeled
`controlled-runner-probe`. The retained comparator probes deliberately run the
fixed Oracle at both endpoints with distinct arguments. They prove the runner
rejects specific result/error-field/order/range/file differences and accepts
declared races; they do not prove Qaplet supports any Node API.

Linux controlled probes may supply `--controlled-proc-root DIRECTORY` to replace
only the process-observation filesystem. The receipt labels that substitution;
it requires `--controlled-probe`. Missing observation
and an actual refused stat read exercise a real supervised child without changing
host `/proc`. These are tool fault probes, not executions on a product platform
without `/proc`.

```sh
QAPLET_NODE_ORACLE_CACHE=/path/to/main/.cache/node-oracle/v24.21.0 \
QAPLET_NODE_ORACLE_EVIDENCE_ROOT=/path/to/new/out/oracle-probes \
python3 -B -m unittest discover -s tests/contracts -p test_node_oracle.py -v
```

Without the explicit acquired cache, only the real-Oracle comparator test is
skipped; missing-input, failed-spawn, timeout, output-budget and immutable-input
contracts still run. A skip is never a compatibility result. The optional
evidence root preserves each controlled case's commands, raw logs, copied
fixture, files and observations for inspection.
