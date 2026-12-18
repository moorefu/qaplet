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
