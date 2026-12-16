# Architecture audit

**Checked:** 16 December 2026.

## Current topology

The live application is a CommonJS Node.js 22 HTTP server with built-in experimental `node:sqlite`, a single static HTML/CSS/JavaScript page, and an optional Electron shell. In desktop mode Electron imports the same server module and binds an ephemeral loopback port. In web-development mode the server binds all interfaces for preview access. Electron renderer security is configured with context isolation, sandbox, no Node integration and denied popup windows.

There is no Tauri configuration, Rust command bridge, frontend TypeScript build, PostgreSQL adapter, OpenAPI contract, background-worker queue, synchronization protocol or mobile application. The standalone Rust crate is not linked to runtime paths. Therefore Rust is not the current source of truth for financial or data operations.

## Trust and data path

Browser form values are untrusted. Most SQL calls are parameterized. Backend login returns a bearer token stored in browser localStorage; requests include it in Authorization. The API stores a SHA-256 hash of the token with expiry. Password hashing is Node scrypt, not Argon2id. Owner checks guard selected admin/import endpoints; role enforcement is partial and incomplete. SQLite is plaintext on disk.

The POS path creates a sale, reduces product stock and writes a debit-cash/credit-sales journal in one `BEGIN IMMEDIATE` transaction. It does not calculate tax, receivables, inventory cost, COGS, fiscal receipt, or account-period rules. This is a testable starter posting pattern, not a general ledger.

The authorized CSV import path is a staged boundary: an owner submits the export content; SHA-256 and a manifest summary are recorded; a mapping/validation preview occurs before writes; only valid rows are staged; commit requires the preview hash; conflicts are rechecked in a transaction; source-to-new-record mapping and audit rows are written. It is additive-only and does not contact or mutate RiKont. Raw staging payload is cleared after successful commit. A failed/uncommitted preview may retain valid mapped values in local staging; data retention/encryption and cleanup policy remain production blockers.

## Architecture evolution recommendation

Do not replace Electron or current tables in one destructive step. First ensure verified database backup and restore, define versioned schema migrations, then move domain operations behind typed Rust use-cases and a SQLite repository. Keep legacy HTTP/API behavior behind adapter tests until the new command bridge covers equivalent workflows. Use explicit Tauri capabilities and narrow command allowlists. Frontend must not compute trusted financial amounts. When the Rust toolchain and crate registry access are available, integrate Rust workspace tests in CI before making it a release prerequisite.

A production redesign should separate:

1. Domain: typed Money, journals, stock ledger, invoice state machines and import mapping.
2. Application: authorized, transactional use cases and idempotency.
3. Infrastructure: SQLite/PostgreSQL repository, filesystem, backup, OS key store.
4. Presentation: localized UI, forms, accessible tables and charts.

Current inline schema and one large server file are explicitly interim architecture.
