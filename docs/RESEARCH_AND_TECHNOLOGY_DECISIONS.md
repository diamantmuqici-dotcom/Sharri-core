# Research and technology decisions

**Checked:** 16 December 2026. Public source research only; this is not vendor access or legal advice.

## RiKont scope and migration

The [official RiKont website](https://rikont-ks.com/) and its [product modules page](http://www.rikont-ks.com/site/) publicly list modular financial/commercial accounting, mobile PDA sales, production, customs warehouse, investments, payroll/HR, fixed assets, contracts/mass billing, industry-specific operations and management reports. This confirms broad product categories only. Public material does not document Version 16/2026 schemas, database engine, export API, migration procedure or a compatibility guarantee. The screenshot supplied by the customer visually identifies the installed/version display as 16 / 2026, but it is not evidence of local installation access or data format.

**Decision:** support a user-selected, vendor-authorized CSV export as an initial generic import format, while preserving original exports and never scanning or modifying RiKont. Actual support for a given RiKont category/version requires a real authorized sample export and reconciliation acceptance. No direct database access or automatic folder watcher is claimed.

## Tauri / Rust boundary

Official [Tauri v2 capabilities](https://v2.tauri.app/security/capabilities/) documentation says capabilities determine which commands/permissions are available to frontend webviews and that command implementations still need correct scope checks. [Tauri security documentation](https://v2.tauri.app/security/) describes the frontend/backend trust boundary and explicitly notes capability scopes do not protect against malicious core Rust code or lax scopes.

**Decision:** a future Tauri migration should register narrow commands, use explicit capabilities and validate authorization in Rust handlers. The current runtime remains Electron/Node; the standalone std-only Rust money/sale example is not integrated. No toolchain is available here, so introducing a Tauri project that cannot be built/tested would create false completion.

## Accounting model references

[ERPNext General Ledger documentation](https://docs.erpnext.com/docs/user/manual/en/general-ledger) describes ledger rows linked to source vouchers and shows the distinct receivable/income/tax and inventory/COGS effects of a stock sale. [ERPNext sales invoice documentation](https://docs.erpnext.com/docs/user/manual/en/accounts/sales-invoice) distinguishes invoice posting, payment and inventory update so the same delivery is not counted twice. These workflow references support the architectural decision that each submitted business event must create traceable operational and accounting entries with one transactional boundary.

**Decision:** do not expand the current cash/revenue-only journal example into claims of accounting completeness. COGS, taxes, receivables, invoice/payment lifecycle, periods and valuation require a designed ledger and validated accounting rules before production use.

## Kosovo fiscalization

ATK's [Administrative Instruction MF No. 01/2026](https://www.atk-ks.org/wp-content/uploads/2026/06/ENG-ADMINISTRATIVE_INSTRUCTION_MF_NO._01_2026.pdf) and [June 2026 certification notice](https://www.atk-ks.org/en/notice-to-taxpayers-apply-for-certification-and-maintenance-of-electronic-fiscal-software-efs-2/) indicate EFS has specific technical requirements and certification. ATK's [July 2026 fiscalization-code notice](https://www.atk-ks.org/en/notice-to-taxpayers-new-version-of-the-EDI-electronic-system-published/) describes the Unique Fiscalization Code prerequisite. Recheck current regulations and specifications with ATK and qualified Kosovo counsel before implementation.

**Decision:** no mock/fake fiscal endpoint, receipt or certification claim. Actual production fiscalization is blocked on current technical integration documentation, certificates/authorization, certification and legal review.

## Current implementation choice

The checkout uses Node 22 built-in SQLite because that is the installed runnable stack. Desktop packaging uses Electron. Migrating to Rust/Tauri is a separate staged engineering change that requires a Rust toolchain, tested database migrations, interface parity and restore tests. This change adds the safe CSV preflight/commit flow to the running API rather than leaving new import functionality as disconnected Rust pseudocode.
