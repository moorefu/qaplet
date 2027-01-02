# Qaplet — Portable Application Runtime

English · [简体中文](README.zh-CN.md)

Run JavaScript offline with Bellard QuickJS and Cosmopolitan Libc. Pack source and local dependencies into a QJB, compile a standalone app or [embed Qaplet in C](examples/SDK-README.md). These examples need no Node.js, npm or compiler.

## Choose a kit

For Windows x64 or Ubuntu x64, use [v0.3.0-beta.1](https://github.com/moorefu/qaplet/releases/tag/v0.3.0-beta.1) below. Replace `<version>` with `0.3.0-beta.1`. Earlier kits differ. Follow their [release notes](https://github.com/moorefu/qaplet/releases). [VERSION](VERSION) identifies this source tree.

| Kit | Start here |
| --- | --- |
| `qaplet-<version>.zip` | [Main kit · CLI, Desktop Console, Pulse and Installer](docs/guides/portable-applications.md) |
| `desktop-starter-<version>.zip` | [Rebuild a focus timer](docs/guides/desktop-starter.md) |
| `data-explorer-<version>.zip` | [Explore embedded and external data](docs/guides/data-explorer.md) |

Check `SHA256SUMS` against an independently trusted digest, then compare the ZIP's SHA-256 (`Get-FileHash` or `sha256sum`) with its entry. Stop on mismatch. Extract each kit into a fresh private writable directory. Keep the notices.

**Run trusted code only.** Packages are unsigned. Checksums alone cannot authenticate the publisher. Apps can access files and processes. Packing includes hidden files, so keep secrets and links outside the source tree.

## Five-minute quick start

From the extracted **main kit**, pick one block. Use fresh output names and stop on errors. Linux needs IPv4 loopback and a writable, executable loader cache. Bash selects the Linux loader on WSL.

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

Expect `qaplet <version> (Embed SDK ABI 1)` and `42`. Each Pulse run emits `ready`, `stopping` and `stopped` as JSON. `--` forwards app arguments. Try copying `quick.com` alone to another directory.

## Limits and upgrades

Node compatibility is partial. Check `capabilities --json` for this build. `process.version` prefixes the product version with `v` and `process.versions.qaplet` omits it. Ordinary portable [QJB v1](docs/specifications/qjb-v1.md) uses STORE and ASCII paths with a 16 MiB limit.

[Before upgrading](docs/guides/portable-applications.md#upgrade-from-v030-alpha3--升级与回退), stop apps and back up data. Repack and recompile to update embedded hosts. Roll back the executable, QJB and sidecars together.

[Guides and architecture](docs/INDEX.md) · [Development](docs/development.md) · [Changelog and earlier downloads](CHANGELOG.md) · [MIT](LICENSE)
