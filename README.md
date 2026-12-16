# SharriCore ERP 2026

**SHARRI QT SHPK · ONE PLATFORM. TOTAL BUSINESS CONTROL.**

Local-first desktop and web ERP foundation for SHARRI QT SHPK. Version 0.3.0. This is an early application foundation, not a certified production ERP. The standalone Rust crate in `rust-core/` is still not wired into the running Node.js runtime.

## Run locally

Requirements: Node.js >= 22.12 and npm. Electron/electron-builder are pinned development dependencies for desktop packaging.

```sh
npm test
npm start
```

Open `http://127.0.0.1:3000`. The API binds loopback only by default. Set `HOST=0.0.0.0` only behind a trusted network/reverse proxy. Default data directory is `./data`; override with `SHARRICORE_DATA_DIR`. Business date calculations use `SHARRICORE_TZ` (default `Europe/Belgrade`). The first-run owner enrollment is unauthenticated by design and must happen on a trusted local machine. Back up the data directory; SQLite is plaintext and WAL is not a backup policy.

## Implemented in 0.3.0

- Albanian-language UI shell, responsive layout, POS catalogue/search, editable cart quantities, clear cart, idempotent checkout (no duplicate sale on retry/double click).
- Async scrypt password hashing, timing-equalised login for unknown users, case-insensitive usernames, bounded login throttle, expired-session pruning, revocable expiring bearer sessions, owner-managed users and password change.
- Security gates: loopback-only default bind, Host and Origin validation, mandatory `application/json` for mutating API calls, CSP and frame/content-type headers, buffer-safe UTF-8 request bodies, path-traversal-safe static serving.
- Product catalog with integer-cent EUR prices, optional cost, unique SKU/barcode, weighted-average cost updated on goods receipts.
- Atomic POS sales with merged duplicate lines, guarded stock decrement, opening stock movements, and double-entry postings: cash/sales plus COGS/inventory at weighted cost.
- Versioned-balance general ledger: seeded chart of accounts, balanced posting, immutable posted entries, reversal restricted to manual journals (system documents are voided in their module), reversal date input, unique reversal index, period overlap rejection and locked-period enforcement.
- Goods receipts: idempotent document number, Dr Inventory / Cr GRNI, weighted-average cost update, stock movement history, paginated listing with validated parameters.
- Stock adjustments with required reason and audit trail; movement history API and inventory UI with adjustment form and history viewer.
- Financial periods with create/lock/unlock UI (owner only), trial balance, profit & loss, manual journal posting, reversal via API/UI.
- CSV import preview/commit for products, customers and suppliers with SHA-256 confirmation, transactional duplicate/conflict checks, staging and mappings. Generic CSV only; not a certified RiKont adapter.
- POS/accounting/inventory/purchasing UI wiring for the above; password change form replaces prompt dialogs.
- Hardened Electron shell: loopback ephemeral port, sandboxed renderer, blocked new windows and in-window navigation to external origins, database close on quit.
- GitHub Actions desktop workflow: Node 24 verify/test/audit, Windows x64 NSIS EXE, Linux x64 tar.gz, macOS x64/arm64 DMG, tagged releases with checksums for all uploaded artifacts. Artifacts are unsigned.

## Known limitations

- No MFA/passkey, no Argon2id native dependency, no owner recovery, no full granular RBAC matrix (role checks cover selected operations only).
- SQLite and import staging are plaintext at rest; no encryption-at-rest or verified automated backup/restore workflow.
- No tax/VAT engine, no ATK fiscalization certification, no accounts receivable/payable settlement, no supplier invoice clearing of GRNI, no returns/credit notes, no purchase orders, no multi-warehouse logistics, no payroll/HR/fixed assets.
- No mobile client or APK/IPA workflow; PWA packaging not included.
- No real RiKont database/API adapter; only generic CSV import of new products/customers/suppliers.
- No signed Windows/macOS binaries; SmartScreen and Gatekeeper warnings are expected.
- No code signing, auto-update, or verified release provenance beyond GitHub release-attached checksums.

## Repository record

See `docs/ASSESSMENT.md`, `docs/SECURITY.md`, `docs/RELEASES.md` and `docs/ADMIN-SQ.md` for earlier background. Some audit files predate 0.3.0 and describe earlier boundaries; the README above is authoritative for the current version.
