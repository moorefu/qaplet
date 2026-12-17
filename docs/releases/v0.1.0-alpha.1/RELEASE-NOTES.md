# Qaplet v0.1.0-alpha.1 · Runtime Preview

This pre-release candidate runs JavaScript files and includes the C Embed SDK (ABI 1). Use trusted applications and separate test data. The runtime can access host resources. There is no sandbox for untrusted code.

## Verify and extract the download

Use an empty download directory. Save the complete release ZIP there. Enter its filename at the first prompt, without a directory prefix. Get the SHA-256 values for both the outer ZIP and its inner `SHA256SUMS` from the separately published release record. Stop if either value is unavailable or a check fails. Never take an expected digest from a file inside the download. Leave previous installations intact.

On Linux, run this in Bash with `unzip` and GNU coreutils. Paste one 64-character digest at each prompt.

```bash
(
  set -e
  read -r -p 'Release ZIP filename> ' file
  [[ $file =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*\.zip$ ]] || exit 1
  read -r -p 'Release ZIP SHA-256> ' archive
  read -r -p 'SHA256SUMS SHA-256> ' manifest
  [[ $archive =~ ^[0-9a-f]{64}$ && $manifest =~ ^[0-9a-f]{64}$ ]] || exit 1
  printf '%s  %s\n' "$archive" "$file" | sha256sum -c - || exit 1
  mkdir preview || exit 1
  unzip -q "$file" -d preview || exit 1
  cd preview || exit 1
  printf '%s  SHA256SUMS\n' "$manifest" | sha256sum -c - || exit 1
  sha256sum --strict -c SHA256SUMS
) && cd preview
```

On Windows x64, use PowerShell.

```powershell
$ErrorActionPreference = 'Stop'
$file = Read-Host 'Release ZIP filename'
if ($file -cnotmatch '^[a-zA-Z0-9][a-zA-Z0-9._-]*\.zip$') { throw 'Invalid ZIP filename' }
$archive = Read-Host 'Release ZIP SHA-256'
$manifest = Read-Host 'SHA256SUMS SHA-256'
if ($archive -notmatch '^[a-f0-9]{64}$' -or $manifest -notmatch '^[a-f0-9]{64}$') { throw 'Invalid digest' }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash -ne $archive) { throw 'ZIP mismatch' }
New-Item -ItemType Directory -Path .\preview | Out-Null
Expand-Archive -LiteralPath $file -DestinationPath .\preview
Set-Location .\preview
if ((Get-FileHash -Algorithm SHA256 -LiteralPath .\SHA256SUMS).Hash -ne $manifest) { throw 'Manifest mismatch' }
foreach ($line in Get-Content -LiteralPath .\SHA256SUMS) {
    if ($line -cnotmatch '^([a-f0-9]{64})  ([a-zA-Z0-9_+./-]+)$' -or $Matches[2].Contains('..')) { throw 'Invalid entry' }
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath $Matches[2]).Hash -ne $Matches[1]) { throw $Matches[2] }
}
```

## Try a file application

Start in the verified `preview` directory. The examples archive contains the locked npm inputs, so the target machine needs neither Node nor npm.

On Linux x86-64, use the supplied loader explicitly. The runtime needs an active local loopback interface for event notifications, even when external networking is disabled. If loopback is down, starting a script can report `CONTROL_FAILURE`. Run these commands in the verified directory.

```sh
unzip qaplet-examples-0.1.0-alpha.1.zip
chmod +x ape-x86_64.elf qaplet.com
./ape-x86_64.elf ./qaplet.com --version
./ape-x86_64.elf ./qaplet.com capabilities --json
./ape-x86_64.elf ./qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
cat upper.txt
./ape-x86_64.elf ./qaplet.com run --compat=node examples/cli.mjs -- config.json
```

On Windows x64, continue in the same PowerShell session.

```powershell
Expand-Archive .\qaplet-examples-0.1.0-alpha.1.zip .
.\qaplet.com --version
.\qaplet.com capabilities --json
.\qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
Get-Content .\upper.txt
.\qaplet.com run --compat=node examples/cli.mjs -- config.json
```

The version line is `qaplet 0.1.0-alpha.1 (Embed SDK ABI 1)`. Commander prints `converted` and writes `HELLO QAPLET`. Use a new output path. Clack needs an interactive terminal. Enter a label, confirm and choose a format. On success, inspect the new JSON file. Choose a fresh destination to avoid replacing existing data.

## Embed in a C host

Extract `qaplet-sdk-0.1.0-alpha.1.zip` with its complete directory structure. Preserve `sdk/lib/.aarch64/libqaplet.a`. Follow the included SDK README for the Ubuntu build with the pinned Cosmopolitan 5.1.0 toolchain. The SDK includes examples, public headers, static libraries and the capability matrix. The build toolchain is separate.

## Scope and known limits

- Use `capabilities --json` for the exact module and export inventory. The default file mode has no global `console`. For Node-compatible files use `run --compat=node`. This mode implements a subset of Node APIs and requires a file. There is no implicit package installation.
- The examples are source applications. This release does not include standalone QJB applications, an app compiler, networking or large-asset mapping.
- Only claim a platform after the corresponding binary and loader have been exercised on it. Consult the accompanying validation record before deployment. A guest result cannot establish native support. ARM64 Linux loaders do not provide macOS support.
- This candidate uses Bellard QuickJS at `1cbb32a0b5d235b04cfffb55889958b4ea147fed`. The locked Cosmopolitan asset is `880037446`. Exact libc source mapping remains unproven. Checksums detect changes and do not authenticate the publisher. No signed attestation or v1.0 qualification is claimed.

## Reading the capability matrix

The bundled `compat/matrix.json` lists 72 builtin identifiers. Only 21 are registered. The 602 entries describe individual exports, options and behaviors. Of these, 572 are partial, 28 are unsupported and 2 are experimental. The experimental entries cover JSON modules and a controlled engine retention probe. The `execution` field records selected comparisons with Node v24.21.0. It is not a platform certification. The matrix leaves 590 entries marked `not_run`.

Two comparisons are explicitly marked `fail`. Both describe observable differences.

- `29-filehandle-close-promise-hooks` covers a file handle with an attached read stream and a throwing Promise constructor getter. Node calls the getter and rejects the close promise. Qaplet completes the close without calling the getter. Both release the descriptor.
- `20-node-process-unsettled-custom-diagnostic` covers an unsettled entry with exit code -1. Qaplet emits `UNSETTLED_ENTRY` on standard error while Node is silent. The application and OS exit codes agree.

Windows Console signal delivery covers CTRL_C_EVENT. Registering a SIGTERM handler does not provide OS delivery of that signal. Network APIs and native Node addons are outside the preview.

## Platform validation

Local delivery rehearsals used Windows x64 and Ubuntu x86-64 under WSL2 with the same original CLI. A Linux run needs the matching ELF loader. Neither ELF loader works on macOS. Native CI, 64 KiB page coverage and the selected distribution each require their own validation records. The preview ZIP contains no macOS loader. Do not infer support for a host from a name in the matrix.

## Upgrade, rollback and withdrawal

Keep versions in separate directories. Stop the old process, back up application data and keep the previous verified binaries, loader and SDK together. Verify and try the new version before updating launch paths. To roll back, stop the new process, restore the earlier launch path and matching SDK, and rerun its version and file checks. Restore application data from the backup separately. If this is your first installation, stop using the preview and remove its launch path. No older public Qaplet release is assumed. Never replace published bytes under the same version.
