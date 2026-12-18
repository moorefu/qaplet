# Qaplet v0.2.0-alpha.1 · Portable Application Preview

This pre-release turns a JavaScript directory and a pinned Commander dependency into a standalone APE. Windows x64 (native) and Linux x64 (full-system QEMU) use 4 KiB pages and consume the same bytes. Windows uses the PE entry point. Linux uses Bash and the embedded APE loader. [Windows deployment passed](https://github.com/moorefu/qaplet/actions/runs/50077763945/job/154390754021) with external IPv4 and IPv6 blocked for each tested image. The runner stayed online with an empty PATH for the application. Linux guests had only loopback. Embed SDK ABI 1 is unchanged. This kit supplies the CLI and a dedicated application host. It does not ship a new static SDK.

## Try the application

Run only code you trust. Applications can access host files. Start in a fresh writable directory with only `my-app.com` copied from the extracted kit. The application needs neither Node.js nor npm, Qaplet, the source tree or a compiler on the target.

Windows x64 in PowerShell

```powershell
Set-Content -Encoding ascii input.txt 'Hello Qaplet!'
.\my-app.com --source input.txt --output upper.txt
Get-Content upper.txt
```

Linux x64 in Bash

```bash
chmod +x my-app.com
printf 'Hello Qaplet!\n' > input.txt
./my-app.com --source input.txt --output upper.txt
cat upper.txt
```

Expect `converted` on stdout and `HELLO QAPLET!` in the output. Missing arguments return 1. Missing input returns 2. The example reports `1.0.0` for `--version`. The CLI reports `qaplet 0.2.0-alpha.1 (Embed SDK ABI 1)`.

To run an external bundle, copy `qaplet.com` and `commander.qjb` together. Give the CLI execute permission on Linux. Run `./qaplet.com run commander.qjb -- --source input.txt --output upper.txt`.

## Build from the kit without network access

Use Ubuntu x86-64, Bash, Python 3.10 or newer with its standard library, unzip and GNU coreutils. Use an active local IPv4 loopback interface, a writable directory and an executable private temporary directory. Start with the ZIP and its separately obtained SHA256SUMS. Do not run the build inside the source folder. The build uses the included host and requires no Git checkout, Node, npm, C toolchain or external loader.

```bash
sha256sum -c SHA256SUMS
unzip -q qaplet-0.2.0-alpha.1.zip
cd qaplet-0.2.0-alpha.1
sha256sum -c CONTENTS.sha256
chmod +x qaplet.com
mkdir rebuilt
python3 -B scripts/qjb.py pack example --entry commander-transform.mjs --npm commander --npm-cache inputs -o rebuilt/commander.qjb
python3 -B scripts/qjb.py inspect rebuilt/commander.qjb --json
python3 -B scripts/qjb.py verify rebuilt/commander.qjb --portable
printf 'Hello Qaplet!\n' > rebuilt/input.txt
./qaplet.com run rebuilt/commander.qjb -- --source rebuilt/input.txt --output rebuilt/external.txt
python3 -B scripts/qjb_preview.py compile rebuilt/commander.qjb --host app-host.com -o rebuilt/my-app.com
python3 -B scripts/qjb.py verify --embedded rebuilt/my-app.com --portable
cmp commander.qjb rebuilt/commander.qjb
cmp my-app.com rebuilt/my-app.com
mkdir 'standalone test'
cp rebuilt/my-app.com 'standalone test/renamed tool.com'
cp rebuilt/input.txt 'standalone test/input.txt'
(cd 'standalone test' && './renamed tool.com' -s input.txt -o result.txt)
cmp rebuilt/external.txt 'standalone test/result.txt'
cat 'standalone test/result.txt'
```

For your own trusted application, copy the example to a new source directory, edit the entry and replace `example` and `--entry` above. Omit the two comparisons against the stock application when you change the source. Keep generated files and the npm input folder outside the source directory. The kit provides only the locked Commander 15.0.0 archive and registry metadata. The tools verify them and collect the dependency closure locally. They do not resolve arbitrary npm versions. Only supply the matching, verified `app-host.com` to the compiler.

## Limits and known differences

- Maximum QJB size is 16 MiB. Use the ASCII ZIP STORE subset, default app metadata, empty requirements and an `.mjs` or `.cjs` entry. Packages are unsigned. CRC and SHA-256 check consistency, not authorship. Keep packages unchanged while running.
- Linux uses shell dispatch and the embedded APE loader. Standard utilities including gzip, dd, mkdir, mv, chmod and uname must be available. Keep the private loader cache writable and executable. WSL can route MZ files to Windows. Prefix the commands with `bash` there. Native execve and zero auxiliary files are outside this preview.
- The event loop uses IPv4 loopback even offline. With loopback disabled startup can fail with `code=26`. External network access is unnecessary.
- The module store supports ESM, CommonJS and JSON within the tested subset. Ordinary `node:fs` paths access host files. Full resource VFS access via mount URLs, standalone Clack, Windows Legacy, ARM64 and macOS qualification are deferred.
- Known P2 difference from Node 24.21.0 after deleting a default-export ESM entry from `require.cache`: Qaplet reuses the wrapper while Node recreates it. Both retain the default export and evaluate the module once.
- Preserve all accompanying notices when redistributing applications. No signed build attestation. Upstream libc source correspondence remains unproven. Stable release qualification is incomplete. Extended endurance, soak and full benchmarks are deferred.

## 回滚与使用边界

解压到新目录并保留旧版。回滚时切回完整旧目录，避免混用宿主、工具和包。单文件指运行时只需一个应用文件，分发时仍须保留适用许可与版权材料。只运行可信应用。Windows x64 和 Linux x64 使用相同字节，Linux 需启用本机 IPv4 回环并允许加载器缓存。当前仅支持不超过 16 MiB 的 ASCII STORE 包及 `.mjs`、`.cjs` 入口。完整资源 VFS、Clack 独立应用、Windows Legacy 与默认导出包装对象 P2 差异延后处理。
