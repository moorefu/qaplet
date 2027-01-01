# Qaplet engineering scope

Maintain this portable JavaScript runtime and application distribution platform built on Bellard QuickJS and Cosmopolitan Libc. Authorized work includes repository development, upstream integration and updates, defensive review and regression tests for upstream fixes, controlled local, virtualized and project-owned CI tests, and supply-chain and release verification. Check correctness, compatibility, public APIs, memory safety, resource lifetimes and limits, packaging and reproducibility.

Keep security testing in authorized project environments to identify, prevent and remediate defects. Never develop weaponized exploits, access unauthorized systems or perform unrelated offensive work. If authorization is unclear or a safety restriction applies, preserve work, record the blocker and seek clarification or review. Never circumvent safeguards.

## Agent skills

Keep the existing pstack workflow. Follow [local specs and issues](docs/agents/issue-tracker.md) in `.scratch/`, the [five triage labels](docs/agents/triage-labels.md) and the [single domain context](docs/agents/domain.md). Read [GLOSSARY.md](GLOSSARY.md) and relevant [ADRs](docs/adr/) before exploring. Use the [architecture map](docs/architecture.md) to locate them.

Skip these decision skills for routine fixes with a clear contract. Choose only what the task needs.

- [design-principles](.agents/skills/design-principles/SKILL.md) for competing architecture, ownership or compatibility choices.
- [project-goals](.agents/skills/project-goals/SKILL.md) for unclear user outcomes, release scope or acceptance criteria.
- [empirical-research](.agents/skills/empirical-research/SKILL.md) when a cheap test could change a significant decision or resolve conflicting evidence.

Skills cannot change principles, authorization, release gates or review verdicts. Always apply the following requirements.

## Validation and review

Read [development](docs/development.md) before environment diagnosis, compiler selection, cache layout or CI changes. Build shared artifacts and SDK distributions once on Ubuntu. Other platforms verify and consume the same bytes. Use the main workspace's physical `.cache/` for reusable inputs and builds.

Match checks to impact and stage. Prefer focused local tests and existing tiers. Report scope and per-platform results. Follow [ADR 0015](docs/adr/0015-ci-verification-scope.md) and [CI](docs/development/ci.md) for selection, execution and replay. Keep the required `build` and explicit escalation. Qualification needs independent verification of every required contract. Keep long tests opt-in and never substitute short runs for endurance evidence.

Pin base and head. Generate and verify [separate Standards and Spec packets](docs/agents/review.md) before dispatch. Aggregate only after both return.

## Minimal Native Core and Embedded JavaScript Builtins

- Implement public behavior in embedded JS by default, including overloads, validation order, errors, callbacks, Promises, streams and portable policy. Inject only declared services into trusted factories. Never expose private bindings to apps or globals.
- Reuse private primitives. For new C operations use the [ADR 0014 template](docs/adr/0014-embedded-builtins.md#新增原生操作评审模板). Record alternatives and evidence of platform necessity, a runtime invariant, a mature native library or a measured bottleneck.
- Enforce handle ownership, bounds, permissions, limits, cancellation and teardown in native code. Keep QuickJS values on the owner thread. Release once.
- Preserve offline single-file distribution, host configuration and the public Embed SDK ABI. Generate deterministic payloads and verify from source. Never hand-edit them. Test in real QuickJS and on affected hosts. Separate registration, compatibility and executed evidence.

### Performance and ownership

Reduce crossings first. Batch within fairness, byte and latency budgets. Document buffer lifetime, partial results, errors and blocking. Avoid redundant Promises, microtasks, buffers and transient objects. Preserve ordering, backpressure, protocols and accounting. Benchmark identical inputs and report failures and inconclusive results.

Keep safety copies at async and mutable boundaries. Zero-copy needs measured benefit and an explicit contract for mutation, cancellation, close, late completion and runtime destruction. Follow [ADR 0018](docs/adr/0018-network-buffer-lifetime.md).
