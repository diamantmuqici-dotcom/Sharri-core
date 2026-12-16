# SharriCore ERP 2026

**SHARRI QT SHPK · ONE PLATFORM. TOTAL BUSINESS CONTROL.**

This repository was a one-file README at the start of this work. It now contains an early, local-first application foundation—not a production-ready ERP. Rust/Cargo are not installed in the development environment. The working implementation currently uses Node.js 22's built-in SQLite API so it can run and be tested here; the requested Rust/Tauri architecture remains a target, not a delivered capability.

## Run locally

Requirements: Node.js >=22.12 and npm. Electron/electron-builder are pinned development dependencies for desktop packaging.

```sh
npm test
npm start
```

Open `http://localhost:3000`. The first-run owner enrollment should only be performed by an authorized operator on a trusted local machine. Default data directory is `./data`; override using `SHARRICORE_DATA_DIR`. This data directory contains business information and must be protected and backed up. Do not expose this prototype to a public network.

Current implemented foundation:
- Albanian-language responsive application shell and local-first SQLite persistence.
- First-owner enrollment guard, scrypt password hashing, expiring server-revocable sessions, basic audit events, an in-memory login throttle, and owner-managed user creation/deactivation plus password change. Role checks protect selected operations only; this is not complete RBAC.
- Product catalog with integer-cent EUR prices, unique SKU/barcode, and stock quantity.
- Atomic POS sale creation, stock reduction, and balanced basic debit/credit journal lines.
- Read-only *manifest metadata* recording for an administrator-supplied export; it does not access or inspect Rikont installations or source databases.

A packaged Electron desktop shell and GitHub Actions release workflow are included for Windows x64 NSIS EXE, Linux x64 AppImage/DEB, and macOS x64/arm64 DMG. The workflow emits unsigned artifacts; it has not yet passed on GitHub, and this sandbox could not download a required build artifact because of a TLS certificate error. No Android/iOS client or APK/IPA workflow exists. See [docs/RELEASES.md](docs/RELEASES.md). The Rust domain crate in `rust-core/` is independent and not integrated into this runtime; Cargo is absent here. Limitations remain extensive: no MFA/Argon2id, only partial authorization, no CSRF defense, no trusted-device/network management, plaintext SQLite, no fiscalization, no legally approved accounting, no complete Rikont migration, no verified backup/restore, no offline synchronization, no mobile apps, and no production hardening. Do not use for live company operations.

## Repository assessment and engineering record

See [docs/ASSESSMENT.md](docs/ASSESSMENT.md) for initial inspection, architecture and implementation matrix; [docs/RESEARCH.md](docs/RESEARCH.md) for sourced public research and limits; [docs/SECURITY.md](docs/SECURITY.md) for known security boundaries; and [docs/ADMIN-SQ.md](docs/ADMIN-SQ.md) for Albanian operator notes.
