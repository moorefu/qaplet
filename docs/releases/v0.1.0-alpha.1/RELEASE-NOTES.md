# Qaplet v0.1.0-alpha.1 · Runtime Preview

This pre-release candidate runs JavaScript files and includes the C Embed SDK (ABI 1). Use trusted applications and separate test data. The runtime can access host resources. There is no sandbox for untrusted code.

## Try a file application

Keep the original download together in a new directory. Verify the SHA256SUMS file against its independently published digest before using it. Check the payloads before extracting them. The examples archive contains the locked npm inputs, so the target machine needs neither Node nor npm.

On Linux x86-64, use the supplied loader explicitly. The runtime needs an active local loopback interface for event notifications, even when external networking is disabled. If loopback is down, starting a script can report `CONTROL_FAILURE`. Run these commands in the download directory.

```sh
sha256sum -c SHA256SUMS
unzip qaplet-examples-0.1.0-alpha.1.zip
chmod +x ape-x86_64.elf qaplet.com
./ape-x86_64.elf ./qaplet.com --version
./ape-x86_64.elf ./qaplet.com capabilities --json
./ape-x86_64.elf ./qaplet.com run --compat=node examples/commander-transform.mjs -- --source examples/input.txt --output upper.txt
cat upper.txt
./ape-x86_64.elf ./qaplet.com run --compat=node examples/cli.mjs -- config.json
```

On Windows x64, use PowerShell in the download directory. Check each published SHA-256 with `Get-FileHash` before starting.

```powershell
Get-FileHash -Algorithm SHA256 .\qaplet.com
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

## Upgrade, rollback and withdrawal

Keep versions in separate directories. Stop the old process, back up application data and keep the previous verified binaries, loader and SDK together. Verify and try the new version before updating launch paths. To roll back, stop the new process, restore the earlier launch path and matching SDK, and rerun its version and file checks. Restore application data from the backup separately. If this is your first installation, stop using the preview and remove its launch path. No older public Qaplet release is assumed. Never replace published bytes under the same version.
