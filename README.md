# Qaplet

English · [简体中文](README.zh-CN.md)

Qaplet runs JavaScript with Bellard QuickJS and Cosmopolitan Libc. You can package an app as a QJB file for the CLI, compile it into a standalone executable or embed the runtime in C.

## Offline Installer Preview · v0.2.0-alpha.3

**Local candidate for Windows x64 and Linux x64.** Pending maintainer approval. [Earlier downloads](#earlier-downloads) are listed separately.

The candidate uses the opt-in Installer build. Its standalone developer CLI, `qaplet.com`, embeds the matching application host. You can build offline from local sources and prepared dependencies without a separate host, Node.js, npm, Python or a compiler. The default Embed SDK stays at ABI 1 with Installer disabled.

**Use only trusted code and archives.** Apps can access host files and processes. There is no sandbox. Check supplied hashes against trusted values before use. These checks cannot authenticate the publisher. Keep backups and use a new private local directory with hard links and no other writers.

### Try the candidate without Salt

Start in the extracted kit directory. Use fresh output names. In PowerShell, use `.\qaplet.com` and `.\my-app.com`. On Linux, enable IPv4 loopback, provide a writable, executable private loader cache and run `chmod +x *.com` first. With WSL interop, prefix each `.com` command with `bash` to run on Linux.

~~~sh
./qaplet.com --version
./qaplet.com verify commander.qjb
./qaplet.com run commander.qjb -- -s examples/onedir-bootstrap/README.md -o upper.txt
./my-app.com --version
./qaplet.com verify bootstrap.qjb
./qaplet.com pack examples/onedir-bootstrap -o local.qjb
./qaplet.com compile local.qjb -o local.com
~~~

Expect `qaplet 0.2.0-alpha.3 (Embed SDK ABI 1)` from the CLI. Commander prints `converted` and writes uppercase text to `upper.txt`. Its standalone app reports its own version, `1.0.0`. The last two commands rebuild the Onedir example under new names.

| Example | Run with `qaplet.com run FILE -- …` | Standalone |
| --- | --- | --- |
| Salt Onedir version selection | `bootstrap.qjb` | `bootstrap.com` |
| Commander file conversion | `commander.qjb` | `my-app.com` |
| Clack configuration wizard | `wizard.qjb` | `wizard.com new-config.json` |
| Copy two packaged files | `install.qjb` | `install.com first-copy` |

Use a real terminal and a new filename for the wizard. Saving can overwrite a file. Install Bootstrap needs a new directory name and offers best-effort cleanup only.

### Select a local Salt Onedir version

Salt is **supplied separately**. Place the two original archives for your OS beside the apps. Use a short path on Windows. Choose one sequence below and stop on error. Start with no `box` directory.

**Windows x64 · PowerShell**

~~~powershell
.\qaplet.com run bootstrap.qjb -- install box 3006.23 salt-3006.23-onedir-windows-amd64.zip
.\bootstrap.com status box
.\bootstrap.com upgrade box 3008.6 salt-3008.6-onedir-windows-amd64.zip
.\bootstrap.com health box
.\bootstrap.com rollback box
.\bootstrap.com switch box 3008.6
~~~

**Linux x64 · Bash**

~~~sh
./qaplet.com run bootstrap.qjb -- install box 3006.23 salt-3006.23-onedir-linux-x86_64.tar.xz
./bootstrap.com status box
./bootstrap.com upgrade box 3008.6 salt-3008.6-onedir-linux-x86_64.tar.xz
./bootstrap.com health box
./bootstrap.com rollback box
./bootstrap.com switch box 3008.6
~~~

Check the JSON `current` and `path` fields. The upgrade selects 3008.6, rollback returns to 3006.23 and switch selects 3008.6 again without extracting it. The example checks the archive against a pinned SHA-256 and checks key files before changing its selection. It never starts Salt, registers a service or edits system settings. A successful `health` checks the layout and version only.

After interruption, run `status box` first. Run `health box` only when `current` is set. Use `recover box` to resolve pending work. If the first install never committed, retry it with the original archive after recovery. Stop for manual inspection on `MANUAL_REPAIR_REQUIRED`. Unused directories can remain. Windows lacks directory sync and recovery does not guarantee durability after power loss. See the [Onedir guide](examples/onedir-bootstrap/README.md) for journal and configuration handling.

### Scope and limits

- The [Installer modules](docs/development/installer.md) expose selected filesystem, compression and archive operations in Node-mode ES modules. Check `./qaplet.com capabilities --json` for the actual build. Node.js compatibility is partial.
- Portable QJB is limited to 16 MiB and ASCII paths with STORE entries. Keep installation archives outside it. Keep secrets and links out of the source directory. Hidden files are included.
- Packages are unsigned. There is no signed build attestation. Exact libc and bundled zlib source correspondence remains unproven. Historical Unicode terms remain under review. Keep the [Installer notices](docs/third-party/installer/README.md) with the base licenses and notices.
- For a CLI rollback, return to the complete previous kit and its apps. Restore user files from backup. Salt rollback changes only the selection under `box`.

## Earlier downloads

Verify each ZIP against its own checksum file and extract each version separately.

| Published previews | ZIP | SHA-256 |
| --- | --- | --- |
| [v0.2.0-alpha.2](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.2) · Developer Experience Preview | [qaplet-0.2.0-alpha.2.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/qaplet-0.2.0-alpha.2.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.2/SHA256SUMS) |
| [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) · Portable Application Preview | [qaplet-0.2.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/qaplet-0.2.0-alpha.1.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.2.0-alpha.1/SHA256SUMS) |
| [v0.1.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) · Runtime Preview + Embed SDK | [qaplet-0.1.0-alpha.1.zip](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip) | [SHA256SUMS](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/SHA256SUMS) |

See the [portable app guide](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md) or the [archived Runtime Preview and C embedding instructions](https://github.com/moorefu/qaplet/blob/v0.2.0-alpha.2/README.md). The SDK example uses a separate [Cosmopolitan 5.1.0 toolchain](https://github.com/jart/cosmopolitan/releases/download/5.1.0/cosmocc-5.1.0.zip). Check the [asset identity](toolchains/cosmocc.acquisition.json) before use.

[Changelog](CHANGELOG.md) · [Roadmap](docs/plans/qaplet-release-roadmap.md) · [Development](docs/development.md) · [MIT](LICENSE)
