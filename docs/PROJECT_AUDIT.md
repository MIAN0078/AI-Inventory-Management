# Stockwise project audit

**Audit date:** 2026-12-23
**Base revision:** `ccf2b2403d9b0bb823f5f0ef5583c561daf4b1ac` (`phase-07-supplier-procurement-api`)
**Scope:** Current backend, frontend, migrations, tests, and the local PostgreSQL schema. This is a feature and verification audit, not a penetration test or accounting review.

## Executive summary

Stockwise is a working Next.js/FastAPI inventory application with PostgreSQL persistence, company-scoped accounts, product and stock adjustment workflows, dashboard analytics, demand import/forecasting, supplier records, and basic purchase-order receiving. The current supplier/procurement schema is at Alembic revision `386009dbe42a`.

The named Git tags mark procurement UI and API delivery milestones. They do not mean the similarly numbered enterprise roadmap phases are complete. Several later capabilities remain partial or unimplemented, including multi-warehouse inventory, governed source integrations, advanced forecast evaluation, formal PO approval, comprehensive reports, background jobs, and a business assistant.

## Implemented capabilities

### Authentication, authorization, and company tenancy

- Initial administrator setup, login, logout, current-user lookup, and company selection are implemented. Browser sessions use HttpOnly cookies; API clients may use bearer tokens.
- Password hashing and basic `ADMIN`/`STAFF` role checks are in place.
- Companies and memberships are persisted. Business API operations use the active company context, and company/member management endpoints exist.
- The database migration backfills legacy rows into a company. The live schema check found model tables and columns aligned at current head.
- Frontend login is implemented. Company and membership management are API-only; no corresponding admin UI workflow was found.

### Products, inventory, and stock movement

- Product listing, detail, creation, updates, soft deactivation, filtering, and bounded API pagination are implemented.
- Product writes require ADMIN. Authenticated users can record stock adjustments; negative resulting stock and zero deltas are rejected.
- Adjustment history records delta, reason, actor, resulting quantity, and time. Product quantity and adjustment writes are performed together.
- Inventory is one company-scoped quantity per product. There are no warehouses, locations, transfers, reservations, lots, expiry tracking, or barcode workflows.

### Dashboard and analytics

- The dashboard aggregates active products, units, low/out-of-stock counts, top products, replenishment items, recent movements, and 30-day movement totals.
- The trend chart reconstructs earlier quantities from recorded adjustments. Inventory value is current quantity multiplied by selling price; it is not accounting valuation or historical cost valuation.
- Catalog search, filters, sorting, UI pagination, and CSV export are implemented.

### Demand and forecasting

- Authenticated batch demand import validates completed dates, nonnegative units, active SKU matching, and duplicate product/date records. Stock adjustments are not treated as demand.
- Per-product Ridge trend/weekday forecasts support 7-, 15-, and 30-day horizons. They require at least 28 consecutive recent demand days and report an unavailable state otherwise.
- A chronological seven-day holdout and MAE/WAPE metrics are returned. Forecasts are calculated on request; there is no persisted forecast-run/model registry, rolling-origin backtest, prediction interval calibration, or live POS/ERP adapter.

### Suppliers and purchasing

- Supplier create/list/update/deactivate endpoints and frontend forms are implemented. Supplier names are unique per company; email is optional and is not unique in the current schema.
- Purchase-order create/list/detail, manual status updates, partial receipts, and stock adjustment recording on receipt are implemented.
- These are basic workflows, not a full approval system: there is no submit/approve/reject/issue lifecycle, approval audit record, or receipt idempotency key. Receipt concurrency and role-negative cases need more PostgreSQL integration coverage.

## Incomplete or missing capabilities

- **Multi-warehouse/traceability:** per-warehouse balances, typed immutable transactions, transfers, cycle counts, barcode aliases, batches, and expiry.
- **Tenancy hardening:** broader cross-company tests for suppliers, purchase orders, demand, dashboard, exports, and membership administration; company management UI.
- **Demand governance:** real source adapters, import batches, external idempotency keys, completeness/reconciliation, and audited corrections or voids.
- **Forecast lifecycle and risk:** naive/seasonal benchmarks, rolling backtests, persisted runs, freshness lifecycle, calibrated uncertainty, anomaly detection, and reorder inputs such as lead time, open POs, reservations, MOQ, and pack size.
- **Reports:** no dedicated reports workspace, cost-basis valuation, aging report, supplier-performance report, or scheduled export. “Reports” currently downloads the filtered product catalog CSV.
- **CSV safety:** exported cells are quoted and formula-like text values are prefixed with an apostrophe. Regression tests cover formula-triggering prefixes and ordinary quoting; independent spreadsheet-application interoperability has not been tested.
- **Operations:** Redis is used for readiness checks; there is no job worker, queue, outbox, notification system, or scheduled workload.
- **Assistant:** no governed natural-language assistant or data tools.
- **Production auth controls:** login throttling, password recovery, and a broader account lifecycle workflow are not implemented.

## Roadmap phase status

The phase names below refer to `ADVANCED_ROADMAP.md`, not the tag numbering.

| Roadmap phase | Status | Summary |
|---|---|---|
| 0 — Baseline and change safety | Partial | Unit/API tests and local build checks exist. PostgreSQL integration, current-head migration rehearsal in normal CI, and browser E2E coverage are limited. |
| 1 — Company tenancy | Partial | Company/membership models, migration, active-company context, and scoped APIs exist; broader tenant tests and admin UI remain. |
| 2 — Warehouse ledger and traceability | Not implemented | Current stock is a single product quantity with adjustment history. |
| 3 — Suppliers and approved purchasing | Partial | Supplier and basic PO/receiving workflows exist; approval/audit/idempotency requirements remain. |
| 4 — Governed demand | Partial | Manual import exists; source integration and correction/reconciliation lifecycle do not. |
| 5 — Forecasting v2 | Partial | A test-covered baseline exists; lifecycle and robust benchmark requirements remain. |
| 6 — Risk/reorder optimization | Partial | Basic deterministic/forecast-based suggestions exist; advanced constraints and anomaly detection do not. |
| 7 — Business intelligence | Not implemented | Catalog CSV export is not a reporting suite or financial reporting. |
| 8 — Jobs and notifications | Not implemented | Redis readiness only; no worker or notification workflows. |
| 9 — Governed assistant | Not implemented | No assistant implementation found. |

## Phase tags and untagged modules

GitHub has two phase-named tags on `main`:

- `phase-05-06-procurement-ui` marks the procurement/supplier UI milestone.
- `phase-07-supplier-procurement-api` marks the supplier/procurement API and test milestone.

Authentication/RBAC, company-tenancy foundations, dashboard, product/inventory operations, and demand/forecasting were already in the initial project commit and do not have individual phase tags. The phase labels should be treated as repository milestones, not as evidence that roadmap phases 5, 6, or 7 are complete.

## Verification state and known test gaps

- Backend suite: **37 passed, 1 skipped**. The skipped test is the opt-in PostgreSQL migration rehearsal, which requires a fresh dedicated loopback database.
- Migration checks verify Alembic head `386009dbe42a`; SQLite rehearses through `0004_demand_observations`, while the opt-in PostgreSQL test upgrades to head and checks legacy-row preservation plus supplier/purchase-order tables.
- Frontend regression tests: **7 passed, 0 failed**. Typecheck, ESLint, and production build passed.
- Frontend regression checks are source-level contracts, not rendered-browser interaction tests. Navigation and catalog pagination assertions follow the current UI handler and state logic; a signed-in browser test suite is still absent.
- Add negative STAFF authorization and tenant-isolation cases for the supplier and purchasing endpoints, plus concurrent/idempotent receipt tests against PostgreSQL.
- CSV sanitizer tests cover `=`, `+`, `-`, `@`, leading control/space prefixes, ordinary quoting, and numeric values.

## Remaining limitations

This audit confirms implementation and schema shape, not the quality or completeness of production data. Forecast availability depends on recent consecutive demand data. Dashboard valuation is not an accounting figure. SQLite tests do not establish PostgreSQL locking/concurrency behavior. Production deployment still requires HTTPS, secure cookies, managed secrets, and operational monitoring.
