# Accounting and inventory foundation added on the active branch

This implementation adds a live API/UI-backed local ledger and stock movement foundation. It does **not** turn the application into a complete or legally ready ERP.

## Accounting delivered

- Additive schema versions 1–3 are recorded in `schema_migrations`; no existing records or tables are reset.
- An idempotently seeded starter chart of accounts uses integer cents and normal-side classification.
- Authenticated chart, journal, trial balance, profit-and-loss, journal history and financial-period endpoints.
- Owner/finance/accountant role checks on posting and account creation; owner-only period management.
- Journal lines validate account status, mutually exclusive positive debit/credit values, finite safe integer totals and balance equality.
- Posting rechecks period status inside an immediate transaction.
- Posted ledger documents and lines are guarded against update/delete; corrections create a reversing entry.
- New POS sales now create their cash/revenue ledger posting in the same transaction as the sale, stock decrement and legacy POS journal records.
- Accounting UI supports manual two-line posting, trial balance, P&L, period creation, journal history and reversal action.

## Inventory delivered

- An append-only `stock_movements` table and chronological product movement endpoint.
- POS sales write a negative movement inside the sale transaction.
- Owner/system administrator/warehouse manager can make reasoned, atomic stock adjustments; negative stock is rejected.

## Important limitations

- Existing POS records are not backfilled into the new ledger or movement history: there is intentionally no fabricated historical ledger.
- The starter chart must be reviewed and adapted by the company's accountant before operational use.
- The starter ledger captures cash/revenue for POS only; no COGS/inventory accounting, tax, receivables, credit invoices, payments, closing, cash flow, balance sheet or statutory reporting.
- Legacy journal tables remain for compatibility and duplicate the POS cash/revenue event; a safe, reconciled migration to one authoritative representation is future work.
- Product stock can still be initialized directly on catalog creation/import; those legacy paths do not yet create opening movement rows.
- No purchase cost, FIFO/weighted-average valuation, warehouses, locations, stock transfer/count workflow, or fully permissioned custom role system exists.
- Financial period overlap is not yet prohibited. Date periods and reversal timing need accountant-approved policy.
- Manual journal UI currently creates equal debit/credit two-line entries only; the backend accepts validated multi-line entries.
- Posted-record triggers are an application protection layer. Direct replacement or editing of the SQLite file by a machine administrator remains outside their threat boundary.
