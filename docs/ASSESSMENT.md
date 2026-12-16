# Initial architecture and repository assessment

## Baseline inspection

At branch start, the repository contained only `README.md` (14 bytes), with no source, package/dependency manifest, tests, migrations, schema, CI, build/release configuration, or documentation. HEAD was the supplied base commit `9d79e77`. `node v22.22.3`, npm 10.9.2 and Python 3.11 were present; `rustc` and `cargo` were absent. No application or Rikont installation is available to inspect in this Linux workspace. This is a bounded initial inspection, not a claim of checking a Windows target computer.

## Current architecture

A minimal Node HTTP server hosts a static Albanian interface and JSON API. Node's built-in `node:sqlite` stores users, sessions, products, sales, sale items, accounting journal lines, audit events and migration manifest records. One SQLite transaction covers sale, stock updates and balanced journal rows. Currency uses integer cents. A new standalone, dependency-free Rust domain kernel (`rust-core/`) models checked minor-unit arithmetic and a validated cash-sale journal with unit tests, but is not yet linked to this Node runtime; Cargo is unavailable here, so Rust compilation/tests remain unverified. No external runtime dependencies. The frontend is plain HTML/CSS/JavaScript; no Tauri shell, Rust core, OpenAPI spec, migration framework, PostgreSQL adapter or deployment topology exists yet.

## Database/data design notes

SQLite schema uses foreign keys and basic uniqueness/check constraints. A session stores a hash of its bearer token; source password is scrypt-hashed. Products have unique SKU/barcode, non-negative integer stock and integer-cent price. Sales and their two-line cash/revenue journal are append-like but have no posting locks, periods, tax details, account catalog, reversals or immutable tamper-evident chain. Audit events are mutable by any process with direct file access and do not yet capture IP/device/context. Schema changes are currently inline `CREATE TABLE IF NOT EXISTS`, not versioned migrations. SQLite file is not encrypted and has no verified backup process.

## Security assessment

Useful starter controls: owner enrollment is one-time and no arbitrary first login can claim it; enrollment asks for a 12-character minimum; password verification uses timing-safe comparison; sessions are random, hashed in storage, expire after 8 hours, and are server-revocable; SQL values are parameterized. Important launch blockers: scrypt instead of required Argon2id, no MFA/passkeys, no RBAC enforcement, a basic in-memory per-remote-address login throttle (not distributed and reset on restart), no CSRF defense for browser bearer token storage (localStorage), no secure cookies, no TLS termination, no trusted proxy/IP or device validation, no session inventory, only minimal browser security headers (no CSP), no encryption-at-rest, no secret/key handling, no audit integrity controls, and no threat modeling/penetration assessment. Do not expose to a public network or use for sensitive production records.

## Implementation matrix

| Area | Status | Evidence / boundary |
|---|---|---|
| App launches, local database | Implemented; tested | `npm start`, built-in SQLite |
| Owner enrollment/login | Partial; tested | Single local owner flow; not production auth |
| Products/barcode field | Partial; tested | CRUD creation/list; keyboard scanner in POS only |
| POS | Partial; tested | Local cash-default sale, stock decrement, balanced basic journal |
| Accounting | Not production-ready | One journal pattern; no general ledger/reporting/tax/account periods |
| Rikont discovery | Not implemented | No safe general-purpose detection; metadata manifest only |
| Rikont migration/import | Not implemented | No vendor schema/export access; source untouched by code |
| Authorization/roles/admin | Partial | Owner can create/deactivate users, change own password, and role gates protect account management, product creation and POS; module-wide least-privilege authorization remains incomplete |
| Trusted IP/device/MFA | Not implemented | No controls; never infer IP from client |
| ATK fiscalization | Blocked | No certification, official API contract, credentials or approval |
| Inventory/warehouse | Partial | Single product stock integer; no warehouses/movements |
| Backup/restore | Not implemented | SQLite durability only; no verified backup |
| Offline synchronization | Not implemented | Local-only, no queue/replication |
| Mobile/desktop installers | Not implemented | No Tauri/mobile project or release toolchain |
| Multi-language | Not implemented | Albanian UI, no locale framework |
| Automated tests | Partial | Single integration scenario validates enrollment, login, sale, stock and balanced journal |
| Reports/HR/purchasing/production | Not implemented | No routes or data model |

## Dependencies and known issues

No npm package dependencies. Runtime depends on Node 22's experimental `node:sqlite` API and may change across Node releases. Fonts use a system stack; no remote font fetch. Error diagnostics may be surfaced in development mode. The app runs without TLS, and deployment security is not configured. The test is single-process, no parallel database tests, no migrations/fixtures strategy, no lint/typecheck/accessibility/browser automation.

## Proposed architecture and migration feasibility

Adopt a Rust domain core with decimal-safe money/newtypes, typed errors, explicit authorization, audited application commands and PostgreSQL/SQLite adapters; use Tauri for signed desktop shell, TypeScript/React for UI, OpenAPI service boundaries and platform-native secure storage for mobile. Introduce versioned SQL migrations, tenant/org boundaries, append-only journal and stock ledgers, idempotent commands, backup/restore drills and CI across OS targets. Keep fiscal provider behind a versioned adapter gated by ATK approval and certification.

Migration feasibility is unknown until the customer-authorized Rikont product/version, database engine/schema, supported vendor export, backup and sample export are obtained. A migration utility should initially consume an explicit read-only export, hash input files, produce an inventory manifest, validate and dry-run; never guess schemas, probe private folders, bypass license controls or write to the original system. Define mappings and reconciliation for each actual supported export with the vendor/customer. Current app only records the supplied manifest metadata; no migration has occurred.
