# Public research notes (checked 16 December 2026)

Research is limited to publicly available material. No Rikont installation, licensed account, client dataset, ATK integration credentials, private vendor documentation or local Windows machine was available. Search results are not a substitute for reviewing underlying specifications with vendors and authorities.

## Rikont

The official [Rikont website](https://rikont-ks.com/) describes its material-financial and commercial accounting software as a modular base for ERP modules and advertises production, warehouse, payroll and HR capabilities. Its public page is not a documented database schema, export API, migration specification, exact version history or supported migration interface. Public listings mention ERP, POS, BI, mobile, online B2B and production offerings but are not formal compatibility documentation. No latest 2026 Rikont release was verified; do not infer one. Obtain customer consent and vendor-supported export/access procedures before designing a production migration.

## Kosovo fiscalization / ATK

ATK's published Administrative Instruction MF No. 01/2026 describes EFS requirements including digitally signed fiscal coupons, digital certificate identification, secure HTTPS exchange with TAK, and QR code output. ATK's June 2026 notice describes its EFS certification/maintenance application process; this is not evidence SharriCore is certified. ATK's July 2026 notice says a Unique Fiscalization Code is a prerequisite and directs taxpayers to its EDI service. Primary sources:
- [ATK Administrative Instruction MF No. 01/2026 (PDF)](https://www.atk-ks.org/wp-content/uploads/2026/06/ENG-ADMINISTRATIVE_INSTRUCTION_MF_NO._01_2026.pdf)
- [ATK EFS certification notice, 1 June 2026](https://www.atk-ks.org/en/notice-to-taxpayers-apply-for-certification-and-maintenance-of-electronic-fiscal-software-efs-2/)
- [ATK fiscalization request notice, 9 July 2026](https://www.atk-ks.org/en/notice-to-taxpayers-new-version-of-the-edi-electronic-system-published/)
- [ATK tax-block notice, 14 July 2025](https://www.atk-ks.org/en/notice-to-taxpayers-fiscalization-of-tax-blocks-will-be-done-only-electronically/)

No fiscal interface is implemented. Obtain current technical specs, certificate issuance, authorized test/production access, certification and qualified Kosovo legal/accounting review before use.

## ERP workflow references

A bounded public-documentation review found these relevant workflow concepts; this is not a feature-parity assessment:
- [Odoo 19 product type documentation](https://www.odoo.com/documentation/19.0/applications/inventory_and_mrp/inventory/product_management/configure/type.html) distinguishes tracked stock from untracked items and connects tracking to stock levels, valuation and reordering. [Odoo automatic inventory valuation](https://www.odoo.com/documentation/18.0/applications/inventory_and_mrp/inventory/product_management/inventory_valuation/inventory_valuation_config.html) describes integrated accounting valuation and costing configuration.
- [Microsoft Business Central inventory analytics](https://learn.microsoft.com/en-us/dynamics365/business-central/inventory-analytics-overview) discusses inventory analytics and reconciliation between inventory ledger and general ledger; [inventory periods](https://learn.microsoft.com/en-us/dynamics365/business-central/finance-how-to-work-with-inventory-periods) describe period close controls.
- [ERPNext stock accounting](https://docs.erpnext.com/docs/user/manual/en/accounting-of-inventory-stock) and [accounting entries](https://docs.erpnext.com/docs/v12/user/manual/en/accounts/accounting-entries) illustrate linking inventory events to GL effects and balancing sales, receivables/cash, revenue, COGS and inventory.
- SAP Business One workflow detail located in this pass came from third-party training/help material, not verified official SAP docs, so it is intentionally not treated as authoritative. Obtain SAP Help Portal primary references before stronger comparison claims.

These systems commonly link operational documents to accounting/stock ledger events, rather than presenting a dashboard as proof of a working ERP. SharriCore's current sale logic is only a cash/revenue starter and lacks receivables, tax, stock cost, COGS, formal posting periods, and fiscal receipts.
