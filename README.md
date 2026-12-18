# Qaplet

English · [简体中文](README.zh-CN.md)

## [Developer Experience Preview · v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2)

[Download the kit](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/qaplet-0.2.0-alpha.2.zip) · [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/SHA256SUMS)

The single-file tool builds apps offline from local sources and pinned inputs. Run `./qaplet.com verify commander.qjb` in the extracted folder. On Linux enable IPv4 loopback and run `chmod +x *.com` first.

The [Alpha.3 development build](docs/development/embedded-builtins.md) optionally provides incremental SHA-256 in Node mode. Only UTF-8 strings, Buffer and Uint8Array input with hex or Buffer output are covered. The released kit and default SDK do not enable this provider.

## Portable Application Preview · [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1)

[qaplet-0.2.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/qaplet-0.2.0-alpha.1.zip) · [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/SHA256SUMS) · [Build and deploy offline](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md)

Extract the kit and create `input.txt` in the extracted folder. Run `./my-app.com -s input.txt -o upper.txt` for the original Commander 15.0.0 example. It prints `converted` and writes uppercase text to `upper.txt`. Or run `./qaplet.com run commander.qjb -- -s input.txt -o upper.txt`.

The same application runs offline on Windows x64 and Linux x64 without Node.js or npm. On Linux use Bash, run `chmod +x my-app.com qaplet.com` first and enable IPv4 loopback. Run trusted bundles only. The kit includes Python packaging tools for Ubuntu. For the static SDK use the earlier release below.

## Earlier release · Runtime Preview and static SDK

Qaplet runs JavaScript files from the command line and embeds JavaScript in C applications. It combines Bellard QuickJS and Cosmopolitan Libc in a portable runtime. Try the bundled Commander file converter or the Clack setup wizard without installing Node.js or npm.

**[v0.1.0-alpha.1 · Runtime Preview](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1)** · Published December 17, 2026 · Pre-release

[Download qaplet-0.1.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip) (34,198,632 bytes) · [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/SHA256SUMS)

**Run trusted code only.** Scripts can access host resources. Back up your data and keep previous installations separate.

## Verify and install

Download both files into an empty directory. GitHub’s automatic source archives omit the binaries. The downloaded `SHA256SUMS` lists the ZIP digest. The second manifest, inside the ZIP, checks 43 files.

| File | SHA-256 |
| --- | --- |
| qaplet-0.1.0-alpha.1.zip | `839e5085aa759c2180ac82df451e304d6037c0cd640468b8a1e5405a451b7268` |
| Downloaded `SHA256SUMS` | `068a04058ef561a564871b519aefdb0e00a7a2dfe643f73020985f0c610c82a8` |
| `SHA256SUMS` inside the ZIP | `a979f0795af8f7ad1589ab8cfbf99dcce8ceaa02a6dec70fa2ec1910b63e3432` |

Run one block from the download directory. Stop on any error. On success you will be in `preview`. Checksums detect changed files but cannot authenticate the publisher. This preview has no signed build attestation, and the exact libc source is unconfirmed.

**Windows x64 · PowerShell**

```powershell
$ErrorActionPreference = 'Stop'
$file = 'qaplet-0.1.0-alpha.1.zip'
if ((Get-FileHash .\SHA256SUMS -Algorithm SHA256).Hash -ne '068a04058ef561a564871b519aefdb0e00a7a2dfe643f73020985f0c610c82a8') { throw 'Download manifest mismatch' }
if ((Get-FileHash $file -Algorithm SHA256).Hash -ne '839e5085aa759c2180ac82df451e304d6037c0cd640468b8a1e5405a451b7268') { throw 'ZIP mismatch' }
New-Item -ItemType Directory -Path .\preview | Out-Null
Expand-Archive -LiteralPath $file -DestinationPath .\preview
Set-Location .\preview
if ((Get-FileHash .\SHA256SUMS -Algorithm SHA256).Hash -ne 'a979f0795af8f7ad1589ab8cfbf99dcce8ceaa02a6dec70fa2ec1910b63e3432') { throw 'Manifest mismatch' }
foreach ($line in Get-Content .\SHA256SUMS) {
    $hash, $path = $line -split '  ', 2
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $hash) { throw $path }
}
```

**Linux · Bash, GNU coreutils, unzip**

```bash
printf '%s  SHA256SUMS\n' '068a04058ef561a564871b519aefdb0e00a7a2dfe643f73020985f0c610c82a8' | sha256sum -c - &&
sha256sum --strict -c SHA256SUMS &&
mkdir preview &&
unzip -q qaplet-0.1.0-alpha.1.zip -d preview &&
cd preview &&
printf '%s  SHA256SUMS\n' 'a979f0795af8f7ad1589ab8cfbf99dcce8ceaa02a6dec70fa2ec1910b63e3432' | sha256sum -c - &&
sha256sum --strict -c SHA256SUMS
```

## Convert a file

Installation was tested on Windows x64 and Ubuntu x86-64 under WSL2. Linux needs active loopback for event notifications. For the CLI on Linux ARM64 use `ape-aarch64.elf` in place of `ape-x86_64.elf`. The ZIP has no macOS loader.

Run these commands once in the verified directory. Use a fresh output filename on each run.

**Windows x64**

```powershell
Expand-Archive .\qaplet-examples-0.1.0-alpha.1.zip .
.\qaplet.com --version
.\qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
Get-Content .\upper.txt
```

**Linux x86-64**

```sh
unzip -q qaplet-examples-0.1.0-alpha.1.zip
chmod +x ape-x86_64.elf qaplet.com
./ape-x86_64.elf ./qaplet.com --version
./ape-x86_64.elf ./qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
cat upper.txt
```

Expect `qaplet 0.1.0-alpha.1 (Embed SDK ABI 1)`, then `converted` and `HELLO QAPLET`. To try Clack in an interactive terminal, replace everything after `run --compat=node` with `examples/cli.mjs -- config.json`. Choose a new file for the result.

## Node.js compatibility

For your own script, use `run --compat=node app.mjs` with dependencies already on disk. Default file mode has no global `console`. Node mode supports a subset of ES modules, CommonJS, package resolution, file I/O, paths, URLs, buffers, streams, timers, child processes and terminal APIs. JSON modules are experimental. Networking, native Node add-ons, QJB packages and the application compiler are unavailable.

The [release matrix](compat/matrix.json) registers 21 of 72 known builtins. Check `registered` for each module and `status` and `difference` for each operation. Of 602 entries, 572 are partial, 28 unsupported and 2 experimental. The separate `execution` field tracks selected Node comparisons. Ten passed, 590 were not run and two differ in file handle close behavior and unsettled entry diagnostics.

**Windows x64**

```powershell
.\qaplet.com capabilities --json
```

**Linux x86-64**

```sh
./ape-x86_64.elf ./qaplet.com capabilities --json
```

## Embed JavaScript in C

The [C host](examples/application-node.c) registers a host module, starts a JavaScript file and posts an event. Here the host starts the file and sends a byte array while the script waits for an event. Build the complete example below to see how the host drives pending work, closes the runtime and waits for native work to finish before destroying it.

```c
  qaplet_progress progress = QAPLET_PROGRESS_INIT;
  qaplet_code code = qaplet_run_entry(runtime, entry, strlen(entry), &progress, NULL);
  fprintf(state->trace, "{\"stage\":\"entry\",\"code\":%u,\"phase\":%u}\n",
          (unsigned)code, (unsigned)progress.phase);
  if (code || progress.phase != QAPLET_PHASE_PENDING) return 0;

  unsigned char payload[sizeof(event_bytes)];
  memcpy(payload, event_bytes, sizeof(payload));
  if (qaplet_post_event(runtime, 7, UINT64_MAX, payload, sizeof(payload), NULL)) return 0;
  memset(payload, '?', sizeof(payload));
```

On Ubuntu x86-64, download [Cosmopolitan 5.1.0](https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip) separately. Two archives have shared this name. Before installing, check [asset 880037446](toolchains/cosmocc.acquisition.json) in the download directory. Stop unless the size matches and SHA-256 reports `OK`.

```sh
test "$(wc -c < cosmocc-5.1.0.zip)" = 443880999 &&
  printf '%s  %s\n' 5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69 cosmocc-5.1.0.zip |
  sha256sum --strict -c -
```

Extract the verified toolchain and set `TOOLCHAIN` to its absolute root path. From `preview`, extract the SDK into its own directory to avoid overwriting the CLI. Preserve both libraries, including `sdk/lib/.aarch64/libqaplet.a`.

```sh
unzip -q qaplet-sdk-0.1.0-alpha.1.zip -d embed
cd embed
SDK="$PWD/sdk"
"$TOOLCHAIN/bin/cosmocc" -Os -D_GNU_SOURCE -I "$SDK/include" \
  "$SDK/application-node.c" "$SDK/lib/libqaplet.a" -lm -lpthread -o application-node.com
HOST="$PWD/application-node.com"
mkdir 'application data'
cd 'application data'
printf 'input\000\377\n' > input.bin
"$TOOLCHAIN/bin/ape-x86_64.elf" "$HOST" "$SDK/modules/application-node.mjs" stdout \
  < input.bin > output.bin 2> errors.bin
```

Look for `host-survived` in `host.jsonl`. The JavaScript application sets exit code 17. The C host returns 0 on success. See the [SDK README](examples/SDK-README.md) for more scenarios.

Keep `THIRD-PARTY-NOTICES.md` and `licenses/` with the programs. For rollback, stop the preview, restore your previous launch path and matching SDK, then check the version and rerun your application. See `RELEASE-NOTES.md` in the ZIP for details.

[Changelog](CHANGELOG.md) · [Roadmap](docs/plans/qaplet-release-roadmap.md) · [Development](docs/development.md) · [MIT](LICENSE)
