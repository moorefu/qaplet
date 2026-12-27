# Using large resources with the Installer profile

This is a local M7 candidate. QJB v1 and Embed SDK ABI 1 are unchanged. A matching Installer CLI and App Host provide `openResource` in Node compatibility mode. Older applications continue using ordinary pack, inspect, verify, compile and run.

## Choose a layout

Keep application code in `app/`, your data outside it and build outputs in a fresh, private directory. Do not modify the inputs during a build. Use the matching CLI in place of `qaplet` below.

| Input | Commands | Distribute |
|---|---|---|
| Ordinary code and small assets | `qaplet pack app -o small.qjb` followed by `qaplet compile small.qjb -o small.com` | Standard QJB or APE |
| One seekable member | `qaplet compile app --store readings.csv -o viewer.com` | A single APE smaller than 2 GiB |
| Independent data | `qaplet pack app --store readings.csv -o viewer.qjb` | viewer.qjb and the generated assets.qap |
| Mixed | `qaplet compile app --store legend.csv --external readings.csv -o mixed.com` | mixed.com containing the legend, plus assets.qap containing the readings |
| Independent executable | `qaplet compile viewer.qjb -o external.com` | external.com and the same assets.qap |

Use `qaplet pack app --store readings.csv --entry start.mjs -o viewer.qjb` for an explicit entry, or place the same options after `compile app`. Without `--entry`, the ordinary packer resolves the original application before the generated module is added. Empty and ambiguous input directories fail.

Each input must be a nonempty regular file. The combined input limit is 8 GiB. The STORE builder reserves `app/asset-index.mjs` and a single member named `data` in each container. For the ordinary layout omit this import and use existing small resource APIs. ZIP64 support for external data does not expand the single-file limit. The original QJB cap of 16 MiB still includes the trusted index.

```js
import {openResource} from 'qaplet:fs';
import index from './asset-index.mjs';

const data = await openResource(index, 'data');
try {
  console.log(data.stat().offset, data.size);
  console.log(await data.readAt(0n, 80));
  for await (const bytes of data.stream()) {
    // Consume this block before advancing.
  }
} finally {
  await data.close();
}
```

```sh
qaplet inspect viewer.qjb --assets --json
qaplet verify viewer.qjb --assets
qaplet run viewer.qjb
```

For a single-file STORE application, use the same builder in a private, writable directory.

```sh
qaplet inspect viewer.com --assets --json
qaplet verify viewer.com --assets
```

The CLI stages the bounded embedded QJB in a new temporary directory, checks it with the existing QJB verifier and recompiles the host for an exact byte comparison. Neither command launches the application. Inspection checks framing only and reports no payload digest. Verification also checks the STORE bytes against the unsigned index. A mismatched builder, changed host or damaged index is rejected. For the external executable, retain and verify the original QJB alongside its matching sidecar. Reserve the `.qjb` suffix and `assets.qap` name for their respective inputs.

For Mixed, supply `--external FILE` immediately after `--store FILE`, before any `--entry`. Only `compile` accepts this combination. The same generated module describes both containers. Use `openResource(index, 'data')` for the embedded member and `openResource(index.sidecar, 'data')` for the external member. Close each reader independently, including when opening the second one fails. See the [two-reader example](../../tests/fixtures/m7/mixed.mjs).

Use `qaplet verify mixed.com --assets` to check the application and both payloads together. The sidecar belongs next to the application when verifying and in the working directory when running. If it is unavailable, reads from the external member fail. No file is selected as a fallback. An application that only opens the embedded member has not checked the external one. Inspect and verify treat `.qjb` and the name `assets.qap` as reserved.

Verify the trusted application and data pair before launch. Standalone `qaplet pack readings.csv --assets -o assets.qap` reconstructs the external data, without creating or updating its trusted index. A new dataset requires a fresh application index. At runtime use the data directory as working directory. Stop the running app before replacing the pair.

## Errors and recovery

| Observation | Next step |
|---|---|
| Missing source, directory or invalid size | Use a stable regular file, without symbolic links. |
| Input inside the source tree | Move the input outside app so the ordinary packer cannot make an extra copy. |
| Existing destination or reserved index | Use a new output path and keep the generated index out of app. Do not mix partially written pairs. |
| `Use external assets.qap` | Use the external layout. The cap includes host, alignment and ZIP metadata. |
| `ENOENT` | Check the member name, working directory and sidecar. No fallback to unrelated paths. |
| `ERR_QAPLET_RESOURCE_INDEX` | Use the matching generated index from a trusted build. |
| `ERR_QAPLET_RESOURCE_INTEGRITY`, invalid CRC, truncated data, digest mismatch | Discard the current read and close the reader. Restore the complete known-good pair. |
| `ERR_OUT_OF_RANGE` | Use nonnegative safe integers or valid BigInt. Check end position and the 256 KiB per-call limit. |
| `ERR_QAPLET_LIMIT` | Drain existing work. One reader allows two concurrent operations and two cached 256 KiB windows. |
| `ABORT_ERR` | The requested operation was cancelled. A positive short read checks for cancellation before resubmitting. The original reason is in cause. Check cleanupError if rollback failed. |
| `ERR_QAPLET_RESOURCE_CLOSED` | Reopen explicitly. Closing stops new reads and drains accepted operations. Repeated close returns the original promise, including synchronous reentry from FileHandle.close. |

`read` requires an exact range. `readAt` permits a short logical read and returns an empty buffer at EOF. Truncation of physical input is an error. The same open file handle remains in use through replacement. Already authenticated cached copies remain valid until eviction or close. Streams iterate in bounded chunks up to 1 MiB. Buffer results are owned copies and remain usable after release. `resourceUsage()` counts reader storage and I/O separately from native allocations, mappings, engine heap and application buffers.

Windows uses the existing FILEMAP implementation or explicit `{positional:true}` reads. Linux uses pread because an independently truncated mapping can fault even before digest verification. There is no silent fallback after a failed mapping. The STORE layout aligns the data start to 64 KiB. A boundary test on a 4 KiB host cannot establish native 64 KiB page support.

`inspect --assets` checks framing and index shape. `verify assets.qap --assets` reads the data and checks CRC only. Use `verify viewer.qjb --assets` for hash comparison against a separately trusted QJB. None of these commands authenticates the publisher. DEFLATE data cannot be addressed directly by uncompressed offset.

The worker collects a compact `verify --portable` receipt before reading bounded metadata from a stable QJB. The normal `inspect --json` command remains available for full descriptions. Descriptions larger than child stdout quotas need no larger budget in the worker. Run `python3 scripts/m7_many_files.py PATH_TO_INSTALLER_CLI` to exercise 2,200 long-name files.

Exercise the invariants with `python3 scripts/m7_window_test.py PATH_TO_INSTALLER_CLI` and `python3 scripts/m7_index_test.py PATH_TO_INSTALLER_CLI`. These opt-in probes use temporary inputs. See [ADR 0024](../adr/0024-large-resource-windows.md) for the ownership and layout decisions.

## Additional acceptance checks

- `python3 scripts/m7_mixed.py CLI` builds both files and exercises mixed reads, damage, missing files, same-size replacement, rollback and recovery.
- Build with `python3 scripts/qjb_preview.py build --m4-provider --installer --check-builtins -o out/m7` on Ubuntu. Run `python3 scripts/m7_runtimes.py out/m7/qaplet-one.com out/m7/builtin-factory.com` on each target. The private probe links the same runtime archive as the CLI. It keeps two readers open in separate Runtime instances, forces collection on the owning thread, then cancels one read, throws an uncaught exception or exceeds the 12 MiB engine budget. After destroying that instance it uses both a cached and a fresh read in the other. Each final check waits for native quiescence and checks file, handle, engine and work counters.
- On Linux with a registered WSLInterop handler, the builder supplies the APE path as a script argument to `/bin/sh` so nested commands keep the same Linux directory and pipes. The worker never evaluates a shell command string. Other environments launch the same executable directly.
