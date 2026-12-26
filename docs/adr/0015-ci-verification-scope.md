# 0015. Match verification cost to impact and delivery stage

Status — Accepted for development. Supersedes the development execution mapping in CI v2. No release decision is implied.

## Context

[PR #22](https://github.com/moorefu/qaplet/actions/runs/50212645205) spent about 137 minutes on the critical path. The slowest native host ran for about 55 minutes. Guest work began only after the native matrix finished. Two gaps of 32:44 and 17:08 in Replay include other preparation and readback steps. They cannot establish the cost of any individual function.

## Decision

Verification cost should be proportional to change impact and delivery stage. Development checks must disclose their scope. Qualification requires independently verified evidence for all required contracts. Short runs cannot substitute for endurance evidence.

- Keep one required `build` and recompute the event plan at the gate. Include run, attempt, tested tree, input identities, versioned scope and selected platform matrix. A changed verifier, shared resource owner, unknown impact, ABI or lock requires Qualification. Missing identity blocks admission.
- Use one Ubuntu producer for the native consumers and parallel environment variants. Each native target owns its startup. Linux x64 also owns the canonical contracts and negative executions. The final build recomputes both matrices and reads the original evidence independently. Verify the measured page size, original bytes and independent readback under [ADR 0020](0020-arm64-page-variant.md). The selected producer runs after acquisition in a new network namespace as a non-root user. Publish after that worker exits. Keep the separate offline rebuild and Windows offline trial identities.

The producer supplies Build A. An independent Ubuntu worker receives the locked compiler archive and the original products, never intermediate objects. It builds B while consumers execute. Qualification requires both namespace records, command traces, unchanged recipes, all six Core files, both helpers and the original SDK distributions with complete package verification. The SDK comparison joins at the gate and is replayed at assembly. A missing original blocks acceptance. Input refusal probes are engineering tests of the real supplier.

A manual single environment observation has no native rows and cannot satisfy Qualification. The deep guest observation verifies the 64 KiB system only. The paired page requirement still applies to Integration with pages and to Qualification. Shared EventEmitter, Buffer, Duplex and stream composition JavaScript suites run on Linux x64. Native handle, numeric profile, stream I/O, process and terminal assertions remain target-specific.
- The two primary hosts exercise general behavior. Additional hosts cover ISA, loader, ABI and OS differences during development. Continuous 1000 lifecycle and mixed 100 remain mandatory on applicable qualification targets. Never join short processes to claim continuous coverage.
- Manual performance and stability measurements are observations unless independently accepted by the applicable release contract. Cached inputs cannot supply a verdict.

## Consequences

Development Full cannot grant complete qualification. A missing selected result, cancelled job, unexpected origin or inconsistent summary fails its gate. Benchmark and extended endurance remain explicit. See [the execution matrix and fallback](../development/ci.md). A release always needs a separate authorization.

## Environment scope

[ADR 0020](0020-arm64-page-variant.md) assigns full product contracts to
native targets. Qualification requires the independently verified page
variant and native continuous workloads. Integration can select the same
variant explicitly. Measure each applicable image on the missing 64 KiB kernel. When a native machine reports 64 KiB, independently
read its deep probe and the 4 KiB startup and I/O originals. Qualification
also compares the original Linux stream and DAC fixtures on the native
Linux x64 consumer. A Windows offline receipt depends on its own selected
supply and measured firewall state. The network, combined application and CLI
checks remain required in the Qualification consumer and final readback.
