# Qaplet Data Explorer

Browse UTF-8 CSV and JSON Lines files locally without loading the entire dataset. Launch `explorer.com` in a writable private folder on Windows or run `bash ./explorer.com` on Linux. The embedded edition includes the complete sample. Keep `external.com` and its matching `assets.qap` in the working directory for the external edition. No Node.js, npm, compiler, Python or internet service is required.

## 快速使用

解压到私有、可写的目录。在 Windows 双击 `explorer.com`，Linux 在该目录运行 `bash ./explorer.com`。选择 **Open file** 打开自己的 CSV 或 JSONL。浏览器只分块读取选中的本地文件，应用不会上传数据。**Original** 返回启动时的数据集。也可运行 `bash ./explorer.com --file=stations.csv` 让 Runtime 直接分块读取示例文件。Windows PowerShell 使用 `.\explorer.com --file=stations.csv`。

点击行查看全部字段，**Next** 和 **Previous** 翻页。输入文字后按回车筛选，**Cancel** 取消扫描，**Clear** 回到第一页。**Export page** 只导出当前页，最多十条 JSONL。**Close** 退出应用。

文件必须是 UTF-8。CSV 用逗号分隔，第一行是非空且唯一的列名。JSONL 每个非空行是一个对象。每条记录最多 8 KiB。出现错误时按提示检查文件的字节位置。读取期间不要修改文件。外包版本必须同时更新或回退程序和 `assets.qap`。外包资源上限与单文件应用不同，Windows 超大单文件应用仍待验证。

## Choose the data source

- Select **Open file** for a browser-local slice reader. The file stays in the browser. **Original** returns to the startup dataset.
- Use `explorer.com --file=stations.csv` for the runtime’s local file reader. Only the command line accepts paths. Keep the file unchanged until closing. A shortened file can interrupt reads, and edits of the same size may go undetected.
- Without `--file`, read packaged blocks through `qaplet:fs.openResource`. CSV paths use the CSV parser. Use `--format=csv` for packaged CSV or to override the path extension. Otherwise the runtime assumes JSONL. Only packaged data has a block index.

## Work with rows

Select a row to see all its fields. The table shows the first 16 keys per page. **Filter** matches a case-insensitive literal substring in CSV values or raw JSON lines, including JSON property names. A page contains up to ten matches. **Previous** and **Next** use byte positions. **Cancel** stops an active search at a reading boundary. **Clear** resets to the first page. Refreshing a server-backed table restores the current query and its page offsets when the browser retains its history state. **Close** ends the local session.

**Export page** saves JSON Lines for the current page. CSV values remain strings. A whitespace-only record is data in a single-column CSV and a field-count error in a multi-column CSV. JSON rows preserve original number text even when a large integer rounds on screen. A text search can pass over malformed JSON that does not match. The viewer checks matching objects before showing them.

Use UTF-8 with LF or CRLF separators. A record can occupy up to 8 KiB, including a trailing CR. A CSV header must fit in 1 KiB and contain up to 128 distinct nonblank names. Commas, embedded newlines and doubled quotes are allowed inside double-quoted fields. Every record must have the same field count. A converted CSV object may occupy up to 12 KiB of JSON. Correct the source and reopen it if a scan reports invalid UTF-8, an oversized record, an unexpected field count or broken quoting.

Progress tracks the byte position. A filter without matches may scan every byte. Scans yield to the event loop between blocks. Full scans on very large inputs or repeated searches in long-lived sessions still share finite runtime budgets. Reader cache measures retained packaged blocks, bounded to 512 KiB per reader. Verified counts bytes checked across reads, including repeated windows. For unindexed inputs the reader reports bytes read. Runtime shows current engine and native allocations. For browser-local input the browser may provide a shared JS heap estimate. These figures exclude process RSS, filesystem caches and other untracked allocations.

## Offline build

The app statically imports both `qaplet:desktop` and `qaplet:fs`. Use the matching Network + Installer builder as `qaplet` below, including for CLI and headless modes. When building the tool on Ubuntu from the repository root, select both profiles with `python3 scripts/qjb_preview.py build --m4-provider --installer --check-builtins -o out/data-explorer` and use the resulting `qaplet-one.com`.

On Linux substitute `bash ./qaplet-one.com` and keep the executable bit on the tool so it can invoke its own packaging commands. On Windows use `.\\qaplet-one.com`. Run in this directory with a trusted, private workspace. All outputs must be fresh. Keep input data outside `app/` and reserve `app/asset-index.mjs` for the builder.

```sh
qaplet --timeout-ms 180000 run --compat=node generate.mjs -- readings.jsonl 64
qaplet compile app --store readings.jsonl -o explorer.com
qaplet inspect explorer.com --assets --json
qaplet verify explorer.com --assets
qaplet pack app --store readings.jsonl -o explorer.qjb
qaplet inspect explorer.qjb --assets --json
qaplet verify explorer.qjb --assets
qaplet run explorer.qjb -- --mode=cli --filter=Review
qaplet compile explorer.qjb -o external.com
```

For a single-file STORE build, inspect or verify the executable with the matching builder from a private writable working directory. Verification checks the embedded index, reconstructed host and payload without launching the program. For the external edition, verify the original QJB and its sidecar together.

The STORE builder starts the same executable again to create and check the QJB. When Linux reports a registered WSLInterop handler, the builder passes the executable as a script to `/bin/sh`. This keeps child processes on Linux. If the builder reports a missing verification receipt, check that the child CLI is running on the intended platform. Leave system interop settings unchanged.

The sample generator creates 524,288 synthetic weather readings totaling 64 MiB. For a quick test use 1 instead of 64. Supply another compatible JSONL file in place of readings.jsonl when building your own application. The generator needs the extended time budget for the 64 MiB sample. The application itself reads 64 KiB slices and checks 256 KiB blocks.

The pack command also creates `assets.qap`. In a **separate, empty** directory, you can reproduce that sidecar from the original bytes using `qaplet pack ../readings.jsonl --assets -o assets.qap`. Standalone `qaplet verify assets.qap --assets` checks layout and CRC and reports the measured SHA-256. Verification against the matching, independently trusted QJB checks the block index as well. Pair updates and rollbacks. Do not modify a mapped file in place or use a sidecar from a different build. Neither CRC nor an unsigned QJB authenticates a publisher.

## Mixed desktop edition

Keep the table in an external ZIP64 sidecar and include a separate binary reference in the executable. The viewer uses the same paging, literal filters, cancellation and ten-row export. The **Reference** download uses the shared streaming adapter from `examples/desktop-shared/http.mjs`. It needs the adapter version that calls the reader’s releaseLock after HTTP finish and cancels the reader on failure. From this example directory, stage the adapter alongside the application in a fresh workspace. Use the Network + Installer tool above and place a trusted static file named `reference.bin` and the generated `readings.jsonl` outside the source directory.

```sh
mkdir mixed
cp -R app mixed/source
cp ../desktop-shared/http.mjs mixed/source/
cd mixed
qaplet compile source --store ../reference.bin --external ../readings.jsonl -o explorer-mixed.com
qaplet verify explorer-mixed.com --assets
bash ./explorer-mixed.com
```

Keep both `explorer-mixed.com` and `assets.qap` in the working directory. Replace or roll back both together. The app accepts a reference of up to 256 MiB, the HTTP server’s per-response limit. The table uses its own reader. Neither a URL nor the browser file picker selects a server-side file path.

The download is a full GET without range support. Cancel it through the browser’s downloads panel. An interrupted transfer can restart from the beginning. The session admits one reference download at a time and returns 409 for a competing request. Each pull requests at most 64 KiB from the packaged reader, which checks 256 KiB blocks and retains up to 512 KiB. Queued transport bytes and browser buffers have separate accounting. The session closes both readers even if one fails. The completed count advances after HTTP finish. It cannot confirm that the browser saved the file. A rejected header, interrupted read or failed write releases the download slot after any active read settles.

To run the loopback acceptance probe from the checkout, use the generated 64 MiB table and a reference of at least 32 MiB. Supply the SHA-256 of the original reference from an independent source. Run `python3 scripts/m7_desktop_stream.py /path/to/explorer-mixed.com REFERENCE_SHA256`. The probe checks a slow client, disconnect, retry, digest, simultaneous table access, close with a pending download, and wide records crossing a 64 KiB write. Passing only an executable path checks the wide page on any edition. Run `qaplet run --compat=node tests/fixtures/m7/reference-lifecycle.mjs` from the combined checkout to test retry after a failed header and competing requests during the last write and before finish.

## Launch modes

- Default Desktop uses a discovered compatible browser in an isolated profile. Installed browser and enterprise policies affect App Mode. Browser traffic outside the application is governed by that browser.
- `--mode=browser` requests a browser window. `--mode=headless` prints a single-use local URL. Treat this URL as private.
- `--mode=cli` reads one page and prints JSON. Use the previous `position` as `--start` at a record boundary before EOF. Never split a quoted CSV record. Use `--filter=review` to filter matches. `--positional` selects explicit positional I/O instead of FILEMAP on Windows.
- The single-file build is limited to less than 2 GiB, and very large Windows executables are not qualified. External resources up to 8 GiB are subject to existing Runtime limits. The M7 reader and this application are development candidates.

The acceptance driver `scripts/m7_explorer.py` belongs to the source checkout. It exercises both APE forms and QJB against the generated 64 MiB sample, including cancellation, late rows, a ten-line export and server shutdown.
`scripts/m7_explorer_rows.py` checks custom CSV and JSONL inputs, split quoted records, error handling and pagination.
