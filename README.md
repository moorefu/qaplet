# Qaplet — Portable Application Runtime

English · [简体中文](README.zh-CN.md)

Qaplet runs JavaScript with Bellard QuickJS and Cosmopolitan Libc. Pack source and local dependencies into a QJB, compile a standalone application or embed the runtime in C. The CLI includes the matching application host. End users can run these examples offline without Node.js, npm or a compiler.

## Choose a kit

For Windows x64 and Ubuntu x64, replace `<version>` with the value in [VERSION](VERSION) for the selected source revision. Check availability and the independent checksum for the exact archive before use. Extract each ZIP into its own new, private, writable directory.

| Kit | Start here |
| --- | --- |
| `qaplet-<version>.zip` | [CLI, Desktop Console, Pulse service and Installer](docs/guides/portable-applications.md) |
| `desktop-starter-<version>.zip` | [Run and rebuild the focus timer](docs/guides/desktop-starter.md) |
| `data-explorer-<version>.zip` | [Browse local records and build a 64 MiB STORE example](docs/guides/data-explorer.md) |

**Run trusted code only.** Apps can access host files and processes. Packages are unsigned. The bundled checksums detect changes and cannot authenticate the publisher. Keep third-party notices with the software. Keep secrets and links outside the source directory. Packing includes hidden files.

## Five-minute quick start

Start in the extracted **main kit**. Run the block for your platform. Stop on errors and use fresh output names. On Linux allow IPv4 loopback and a writable, executable loader cache. The Bash commands also select the Linux loader under WSL.

**Windows x64 · PowerShell**

```powershell
.\qaplet.com --version
.\qaplet.com eval --source '6 * 7'
.\qaplet.com run --compat=node pulse/main.mjs -- --check
.\qaplet.com pack pulse -o quick.qjb
.\qaplet.com inspect quick.qjb --json
.\qaplet.com verify quick.qjb --portable
.\qaplet.com run quick.qjb -- --check
.\qaplet.com compile quick.qjb --mode cli -o quick.com
.\quick.com --check
```

**Ubuntu x64 · Bash**

```bash
bash ./qaplet.com --version
bash ./qaplet.com eval --source '6 * 7'
bash ./qaplet.com run --compat=node pulse/main.mjs -- --check
bash ./qaplet.com pack pulse -o quick.qjb
bash ./qaplet.com inspect quick.qjb --json
bash ./qaplet.com verify quick.qjb --portable
bash ./qaplet.com run quick.qjb -- --check
bash ./qaplet.com compile quick.qjb --mode cli -o quick.com
bash ./quick.com --check
```

Expect `qaplet <version> (Embed SDK ABI 1)` and `42`. The three Pulse runs print `ready`, `stopping` and `stopped` as JSON events. `--` passes the remaining arguments to the application. The CLI runs the QJB directly. You can copy `quick.com` alone into another directory.

## What to try next

- **Desktop** — Open `console/desktop.com` in the main kit or `starter/starter.exe` in the timer kit. Use Edge or Chrome on Windows, Chrome or Chromium in a graphical Linux session. Keep the local session URL private. Close the app using the page control.
- **Service** — `pulse.com` stays in the foreground and writes a heartbeat every 30 seconds. Use Ctrl+C or send a line containing `stop` to `--control`. Compilation with `--mode service` does not register a system service.
- **Installer** — In the `large` directory, run `.\setup.com --check` or `bash ./setup.com --check`. The app verifies the ZIP against its pinned SHA-256 before extraction. The [Installer guide](docs/development/installer.md) covers supported formats and limits.
- **Large resources** — Data Explorer reads CSV and JSON Lines in pages. Keep `assets.qap` paired with the external edition in the working directory. The embedded edition includes its data. See the [M7 example](examples/data-explorer/README.md).
- **Compatibility** — Inspect `qaplet.com capabilities --json` for the actual build. Node.js compatibility is partial. Ordinary portable QJB packages use STORE entries and ASCII paths and are limited to 16 MiB. [QJB v1](docs/specifications/qjb-v1.md) and [Embed SDK ABI 1](examples/SDK-README.md) have separate version contracts.

## Upgrade from v0.3.0-alpha.3

Stop running applications and back up user data. Keep the previous kit intact. Check the new CLI version, repack sources with their dependencies and recompile standalone programs to update the embedded host. For Desktop, review the [shared HTTP adapter](examples/desktop-shared/http.mjs) and keep the shutdown callback. Check configuration, data reads and shutdown before switching. Roll back programs, QJBs and sidecars as a set. See the [upgrade steps](docs/guides/portable-applications.md).

The root [VERSION](VERSION) identifies this source tree. In Node compatibility mode, `process.version` includes a leading `v` and `process.versions.qaplet` contains the bare version. Applications can expose their own version. The [Onedir guide](examples/onedir-bootstrap/README.md) covers the separate Salt installation workflow.

## Earlier downloads

Verify each ZIP against its own checksum file and extract each version separately.

| Published previews | ZIP | SHA-256 |
| --- | --- | --- |
| [v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2) · Developer Experience Preview | [qaplet-0.2.0-alpha.2.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/qaplet-0.2.0-alpha.2.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/SHA256SUMS) |
| [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) · Portable Application Preview | [qaplet-0.2.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/qaplet-0.2.0-alpha.1.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/SHA256SUMS) |
| [v0.1.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) · Runtime Preview + Embed SDK | [qaplet-0.1.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/SHA256SUMS) |

See the [portable app guide](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md) or the [archived Runtime Preview and C embedding instructions](https://github.com/moorefu/qaplet/blob/v0.2.0-alpha.2/README.md). The SDK example uses a separate [Cosmopolitan 5.1.0 toolchain](https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip). Check the [asset identity](toolchains/cosmocc.acquisition.json) before use.

[Changelog](CHANGELOG.md) · [Roadmap](docs/plans/qaplet-release-roadmap.md) · [Development](docs/development.md) · [MIT](LICENSE)
