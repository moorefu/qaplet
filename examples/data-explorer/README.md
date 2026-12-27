# Qaplet Data Explorer

Browse UTF-8 JSON Lines on the local machine. Launch `explorer.com` in a writable private folder on Windows, or run `bash ./explorer.com` on Linux. The embedded edition contains the complete sample. The external edition runs with the matching `assets.qap` in the working directory. No Node.js, npm, compiler, Python or internet service is required.

## Work with rows

Use Filter to match a literal, case-insensitive substring of each JSON line, including property names. Each page contains up to ten matches. Previous and Next use byte positions. Cancel stops an active search at a reading boundary. Clear resets to the first page. Export page downloads the original matching lines with LF separators. Use Close to end the local session.

The first 16 keys on each page become columns. Display values use JavaScript JSON conversion. Integers beyond the safe range may round on screen, while export uses the unparsed lines. Each nonblank line must be a JSON object no longer than 8 KiB, including an optional trailing CR. Invalid UTF-8, overlong rows and malformed matching objects stop the page. A text search can pass over malformed objects that do not match the text. This viewer is not a schema validator.

The progress indicator tracks file position. Reader cache shows retained authenticated blocks, bounded to 512 KiB per reader. Verified counts bytes checked across reads, including repeated windows. These counters exclude the browser, operating system, JavaScript heap and application copies. A complete filter may read the entire payload, one bounded window at a time.

## Offline build

The app statically imports both `qaplet:desktop` and `qaplet:fs`. Use the matching Network + Installer builder as `qaplet` below, including for CLI and headless modes. When building the tool on Ubuntu from the repository root, select both profiles with `python3 scripts/qjb_preview.py build --m4-provider --installer --check-builtins -o out/data-explorer` and use the resulting `qaplet-one.com`.

On Linux substitute `bash ./qaplet-one.com` and keep the executable bit on the tool so it can invoke its own packaging commands. On Windows use `.\\qaplet-one.com`. Run in this directory with a trusted, private workspace. All outputs must be fresh. Keep input data outside `app/` and reserve `app/asset-index.mjs` for the builder.

```sh
qaplet --timeout-ms 180000 run --compat=node generate.mjs -- readings.jsonl 64
qaplet compile app --store readings.jsonl -o explorer.com
qaplet pack app --store readings.jsonl -o explorer.qjb
qaplet inspect explorer.qjb --assets --json
qaplet verify explorer.qjb --assets
qaplet run explorer.qjb -- --mode=cli --filter=Review
qaplet compile explorer.qjb -o external.com
```

The sample generator creates 524,288 synthetic weather readings totaling 64 MiB. For a quick test use 1 instead of 64. Supply another compatible JSONL file in place of readings.jsonl when building your own application. The generator needs the extended time budget for the 64 MiB sample. The application itself reads 64 KiB slices and checks 256 KiB blocks.

The pack command also creates `assets.qap`. In a **separate, empty** directory, you can reproduce that sidecar from the original bytes using `qaplet pack ../readings.jsonl --assets -o assets.qap`. Standalone `qaplet verify assets.qap --assets` checks layout and CRC and reports the measured SHA-256. Verification against the matching, independently trusted QJB checks the block index as well. Pair updates and rollbacks. Do not modify a mapped file in place or use a sidecar from a different build. Neither CRC nor an unsigned QJB authenticates a publisher.

## Launch modes

- Default Desktop uses a discovered compatible browser in an isolated profile. Installed browser and enterprise policies affect App Mode. Browser traffic outside the application is governed by that browser.
- `--mode=browser` requests a browser window. `--mode=headless` prints a single-use local URL. Treat this URL as private.
- `--mode=cli` reads one page and prints JSON. Optional `--start=1280` must select a line boundary and `--filter=review` filters matches. `--positional` selects explicit positional I/O instead of FILEMAP on Windows.
- The single-file build is limited to less than 2 GiB, and very large Windows executables are not qualified. External resources up to 8 GiB are subject to existing Runtime limits. Desktop and M7 are development candidates.

The acceptance driver `scripts/m7_explorer.py` belongs to the source checkout. It exercises both APE forms and QJB against the generated 64 MiB sample, including cancellation, late rows, a ten-line export and server shutdown.
