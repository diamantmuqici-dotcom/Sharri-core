# Security audit and risk register

**Date:** 16 December 2026. This is a source review, not a penetration test or certification.

## High-risk current boundaries

1. SQLite database and import staging are plaintext on disk.
2. Password hashing is scrypt (not requested Argon2id) and there is no MFA/passkey.
3. Bearer access token is kept in browser localStorage, increasing impact of script injection; no CSP is configured.
4. Authorization is partial. Import, user management and selected routes check owner, but there is no complete permission matrix per use case.
5. Owner-only access is not a replacement for hardened local OS account isolation or network controls.
6. HTTP preview server binds all interfaces for preview; development/API deployments must not be exposed publicly. Electron binds loopback only.
7. Login throttling is process-memory and remote-address based; no shared limiter, account lock policy, proxy policy, MFA risk signal or alerting.
8. Audit table is writable by the app's DB principal and direct DB/file access; no hash chain/signature/immutability.
9. No secure backup/restore, key management, rotation, incident process, signed updates or verified release provenance.
10. App has no certified ATK fiscalization and must not issue production fiscal receipts.
11. CSV import accepts caller-supplied text. It has row/size limits and stages only mapped values; CSV content is sensitive, stored locally until commit, and no encryption-at-rest exists. Do not use confidential production exports in this prototype.

## Improvements in CSV import

- Owner authorization enforced in API.
- Max 10 MiB CSV, max 10,000 records, quoted-field parsing, duplicate/empty header rejection, row-width validation.
- SHA-256 computed server-side from received UTF-8 export text.
- Preview does not insert domain records.
- Explicit hash confirmation required for commit.
- Duplicate/conflict recheck occurs inside a transaction.
- Input SQL values are parameterized; table names are limited to fixed category values.
- Successful staged payload is nulled after insertion; source file itself is never written/changed by this API.
- Import mappings and audit event are recorded.

## Production blockers

Require independent threat model/review, encrypted storage and backups with protected keys, Argon2id, MFA, full backend RBAC, CSP/XSS review, secure session design, hardened network/service configuration, rate-limits/alerts, append-only protected audit, data retention rules, vulnerability scans, signed/provenant releases, restore drills, and jurisdictional/legal review. Do not store live HR, payroll, financial, or customer data until these blockers are resolved.
