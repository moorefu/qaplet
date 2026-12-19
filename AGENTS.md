## Project Purpose and Authorized Engineering Scope

Qaplet is an open-source portable JavaScript runtime and application distribution platform based on Bellard QuickJS and Cosmopolitan Libc.

The project focuses on runtime correctness, cross-platform compatibility, application packaging, memory safety, resource lifecycle management, and reproducible software delivery.

Authorized engineering activities include:

- Developing and maintaining the Qaplet repository.
- Integrating and updating upstream dependencies.
- Reviewing upstream security fixes and implementing defensive regressions.
- Testing runtime behavior, memory ownership, resource limits, and public APIs.
- Running controlled local, virtualized, and project-owned CI tests.
- Validating software supply-chain integrity and release artifacts.

Security-related testing must remain within authorized project environments and focus on identifying, preventing, and remediating defects.

Do not develop weaponized exploits, access unauthorized systems, or perform unrelated offensive security activities.

If a task encounters an authorization ambiguity or safety restriction, preserve the current work, record the blocker, and request appropriate clarification or review. Do not attempt to circumvent safeguards.

## Agent skills

### Issue tracker

Issues and specs are tracked as local Markdown files under `.scratch/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Use the five default triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

Use a single-context layout: root `GLOSSARY.md` and `docs/adr/`. See `docs/agents/domain.md`.

### Local validation

Build artifacts and SDK distributions on Ubuntu; other platforms validate supplied artifacts and SDKs. Keep reusable inputs and build caches under the repository-root `.cache/`.

Before environment diagnosis, compiler selection, cache layout changes, or CI changes, read `docs/development.md` for execution-context evidence, the local check entry point, and CI failure triage.

### CI verification

Verification cost should be proportional to change impact and delivery stage. Development checks must disclose their scope. Qualification requires independently verified evidence for all required contracts. Short runs cannot substitute for endurance evidence.

Use [ADR 0015](docs/adr/0015-ci-verification-scope.md) and the [CI guide](docs/development/ci.md) when changing selection, execution or replay. Keep the required build and preserve explicit qualification escalation.

### Review

Before dispatching Standards/Spec reviews, generate and verify separate axis packets. See `docs/agents/review.md`.

## Minimal Native Core and Embedded JavaScript Builtins

**Minimal Native Core · JavaScript First · Composable Primitives · Single File by Default**

- Implement public API behavior in embedded JavaScript by default.
  Keep overloads, validation order, error presentation, callback and
  Promise adaptation, stream composition and portable policy in JS.
- Reuse private primitives first. Justify new native operations with a
  platform dependency, runtime invariant, mature native library or
  measured bottleneck. Record the alternative and the evidence.
- Enforce handle ownership, bounds, permissions, resource limits,
  cancellation and teardown in native code. Keep QuickJS values on
  the owning runtime thread. Release resources exactly once.
- Inject only declared services into trusted factories. Keep private
  bindings inaccessible to application modules and global objects.
- Prefer bounded bulk operations. Document buffer lifetime, partial
  results, errors and blocking behavior. Benchmark performance claims.
- Preserve offline single-file distribution, host configuration and
  the public Embed SDK ABI. Keep generated inputs deterministic and
  verify them from source. Never hand-edit generated payloads.
- Test public behavior in real QuickJS and on affected target hosts.
  Track registration, compatibility and executed evidence separately.
- Prefer focused local validation and existing CI tiers. Build shared
  artifacts once on Ubuntu, verify their identities on consuming hosts,
  and retain distinct platform evidence. Keep long tests opt-in.

See [ADR 0014](docs/adr/0014-embedded-builtins.md) for the decision and native operation review template.

### Performance and ownership

- Reduce native/JS crossings first. Batch work within the owner's fairness,
  byte and latency budgets. Avoid redundant Promises, microtasks, buffers
  and transient objects. Preserve observable ordering and backpressure.
- Keep safety copies at asynchronous and mutable boundaries. Zero-copy
  proposals need measured benefit and an explicit lifetime contract for
  mutation, cancellation, close, late completion and runtime destruction.
- Preserve protocol semantics and resource accounting. Benchmark against
  identical inputs and report failed or inconclusive comparisons.
  See [ADR 0018](docs/adr/0018-network-buffer-lifetime.md).
