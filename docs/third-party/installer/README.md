# Optional Installer third-party notices

Keep this directory with the base Qaplet and Cosmopolitan notices when distributing an Installer-enabled CLI, host or application built from that host. This supplement covers the archive and compression dependencies selected by `scripts/qjb_preview.py build --installer`. The [CycloneDX inventory](SBOM.json) records their inputs, static libraries and dependencies. Other runtime components, the SDK and application payloads are outside its scope.

| Component | Use in the Installer | Notices |
| --- | --- | --- |
| libarchive 3.8.11 | ZIP and TAR reading | [File notices and distribution terms](libarchive-3.8.11-NOTICES.txt) · [Unicode data](Unicode-LICENSE.txt) |
| XZ Utils 5.8.5 | Single-threaded liblzma decoding | [0BSD and credits](xz-5.8.5-liblzma-NOTICES.txt) |
| Cosmopolitan 5.1.0 zlib | gzip compression and decompression, ZIP Deflate and CRC | [Linked credits and header notices](Cosmopolitan-zlib-NOTICES.txt) · [zlib and Chromium terms](zlib-LICENSE.txt) · [Chromium reference](LICENSE.chromium.txt) |

## What the notices cover

The file lists cover the full static library build. The recipe in `scripts/installer_deps.py` narrows libarchive’s writer registry and redirects allocation and zlib initialization through Qaplet hooks. Most libarchive files use two-clause BSD terms. The notices also preserve the UC Regents terms in `archive_entry.c`, the NetBSD notices, public-domain PPMd credits and the disabled OpenBSD fallback. The liblzma selection includes shared XZ code under 0BSD. It excludes XZ command-line tools, GNU getopt and shell scripts.

The linked composition table in `archive_string.c` comes from `archive_string_composition.h`, which credits [UnicodeData 6.0.0](https://www.unicode.org/Public/6.0.0/ucd/UnicodeData.txt). The accompanying Unicode License v3 is the project’s pinned copy of the [Unicode data license](https://www.unicode.org/license.txt). The libarchive tarball supplies no separate historical Unicode license.

Cosmopolitan supplies zlib through its prebuilt `libcosmo.a`. Its header reports **1.2.11** and its embedded credit reports **1.2.13**. The SBOM identifies the provider by the Cosmocc release and hashes. The release tag does not establish the exact source of those prebuilt objects. The two Chromium license references and the linked credit also differ in attribution. Keep all three.

## Checking a build

The reference build used Qaplet `1b03f8396d65dded3166338fa6bb9e8a606baa19`. Both `app-host.com` and `qaplet.com` selected 19 libarchive and 20 liblzma members on each of x86_64 and AArch64. Linkers may discard sections within these members. The builder embeds the host in `qaplet-one.com`.

Notice hashes use the UTF-8 files with LF line endings as stored in Git. Use those bytes when copying the notices into a distribution.

For a new build, compare `logs/installer.json` with `toolchains/installer-deps.lock.json` and the SBOM recipe digest. Check the provider against `toolchains/cosmocc.lock.json`. Compare the archive selection in all four `logs/*.map` files with the SBOM and inspect the output sections for the zlib symbols and composition table. Recheck file notices when the inputs, build recipe or selected members change.
