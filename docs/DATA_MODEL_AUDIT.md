# Data model audit

## Existing tables (before CSV-import extension)

- `users`: username, display name, scrypt hash, one role string, active flag.
- `sessions`: token hash, user FK, expiry.
- `products`: unique SKU, optional unique barcode, name, integer price cents, one global integer stock.
- `sales` and `sale_items`: receipt, integer total, product/quantity/unit price.
- `journal_entries` and `journal_lines`: source ref and debit/credit cents.
- `audit_events`: actor/action/details/time.
- `migration_jobs`: source label, status and caller-provided manifest.

## Added by this change

- `customers`, `suppliers`: basic names, optional tax ID, email, phone.
- `import_jobs`: category/source label/actual submitted CSV text SHA-256/status/summary manifest.
- `import_staging`: valid mapped row payload only while awaiting commit; conflict/error outcomes and one row key per source row.
- `import_mappings`: source job+row/category/source key to destination table ID.

The import tables are created additively with `CREATE TABLE IF NOT EXISTS`; no existing columns or records are rewritten. `foreign_keys=ON` is enabled. Import commit runs inside an immediate transaction. Successful mapped row payloads are cleared, while the source hash, summary and target mapping remain.

## Additional ledger and inventory tables added on the active branch

- `schema_migrations`: additive version/name/applied-at records (legacy baseline plus accounting and stock movement stages).
- `accounts`: active chart accounts with type and normal balance side.
- `financial_periods`: named date ranges with open/locked status.
- `ledger_entries`, `ledger_lines`: posted immutable integer-cent double-entry documents; reversing entry links preserve correction history.
- `stock_movements`: append-only signed quantity events with reason, source, actor and timestamp.
- `goods_receipts`, `goods_receipt_lines`: unique numbered, dated goods receipts linked to products/suppliers and a ledger posting. A receipt is recorded as inventory debit / GRNI credit, not as a supplier invoice or payment.

The additive migration record currently notes v1 legacy baseline, v2 ledger/periods, v3 stock movements and v4 goods receipts. Existing data is left in place.

New POS writes now create both legacy journal rows and a new-ledger cash/revenue entry in the same SQLite transaction; they also record an inventory-out movement. Existing POS data is deliberately not fabricated/backfilled.

## Risks and required future migrations

There is no migration-version table. Fresh and existing installs rely on additive `CREATE TABLE IF NOT EXISTS`, which is not sufficient for future column changes. The current user role string is not normalized into permissions. Product stock is a single quantity without movement ledger or warehouse. Journal entries lack organization, period, tax, posting status, currency, reversal, account FK, immutable posting controls and a database-level balanced-entry constraint. Sales have no customer, tax breakdown, payments, cost basis or discount rows. Audit history is not tamper-evident. Import retention has no cleanup policy and staged valid customer/product data is plaintext until commit/cleanup.

Before production, define versioned transactional schema migrations, safely copy/backup deployed SQLite DBs, verify table and financial totals, and test rollback on a copy. Never retrofit schema by dropping/recreating the user's business database.
