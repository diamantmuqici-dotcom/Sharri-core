# Dependency audit

**Reviewed:** 16 December 2026.

## Runtime/build stack

| Component | Declared | Role | Concern |
|---|---|---|---|
| Node.js | `>=22.12` | HTTP API and built-in `node:sqlite` | Node SQLite is still marked experimental by this runtime. Pin/test exact supported LTS releases before production. |
| Electron | `45.7.0` | Windows/macOS/Linux shell | Bundles Chromium/Node; security update cadence and platform signing matter. |
| electron-builder | `26.18.0` | Desktop packaging | Build-time only; native platform build and artifact checks are required. |
| Rust | std-only in `rust-core` | Unintegrated arithmetic/domain example | No `rustc`/`cargo` in sandbox. No Cargo dependency graph exists. |
| Frontend | browser platform only | Static UI | No TypeScript, bundler, UI framework, charting or frontend test library. |
| SQLite | Node built-in module | Local persistence | Plaintext database, inline schema, no tested backup/migrations. |

## Supply-chain findings

`package-lock.json` pins the npm dependency tree, and root `overrides` pin transitive `glob`, `minimatch`, `semver`, and `tar`. `npm audit --audit-level=moderate` completed on 16 December 2026 with 0 reported vulnerabilities. Re-run after every dependency/lockfile change; this is a registry advisory snapshot, not proof of safety. CI currently installs scripts including Electron's binary acquisition step; package provenance and signatures should be assessed before production release.

The current GitHub workflow uses version tags to publish unsigned desktop artifacts. Signing secrets are not present and should not be added to chat or committed. Review third-party GitHub Actions, pin them to immutable commit SHAs for a hardened release pipeline, and generate provenance/SBOM before public release.

## Recommended dependency posture

Prefer fewer, mature dependencies. Do not add SQLCipher until the chosen Node/Rust adapter and Windows/macOS/Linux build matrix has been tested. Prefer Rust domain/database integration after toolchain availability rather than adding two parallel data layers. Keep the frontend local in desktop distribution; no remote font loads are needed. Run `npm ci`, `npm audit`, Rust `cargo audit` (when installed), license review, and build reproducibility checks in CI.
