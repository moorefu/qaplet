# M3 original npm inputs

`toolchains/npm-m3.lock.json` fixes the seven original Q28/B23 packages. Versions
are explicit choices within their original published dependency ranges, rather
than a claim about npm's default resolution. Development dependencies are recorded
in original manifests but are not installed or part of the runtime graph. The
originals declare no optional, peer or bundled runtime dependencies.

Use the physical main-workspace cache even from a linked worktree. Each report and
materialization output must be a new path. For example, from Ubuntu:

```sh
python3 scripts/npm_inputs.py fetch \
  --cache /mnt/d/Workspace/dairn/qaplet/.cache/npm-m3-02 \
  --report out/npm-fetch.json
python3 scripts/npm_inputs.py verify \
  --cache /mnt/d/Workspace/dairn/qaplet/.cache/npm-m3-02 \
  --report out/npm-verify.json
python3 scripts/npm_inputs.py materialize \
  --cache /mnt/d/Workspace/dairn/qaplet/.cache/npm-m3-02 \
  --output out/npm-application-inputs --report out/npm-materialize.json
python3 scripts/npm_inputs.py verify \
  --cache /mnt/d/Workspace/dairn/qaplet/.cache/npm-m3-02 \
  --materialized out/npm-application-inputs --report out/npm-replay.json
```

Only `fetch` permits networking, using exact official registry URLs without
redirects. It checks all existing files before contacting the registry and verifies
the complete staged closure before publishing missing originals. Corrupt existing
files are never repaired. Registry version metadata bytes are themselves pinned;
upstream metadata changes require an explicit reviewed lock update, even when the
tarball stays unchanged. `verify` and `materialize` perform no network operations.

Every tarball is checked against registry SHA-512 SRI and SHA-1, independently
recorded SHA-256 and size, its complete regular-file inventory, original manifest,
license bytes, and registry/manifest consistency. Dependency edges must be complete
and selected versions satisfy the original exact/caret ranges. A reviewed audit
lists every runtime JS file and static import/export reference, including original
Node builtins. These immutable source bytes have no executable dynamic dependency
loaders; Commander `lib/help.js` has three JSDoc `import()` type references. This is
an audit of these exact sources, not a general JavaScript dependency parser.

Archive input is bounded to 2 MiB compressed, 8 MiB expanded and 1,024 members;
registry records are bounded to 1 MiB. Traversal, Windows-special paths, duplicate
or case-colliding names, links, special and sparse files are rejected before
publication. Reports cannot overwrite originals; materializations cannot overlap
the cache, lock or report. Failure preserves original inputs. Files are written
into a temporary sibling, verified, and renamed to a new output directory.

Materialization produces unchanged real `node_modules` files, original licenses,
and `npm-inputs.json`, binding the graph and original hashes to the lock. The same
directory is suitable as input for later Qaplet Application and Node Oracle cases.
The optional `verify --materialized` checks the exact file contents and receipt.
It is intended for the unmodified input directory before adding application files.
No npm invocation, install hook, import rewrite, replacement package or substitute
bundle is used. Original published distribution files are retained byte for byte.

Run the public CLI contract tests with actual originals:

```sh
QAPLET_NPM_INPUT_CACHE=/mnt/d/Workspace/dairn/qaplet/.cache/npm-m3-02 \
  python3 -m unittest discover -s tests/contracts -p test_npm_inputs.py -v
```

Without the explicit cache, original-input cases report skipped. Set
`QAPLET_NPM_TEST_REPORT_DIR` to a fresh directory to retain subprocess commands,
stdout/stderr, reports and controlled negative input copies. The tests mutate
copies of original tarballs and metadata, never canonical inputs. Archive safety
cases use clearly marked controlled locks to reach extraction validation after
the changed archive's checksum check.

This tooling introduces no Qaplet Runtime resources or public SDK capabilities.
Its bounded archive processing and structured errors belong to the input CLI.
Reports retain `product_compatibility=not_run`: complete original input closure
does not prove Commander/Clack compatibility, Oracle execution, native-platform
support, or M3 completion.

## Commander file conversion

The repository includes a source application at
[`examples/commander-transform.mjs`](../../examples/commander-transform.mjs).
Materialize the pinned inputs offline, then place a copy of the application
beside the unchanged `node_modules` tree in its own directory.

```sh
python3 scripts/npm_inputs.py materialize --cache .cache/npm-m3-02-reacquired \
  --output out/commander/package-inputs --report out/commander/npm.json
mkdir out/commander/app
cp -R out/commander/package-inputs/node_modules out/commander/app/
cp examples/commander-transform.mjs out/commander/app/
cd out/commander/app
/path/to/qaplet.com run --compat=node commander-transform.mjs -- \
  --source input.txt --output uppercase.txt
```

Supply a UTF-8 input file at the requested path. The application reads it in
full, uppercases the text, and writes the requested destination. Long and short
options are equivalent. `--help` and `--version` exit with code 0, Commander
argument errors exit with code 1, and file errors report the error code,
operation, and requested operand on stderr and exit with code 2. Commander uses
`exitOverride()` so queued output drains during natural application completion.

The destination is opened after the input has been read. A read failure or stop
before the write leaves the destination untouched. Once a direct write begins,
the destination can be truncated or contain a prefix on failure or stop. Qaplet
owns the async file operations and retires them through its normal close path.

Run `python3 scripts/commander_acceptance.py --help` for the fixed Oracle and
Ubuntu SDK differential. Use `--file-error-fields` for a separate replay of the
original `fs/promises` rejection fields. `tests/native/sdk_node_commander.c` is a separate
package-external C consumer. Build it against the supplied `include/` and
`lib/libqaplet.a` on Ubuntu, then run `missing`, `budget`, `budget-fit`, and
`stop` from clean application directories with the original package input.
Redirect stderr to a regular file. `budget` and `stop` use a readable `input.txt`
larger than eight bytes. `budget-fit` uses `abcd123` followed by a newline.

The same C consumer accepts `stack-fit` and `stack-heap` with the
`tests/fixtures/node-commander/stack-budget.mjs` entry to exercise the engine heap
boundary separately from file conversion.
