# Freight Desk delivery record

## Week 1 · Foundation · 4 December 2026

| Handover item | Delivered |
| --- | --- |
| Source and setup | Django project, first schema migration, pinned application dependencies, PostgreSQL configuration, SQLite local option, Windows launcher and setup instructions. |
| Companies and accounts | Workspace registration, owner setup, role assignment and invitations that expire, can be revoked, and can be accepted once. |
| Fictional records | Two demo companies, two local users per company and six jobs per company. Every sample job has a private text booking summary. |
| Operator workflow | Shipment register, company-scoped counts, text and status filters, shipment detail, manual job entry, filtered CSV, download endpoints and a versioned read API. |
| Test suite | 20 automated tests passed on PostgreSQL 16.2 and 20 passed on SQLite using Python 3.12 and Django 5.2.20. Both databases applied the initial migration. No pending model changes. |
| Browser check | Chromium sign-in, search, filtered CSV export, private document download and team page passed. Checked the register at desktop and phone widths. The Python launcher ran on Linux. The Windows batch wrapper has not been run on Windows. |
| Integration status | Manual shipment entry is available. Seeded jobs and dates are fictional. Owners deliver staff invitation links themselves. |
| Pilot readiness | Local development build. Hosting, HTTPS ingress, private file storage at scale, audit logging, production email, rate limiting and a staging restore exercise remain open. |

## What the tests cover

- Company registration, repeatable demo setup, workspace selection and access after membership removal.
- Private reads through the register, search, dashboard counts, detail page, API, filtered CSV and direct document URLs.
- Company-scoped job creation, duplicate references within a company, and quoted spreadsheet fields.
- Role assignment, staff action permissions, CSRF enforcement, signed-in invitation acceptance and one-time use.
- Revoked, replaced and expired invitations, incorrect recipient accounts and cross-company invitation management.

## Remaining milestones from the brief

| Week | Delivery | Status |
| --- | --- | --- |
| 2 · Sales | Contact and port imports, buy/sell rates, quotes, one-time conversion to jobs, branding and plan records | Next |
| 3 · Operations | Master and house bills, containers, voyage legs and a three-house consolidation | Planned |
| 4 · Documents | Versioned PDFs, branded Arrival Notices and layout-matched Excel export | Planned |
| 5 · Tracking | Manual milestones, replayable test-feed events, ETA revisions and stale-data alerts. Live feed depends on provider authorization | Planned |
| 6 · Collaboration | Agent sharing, revocation and customer house-level access | Planned |
| 7 · Billing | Allocated costs, invoices, credit notes, receipts, balances and margin | Planned |
| 8 · Pilot | Full workflow tests, restore verification, staging and operator handover | Planned |

Back up the local SQLite demo with the app stopped by copying the whole `.local-data` folder to a private location. It contains the database, local secret and generated demo credentials. To restore a local copy, stop the app, restore that folder and restart with the same source version. PostgreSQL needs its own database backup in addition to the application settings. Staging instructions and a verified production-style restore are part of the pilot handover.
