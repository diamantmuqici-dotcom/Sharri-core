# Verified feature gap matrix

Statuses reflect code and tests in this checkout, not visual controls alone. **Partial** means there is a working narrow path, not a complete module.

| Capability | Status | Evidence / gap |
|---|---|---|
| Local app and SQLite startup | PARTIALLY IMPLEMENTED | Node HTTP app and Electron wrapper exist; no versioned migrations, encryption, restore workflow or hardened deployment. |
| First owner/login/logout | PARTIALLY IMPLEMENTED | One-time setup, scrypt, expiring hashed bearer sessions; no MFA, passkey, secure cookie, comprehensive recovery or durable distributed throttling. |
| Users / roles | PARTIALLY IMPLEMENTED | Owner create/deactivate, password change, selected route role checks; no granular complete RBAC, role editor or owner recovery. |
| Product catalog | PARTIALLY IMPLEMENTED | Create/list SKU/barcode/name/price/stock; no full update/delete workflow, categories, variants, warehouse levels, cost or stock ledger. |
| POS sales | PARTIALLY IMPLEMENTED | Authenticated sale, integer cents, atomic stock reduction and balanced minimal journal, integration-tested. No tax, COGS, tender split, return/refund, cash sessions, fiscal receipt, offline, AR or complete sales docs. |
| Accounting / ledger | PARTIAL foundation; NOT production accounting | Starter chart, integer-cent ledger API, balanced posting, immutable posted records, reversing entries, periods/locking, trial balance and basic P&L. POS transactions post cash/revenue to it. No accountant-approved chart, balance sheet/cash flow, tax, COGS, invoices, AR/AP settlement, close, statements or reconciliation. |
| Purchasing / goods receipt | PARTIALLY IMPLEMENTED | Idempotent document-number receiving increases stock, writes append-only movements and atomically posts Dr Inventory / Cr GRNI; API+UI+workflow test. No purchase order, supplier invoice, payable settlement, tax, return or costing method. |\n| Inventory movement | PARTIALLY IMPLEMENTED | POS issues and reasoned atomic stock adjustments are audited; movement history API exists. No warehouses/locations/transfers/count reconciliation, catalog opening movement backfill, FIFO/weighted-average valuation or purchase-cost maintenance. |\n| Authorized CSV imports | PARTIALLY IMPLEMENTED | Owner-only preview and explicit commit for new products/customers/suppliers; hash, source manifest, validation, duplicate/conflict reporting, staging, mappings, audit, tests. Generic CSV only; no actual RiKont export validation, historical transactions, attachments, or automatic folder watch. |
| RiKont installation discovery | NOT IMPLEMENTED | No Windows registry scan, file search, vendor connector or installed dataset discovery. |
| RiKont automatic import | BLOCKED / NOT IMPLEMENTED | No authorized sample export or vendor schema; generic CSV path is not represented as a tested RiKont adapter. Original source is untouched. |
| Audit history | PARTIALLY IMPLEMENTED | Basic append-on-insert activity table; no cryptographic integrity, full actor context, retention controls or external sink. |
| Backup/restore | NOT IMPLEMENTED | No verified backup or restoration tools. SQLite WAL is not a backup policy. |
| Kosovo ATK fiscalization | BLOCKED BY CERTIFICATION / NOT IMPLEMENTED | No official API implementation, certificate, certification or production authorization. |
| Windows desktop | PARTIALLY IMPLEMENTED | Electron packaging workflow creates unsigned installer; application domain remains prototype. |
| Linux/macOS desktop | PARTIALLY IMPLEMENTED | Packaging workflow exists; unsigned. Actual CI results vary by target; check current PR pipeline. |
| Android / iOS | NOT IMPLEMENTED | No native client, APK/AAB/IPA or mobile test project. |
| Rust domain | PARTIALLY IMPLEMENTED | Standalone checked-cents sample crate; not wired to app; Cargo unavailable in this environment. |
| Reports / analytics | NOT IMPLEMENTED | Dashboard displays limited database aggregates; no financial report engine or export center. |
| HR, payroll, production, purchases, banking | NOT IMPLEMENTED | Navigation labels do not imply operational modules. |

## RiKont functionality preservation

Public RiKont material lists a broad modular suite including financial/commercial accounting, warehouse, production, payroll/HR, fixed assets, investment, mobile sales, and industry-specific modules. The screenshot shows a ribbon with document and accounting navigation. A true replacement requires a customer/vendor-confirmed workflow inventory and sample exports. This checkout cannot claim parity; the appropriate path is a module-by-module discovery and acceptance process, not deleting old workflows or creating lookalike buttons.
