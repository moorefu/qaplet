# Qaplet v0.1.0-alpha.1 source guide

[SBOM.json](SBOM.json) describes the preview's declared inputs in CycloneDX 1.5 format. Its root version comes from `compat/matrix.json` and its Embed SDK ABI is 1. [SOURCES.json](SOURCES.json) provides input URLs, exact revisions, archive and member hashes, notice origins and SHA-256 values. [Third-party notices](THIRD-PARTY-NOTICES.md) links each component to the accompanying texts.

The dependency baseline is [Qaplet 001d2a39](https://github.com/moorefu/qaplet/tree/001d2a39aa6d96687b1011d151b2bef1cd3e794d). The preview version is a subsequent change. Consult the release record for the actual producer revision and the distribution checksums for output identities. SBOM hashes identify input archives or files as described on the components. They do not authenticate a publisher.

## Trace an input

1. Match `files` in the source inventory against the corresponding checkout. Use the pinned `toolchains/qaplet.lock.json` and its component manifests. Check the version, matrix and ABI against the producer. Check `qaplet:sources_sha256` in the SBOM against the complete source inventory and `notice_files` against the original bytes under `licenses/`.
2. For [QuickJS](https://github.com/bellard/quickjs/tree/1cbb32a0b5d235b04cfffb55889958b4ea147fed), match the Git tree, upstream and materialized source identities and ordered patch hashes in `quickjs`. Resolve patch paths below `third_party/quickjs/`. The source digests use the repository's file inventory convention. The SDK recipe in `scripts/sdk.py` compiles the five listed units with `-Os`, `-fwrapv`, `-D_GNU_SOURCE` and `CONFIG_VERSION` from the engine VERSION file. The producer log determines any additional flags.
3. For the JS compatibility layer, match `cjs_module_lexer`, `node_path` and `url` to their individual locks. The Acorn excerpt has no separate revision in the lexer. Compare the upstream entries in `third_party/node-url/derived-graph.json` with `embedded_inputs`. The retained Unicode comparison covers 9,262 mapping rows. It does not reproduce the published regular expressions or establish the origin of QuickJS's own compressed tables.
4. For Commander and Clack, use the seven exact archives in `examples`. Check SHA-256, SHA-512 integrity and each unpacked member against `toolchains/npm-m3.lock.json`. The Commander entry imports `commander`. Clack's CLI calls the entry module and wizard, which imports `@clack/prompts`. Neither application requires resolving fresh package versions.

## Native input boundaries

Identify the [Cosmopolitan release](https://github.com/jart/cosmopolitan/releases/tag/5.1.0) by asset ID **880037446**, 443,880,999 bytes and SHA-256 `5b315854a1700760dbb9bd4b0278e924b55cbc368d233cce429c7e6d0ea2ca69`. The tag and filename alone are ambiguous. The inventory records the original ZIP's two libcosmo.a archives, crt objects, x86_64 ape.o and loader inputs. The SDK's static archives contain Qaplet and engine objects. Native linkage occurs when producing executables.

| Input or output | Source boundary |
| --- | --- |
| `ape-x86_64.elf` | Official `bin/ape-x86_64.elf`, also a packer input. |
| `ape-aarch64.elf` | The portable producer builds start.S, loader.c, launch.S and systemcall.S from the [locked helper tree](https://github.com/jart/cosmopolitan/tree/3b5cef4ad7a0c6b5e7517491d97eaeae9565278c) with both link page settings at 65536. The same-named stock ELF cannot identify this output. |
| `ape-m1.c` | ZIP member and separately locked helper file with matching bytes. Passed to the packer with both ELF loaders. |
| Darwin helpers, if supplied | `ape-x86_64.macho` comes from the ZIP. `ape-aarch64.macho` uses the locked Zig 0.15.2 build of ape-m1.c. The separate helper recipe is in `toolchains/startup-loaders.lock.json`. Inclusion and platform coverage require the actual loader manifest. |
| Host packer | `scripts/ape_helpers.py` uses an alignment patch to apelink.c and includes HACL* code. Patch paths are relative to `third_party/ape-helpers/`. The compiler, packer, Zig, Node oracle and guest tools are outside the runtime package graph. |

## Coverage and remaining checks

The SBOM marks the assembly **incomplete**. No release approval, signed attestation or immutable mirror is asserted.

- **Native notices.** The historical reference is the earlier preview at `ac31d9dedbaa2a49d0cefe8fe930f0b0305e2231`. Its eight maps cover the CLI, host and two example programs on both CPUs. Each selected notice string was also located byte-for-byte in the locked ZIP member. The offsets, sizes and raw hashes in `native_notice_reference` allow independent extraction. These map hashes apply only to that historical selection. Compare both CPUs' final maps, linked objects, retained notices and packed executables before relying on the selection.
- **License coverage.** The source lock reports `libc_source.status = unproven`. The helper commit cannot establish the complete source or license mapping for libcosmo.a or the prebuilt x86_64 loaders. Most embedded strings give short attributions. In particular the demangler, FreeBSD libm, OpenBSD Sorting and Chromium entries lack their full BSD conditions and disclaimers. Confirm the matching originals for these and the other abbreviated grants. The Sun math reference is from the locked Zig archive. Its matching copyright line cannot prove fdlibm source equivalence. The Node bundle's additional licenses cannot establish the terms for the native objects.
- **Final distribution.** Reconcile the actual producer revision, flags, SDK ZIP members, CLI, loader variants, example files and notices with this inventory and the final SHA256SUMS. Include the project LICENSE and preserve nested package licenses. The three internal supply checksums alone do not cover the public distribution. Keep the source archives and evidence for the selected build.
