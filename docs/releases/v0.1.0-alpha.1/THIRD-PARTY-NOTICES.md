# Third-party notices for Qaplet v0.1.0-alpha.1

Keep this file with [licenses](licenses/), the [source guide](SOURCES.md), [source inventory](SOURCES.json) and [SBOM](SBOM.json). Keep the original notices inside the SDK and example packages as well. Qaplet's own MIT license covers its own work. Third-party authors retain their respective rights.

## CLI and Embed SDK ABI 1

Both SDK archives, `sdk/lib/libqaplet.a` for x86_64 and `sdk/lib/.aarch64/libqaplet.a` for AArch64, use the following source inputs. The CLI and the SDK's linked programs consume these archives.

| Input | Use and accompanying terms |
| --- | --- |
| Bellard QuickJS at `1cbb32a0b5d235b04cfffb55889958b4ea147fed` | Engine with 15 ordered Qaplet patches. [MIT](licenses/QuickJS.txt) and [individual notices](licenses/QuickJS-headers.txt), including dtoa and the regular expression and Unicode code. |
| cjs-module-lexer 2.1.1 | Embedded JavaScript lexer. [MIT](licenses/cjs-module-lexer.txt) and the [Acorn identifier excerpt](licenses/Acorn.txt) under MIT. |
| Node.js v24.21.0 | Adapted lexical path implementation. [Original path.js grant](licenses/Node-path.txt) and [Node.js license bundle](licenses/Node.txt). The additional notices in that bundle belong to the upstream distribution. |
| whatwg-url 17.1.2, tr46 6.0.0, punycode 2.3.1 | Selected private URL parser modules under MIT. [URL and Unicode notices](licenses/Node-URL.txt) include the Unicode 17 data headers and Unicode License v3. |

The URL notice bundle also preserves the upstream audit copies for webidl-conversions 8.0.1 and @exodus/bytes 1.15.1. Qaplet supplies the wrappers and byte adapters used by its derived parser. Those two original packages are outside the embedded dependency graph.

## Linked programs and startup helpers

The CLI and linked SDK programs use the [Cosmopolitan notices](licenses/Cosmopolitan-notices.txt). This file preserves the copyright and license strings from the selected x86_64 and AArch64 objects in Cosmopolitan 5.1.0 asset `880037446`. The selection comes from earlier preview maps. See [coverage and remaining checks](SOURCES.md#coverage-and-remaining-checks) for the limits of that evidence.

- The x86_64 startup object carries the Cosmopolitan grant. The AArch64 selection includes the compiler_rt University of Illinois/NCSA terms. Keep both with a combined APE.
- The shared strings identify zlib 1.2.13, puff, Cosmopolitan fexecve, \*NSYNC, Smoothsort, OpenBSD Strings, Optimized Routines, libelftc demangle, FreeBSD libm, fdlibm, Musl libc, gdtoa, OpenBSD Sorting and Chromium. The [Apache 2.0 terms](licenses/Apache-2.0.txt) accompany the \*NSYNC attribution. A [Sun math notice](licenses/Sun-math-reference.txt) is included for reference. Its source is identified in the inventory.
- The upstream [demangler](licenses/demangle-BSD2.txt) and [qsort](licenses/qsort-BSD3.txt) headers include redistribution conditions and disclaimers. For the math routines see [atan2](licenses/atan2-Sun-FreeBSD.txt) and the [FreeBSD terms](licenses/LICENSE.freebsd.txt). The [Chromium](licenses/LICENSE.chromium.txt) and [zlib](licenses/zlib-LICENSE.txt) references differ in attribution. See [SOURCES.md](SOURCES.md) for the unresolved mapping.
- The [ISC license](licenses/APE-helpers.txt) and [file headers](licenses/APE-headers.txt) cover the locked loader and host tool sources. The AArch64 Linux loader is built from the locked sources. The Apple Silicon loader source matches the ZIP's `ape-m1.c`. The prebuilt x86_64 helpers have separate binary identities.
- [HACL* MIT notice](licenses/HACL.txt) accompanies the host packer sources used in production. The SDK carries this notice in `ape-helper-notices/`. The host packer runs during the build.

## File examples

The following MIT grants travel with the example dependencies. Versions are explicit selections from the original package archives. The table gives direct package dependencies, including shared edges.

| Package and license | Direct dependencies |
| --- | --- |
| [commander 15.0.0](licenses/npm/commander-15.0.0.txt) | None |
| [@clack/prompts 1.8.1](licenses/npm/clack-prompts-1.8.1.txt) | @clack/core, fast-string-width, fast-wrap-ansi, sisteransi |
| [@clack/core 1.5.1](licenses/npm/clack-core-1.5.1.txt) | fast-wrap-ansi, sisteransi |
| [fast-wrap-ansi 0.2.0](licenses/npm/fast-wrap-ansi-0.2.0.txt) | fast-string-width |
| [fast-string-width 3.0.2](licenses/npm/fast-string-width-3.0.2.txt) | fast-string-truncated-width |
| [fast-string-truncated-width 3.0.2](licenses/npm/fast-string-truncated-width-3.0.2.txt) | None |
| [sisteransi 1.0.5](licenses/npm/sisteransi-1.0.5.txt) | None |

Commander and Clack run from application files. The C host examples consume the SDK's public API and the corresponding native link inputs.
