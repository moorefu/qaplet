# Qaplet v0.2.0-alpha.2 · Developer Experience Preview

Local candidate for review. Publication and cross-platform verification of the final ZIP are pending. The CLI reports `qaplet 0.2.0-alpha.2 (Embed SDK ABI 1)`. Keep the published [Portable Application Preview](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) in its own directory for comparison and rollback.

**Run trusted code only.** Applications can access host files and processes. Verify the supplied checksums before use. CRC and SHA-256 detect changes. Packages are unsigned and there is no sandbox or signed build attestation. Exact upstream libc source correspondence remains unproven.

## Build and run offline

Use a fresh private directory with no concurrent writers. These examples use the single-file CLI (`qaplet-one.com` named `qaplet.com`) and the kit's source folders and pinned inputs. The split CLI needs the matching `app-host.com` alongside it for compilation. Never launch that template directly. Neither form needs Node, npm, Python or a compiler for these commands.

The target environments are Windows x64 PowerShell and Linux x64 Bash. Use a local filesystem that supports hard links. On Linux give the CLI and apps execute permission, enable IPv4 loopback and provide a writable, executable private loader cache. Shell dispatch needs standard tools including gzip, dd, mkdir, mv, chmod and uname. Under WSL prefix each `.com` invocation with `bash` to select Linux.

```sh
./qaplet.com --version
./qaplet.com pack example --npm commander --npm-cache inputs -o rebuilt.qjb
./qaplet.com inspect rebuilt.qjb --json
./qaplet.com verify rebuilt.qjb
./qaplet.com run rebuilt.qjb -- -s example/commander-transform.mjs -o upper.txt
./qaplet.com compile rebuilt.qjb -o convert.com
./convert.com --version
./qaplet.com compile wizard --entry cli.mjs --npm '@clack/prompts' --npm-cache inputs -o configure.com
./configure.com new-config.json
```

Commander reports its own version `1.0.0`. Use a real terminal and a fresh configuration filename for the Clack wizard. Saving can replace a file. Compare QJB and application hashes across machines using identical source bytes, locked archives and the same CLI and host. Native inspect and verify check external portable packages without running the app. Embedded inspection still uses the repository's Python tools.

## Read packaged assets

```sh
./qaplet.com pack install-bootstrap -o setup.qjb
./qaplet.com run setup.qjb -- first-copy
./qaplet.com compile install-bootstrap -o setup.com
./setup.com second-copy
```

Install Bootstrap copies two trusted assets into a new directory under the working directory. Use a single ASCII name starting with a letter or digit, up to 63 characters, with letters, digits, dots, underscores or hyphens. Device names and trailing dots are rejected. Wrong argument count returns 2. Invalid paths, existing targets and extraction errors return 1. The example requests 0700 directories and 0600 files where supported. Check host permissions. Cleanup after a write failure is best effort. Inspect partial output after interruption. There is no atomic rollback, upgrade or elevated installation.

Use `new URL('./assets/welcome.txt', import.meta.url)` for package reads. The read-only subset includes file reads, metadata, single-level directory listing, file handles and streams. Ordinary paths still access the host. Startup verifies the whole package. Range reads recheck touched blocks. Memory, descriptor and whole-file limits still apply.

## Limits and rollback

- Use a dedicated source directory. Packing includes hidden files. Keep secrets out. Choose fresh output paths outside the source and cache. Links and native add-ons are unsupported. Supply prepared dependencies or one locked npm root with its offline closure. There is no general registry resolution or lifecycle script execution.
- Portable QJB is limited to 16 MiB, ASCII STORE paths, default app metadata, empty requirements and an `.mjs` or `.cjs` entry. No ZIP64, writable mounts or recursive directory listing.
- The P2 difference with Node 24.21.0 remains. After deleting a default-export ESM entry from `require.cache`, Qaplet reuses the wrapper and Node recreates it. Both retain the default export and evaluate the module once.
- Windows Legacy, native ELF, ARM64 and macOS qualification are outside this candidate. Extended endurance, soak and full benchmarks are deferred. Stable release qualification remains incomplete.
- Keep the applicable license and notice files with redistributed apps. To roll back, switch to the complete previous kit and its apps. Keep versions separate and restore user files from backups.
