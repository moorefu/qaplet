# Changelog

## Unreleased

[`v0.2.0-alpha.2` Developer Experience Preview](docs/releases/v0.2.0-alpha.2/RELEASE-NOTES.md) is a local candidate. The native CLI packs, inspects, verifies and compiles offline. Try Commander, the standalone Clack wizard and Install Bootstrap with read-only package resources.

Work on `v0.1.0` stable continues separately. See the [release roadmap](docs/plans/qaplet-release-roadmap.md).

## [v0.2.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.2.0-alpha.1) · 2026-12-18

- `v0.2.0-alpha.1` ships [Portable Application Preview](docs/releases/v0.2.0-alpha.1/RELEASE-NOTES.md) with offline packing, inspection and verification, external QJB execution and standalone APE generation. Windows and Linux x64 run the same Commander application. Embed SDK ABI 1 remains unchanged.
- The Windows Node CLI accommodates pending console work during `execFile` ([#16](https://github.com/moorefu/qaplet/issues/16)). Readable synchronous NUL stdin supplies EOF. Write-only NUL stdin is rejected ([#17](https://github.com/moorefu/qaplet/issues/17)).

## [v0.1.0-alpha.1](https://github.com/moorefu/qaplet/releases/tag/v0.1.0-alpha.1) · Runtime Preview · 2026-12-17

- Run JavaScript files with the portable CLI. Use `run --compat=node` for the [Node.js subset](compat/matrix.json) and `capabilities --json` to inspect the installed runtime.
- Convert a file with Commander or create a configuration with Clack. Both examples include their dependencies.
- Embed JavaScript in C with Embed SDK ABI 1, public headers, static libraries for x86-64 and ARM64, and sample hosts.
- The [release ZIP](https://github.com/moorefu/qaplet/releases/download/v0.1.0-alpha.1/qaplet-0.1.0-alpha.1.zip) includes the CLI, two Linux loaders, SDK and example archives, integrity checks, licenses and a software bill of materials.

This first public preview runs trusted code with host access. Networking, native Node add-ons and standalone application packaging are outside its scope. See the [English](README.md) or [Chinese](README.zh-CN.md) guide for verification, installation and rollback.
