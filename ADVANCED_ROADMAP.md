# Stockwise Enterprise + Advanced AI Inventory Platform Roadmap

**Audit date:** 2026-12-21  
**Scope:** Read-only review of the current repository and the most recently verified local database state. This document proposes future work; it does not authorize application, schema, credential, or data changes.

## Executive summary

Stockwise is currently a usable single-company inventory application built as a FastAPI and Next.js modular monolith. It has working authentication, product management, a single global stock balance per product, stock adjustment history, a live dashboard, and an authenticated demand-forecasting module. The current architecture is a reasonable base for incremental expansion; there is no need to replace it with microservices.

The most important boundary is demand data. Stock adjustments are generic inventory deltas, not confirmed sales. The forecast service correctly excludes them. The additive `demand_observations` table and CSV import are present, but the last verified database query found **zero demand observations**. Therefore product forecasts are currently unavailable; the system must not present demand, stockout, or reorder predictions as if they exist.

The largest platform gaps are tenant isolation, per-warehouse inventory, formal suppliers and purchase orders, lot/expiry/barcode support, durable audit history, operational background jobs, and real business reporting. These should be delivered in dependency order with additive migrations, reconciliation, role tests, and browser-level verification.

## Phase 1 status — Regression testing and database safety

**Status: Complete for the requested baseline scope.** This project milestone corresponds to the baseline/regression work in roadmap Phase 0; it does not implement company tenancy (roadmap Phase 1).

Verification completed on 2026-12-21:

- Backend: **30 passed**. Coverage includes authentication, missing/expired/wrong-signature JWT rejection, inactive accounts, role checks, product CRUD, stock movement/quantity invariants, dashboard calculations, demand validation/import, forecasting availability/evaluation, service configuration, and a migration rehearsal.
- Migration rehearsal: upgrades a newly created temporary SQLite database to Alembic head, downgrades only that temporary database to base, then upgrades it again. Existing local PostgreSQL was not used by this test.
- Frontend source regression checks: **6 passed** for authentication/API wiring, supported/disabled navigation, product form/actions, catalog filtering/sorting/pagination, dashboard chart data/empty states, and forecasting controls/data states.
- Frontend TypeScript check, ESLint, and production build: passed when run sequentially after the build generated Next.js type files.
- The first TypeScript command overlapped the production build and briefly failed because `.next/types` was being regenerated. A sequential rerun passed; no source type error was found.

**Remaining baseline issues and limits:** no browser-level interaction suite is installed, so frontend checks are source-level contracts rather than rendered-browser tests. No isolated PostgreSQL integration database was provisioned, so migration execution, locking, and populated-database reconciliation against PostgreSQL remain unverified. No migration was applied or rolled back on the configured local PostgreSQL database. The temporary migration test exercises schema reversibility on an empty SQLite database only; it does not claim that downgrading populated production data is safe. Existing direct endpoint-handler tests remain the backend API regression baseline; a full HTTP client suite is not yet established.

No application database records, `.env` files, credentials, or existing passwords were changed during this phase.

## 1. Existing completed features

### Application and data architecture

- FastAPI backend organized into API routers, SQLAlchemy models, schemas, services, core settings/security, and database session code.
- PostgreSQL configuration through environment-backed settings; SQLAlchemy sessions use `pool_pre_ping`. Alembic migrations are the schema change mechanism.
- Redis URL configuration and a readiness check that pings Redis. Redis is not currently used for queues, caching, or notifications.
- Next.js 16, React 19, TypeScript, Tailwind CSS frontend with a single client-heavy application shell and responsive styling.
- Recharts-based dashboard and forecasting charts. Dashboard chart values are derived from API data; no demo chart series are required for the normal empty state.

### Authentication and current permissions

- Initial administrator setup is restricted to an empty user table and uses a PostgreSQL advisory lock to avoid concurrent first-admin creation.
- Login, logout, current-user endpoint, JWT session, HttpOnly cookie, and bearer-token dependency support.
- Password hashing uses `pwdlib.PasswordHash.recommended()` through the existing `hash_password`/verification functions (Argon2 recommended by the library configuration).
- Existing roles are global `ADMIN` and `STAFF`. Product create/edit/archive operations require ADMIN; stock adjustment and read operations require an authenticated user.
- The frontend shows role-aware controls, but there is no user or membership administration interface.

### Products and inventory

- Product list/detail/create/update and soft archive endpoints.
- Product attributes include unique SKU, name, free-text category, selling price, optional cost price and supplier-name string, global quantity-on-hand, reorder level, active flag, and timestamps.
- Initial positive product stock is recorded as an adjustment. Stock changes lock the product row, reject negative resulting quantities, update the balance, and append a movement record in a transaction.
- Paginated per-product adjustment history includes reason, user attribution, quantity after movement, and timestamp.
- Dashboard summary reports active product count, units, inventory value based on current selling prices, low/out-of-stock counts, replenishment rows, recent stock activity, and a 30-day reconstructed trend.

### Forecasting as currently implemented

- Authenticated forecast summary and product detail endpoints, with 7, 15, or 30-day horizons.
- Authenticated batch CSV demand import: completed past dates, nonnegative whole units, active SKU resolution, duplicate rejection, and recorder attribution.
- One demand-observation row per product/date, with a source label; existing rows are not overwritten by import.
- A scikit-learn `StandardScaler` plus Ridge baseline uses a linear trend and weekday sine/cosine features. It requires at least 28 consecutive days and recent data, evaluates a chronological holdout, then fits all qualifying history for the requested horizon.
- Forecast output identifies unavailable data and exposes evaluation measures and limitations. Predictions are computed on request rather than persisted as forecast runs.
- Forecast calculations are synchronous Python work inside FastAPI's synchronous route execution, so they do not directly block the async event loop, though large summaries can still consume API worker threads and database resources.

### Frontend behavior

- Login/first-admin setup, responsive sidebar and mobile drawer, collapse, profile menu, sign-out, dashboard summary cards, inventory health, charts, activity/reorder sections, product catalog, and AI forecasting view.
- Product table supports search, category/status filtering, sorting, pagination, CSV export, and product action menus.
- Admin product creation/edit/archive; authenticated stock adjustments and movement history with load-older behavior.
- Forecast page supports horizon selection, product selection, refresh, demand CSV upload, a header-template download, forecast chart/table, and unavailable/loading/error states.
- Suppliers and Settings are visibly disabled as “SOON,” which accurately communicates that they are not implemented.

### Existing verification

- Backend tests currently cover health/readiness, auth, inventory, dashboard, database/Redis configuration, and forecast behavior including unavailable data and chronological evaluation behavior.
- The most recently reported full backend test run was **27 passed**. This is the last known result, not a new run for this documentation-only audit.
- Frontend has typecheck, lint, and production build scripts. The last reported frontend checks passed. No dedicated frontend unit/component or browser end-to-end test runner is currently configured.
- Existing test fixtures primarily use SQLite. They do not establish PostgreSQL locking, migration-on-existing-data, tenant-isolation, or production concurrency behavior.

## 2. Missing enterprise capabilities

1. **Multi-company tenancy:** no company/organization model, tenant membership, company-scoped roles, tenant query boundary, or cross-company isolation tests.
2. **Multi-warehouse inventory:** product quantity is one global integer. There are no warehouses, bins, transfers, reservations, in-transit quantities, or per-location balances.
3. **Supplier management:** `supplier_name` is a string on Product, not a supplier record with contacts, terms, lead time, status, or product/vendor catalog.
4. **Purchasing:** no purchase order, line, approval, receipt, partial receipt, cancellation, or supplier delivery workflow. There is no purchase UI or API. A future PO must not be issued or received as an approved purchase without server-side ADMIN approval.
5. **Traceability:** no barcode/QR identifiers, scan workflow, lot/batch tracking, serial numbers, expiry dates, FEFO selection, or recall trace.
6. **Operational controls:** no stock count/reconciliation workflow, stock transfers, reserved stock, cycle counts, or reason-code taxonomy.
7. **Enterprise permissions:** only global ADMIN/STAFF. No scoped permissions, warehouse assignments, approval delegation, separation of duties, or user lifecycle UI.
8. **Auditability:** movement history is useful operational history but there is no general immutable audit log for changes to products, roles, settings, forecasts, imports, approvals, or exports.
9. **Reporting:** the Reports navigation entry exports the currently filtered product catalog; there is no reporting page, financial statement, valuation history, or scheduled report.
10. **Notifications and jobs:** no durable job queue, scheduled forecast refresh, email/in-app notification center, delivery state, or retry workflow. Redis currently provides a connectivity check only.
11. **Business assistant:** no natural-language assistant, governed query tools, source citations, or action-confirmation workflow.

## 3. AI/ML and deep learning gaps

- **No live training evidence:** the verified `demand_observations` count is zero. A model implementation and endpoint are not evidence that an operational forecast is available.
- **Data provenance is not validated:** a free-form `source` accompanies import, but there is no connected POS/ERP source identity, external transaction idempotency key, reconciliation, approval, or completeness watermark.
- **No demand correction workflow:** duplicate product/date rows are rejected, and there is no audited correction/void mechanism for a mistaken import.
- **Limited model family:** Ridge trend and weekday effects are a transparent baseline. There is no comparison to naive/seasonal-naive benchmarks, pooled/category models, intermittent-demand methods, holiday/promotion variables, or deep learning. Deep learning is not justified until volume, frequency, and benchmark evidence support it.
- **Evaluation is narrow:** a single chronological holdout is preferable to random splitting and avoids basic leakage, but robust model selection needs rolling-origin backtests, multiple horizons, data freshness checks, segment metrics, and comparison with simple baselines. Small samples can make any score unstable.
- **No calibrated uncertainty:** no prediction intervals or coverage evidence are emitted. Do not add confidence percentages without an evaluation method that demonstrates calibration.
- **No persisted model/forecast registry:** model version, input snapshot, training window, code/dependency version, evaluation results, forecast run, and superseded run lineage are not stored as durable records.
- **No stockout/anomaly model:** current risk calculation is a deterministic comparison between current stock and predicted horizon demand; it does not account for lead time, open orders, reservations, supplier uncertainty, or anomalous behavior.
- **Reorder is incomplete:** current suggested quantity is based on forecast demand, saved reorder level, and current stock. It does not incorporate lead-time demand, safety stock/service level, MOQ, case pack, budget, supplier, warehouse, open PO, or transfer supply. It should remain a recommendation only.

## 4. UI control and interaction audit

### Controls with implemented actions

- Login/setup form, role-aware product create/edit/archive, stock adjustment form, movement-history dialog and pagination, sidebar navigation/collapse/mobile open/close, profile sign-out, catalog search/filter/sort/pagination/export, dashboard metric drilldowns, reorder card actions, and forecast horizon/product/refresh/import/template controls.
- Dialogs provide cancel/close paths and visible busy/error states. Product archive uses a browser confirmation before the existing soft-delete endpoint.

### Controls that are unavailable by design

- Suppliers and Settings show disabled “SOON” entries. They have no action and should stay clearly disabled until implemented.

### Incomplete, misleading, or context-sensitive controls

- **Reports:** navigation points to Products and triggers a filtered product CSV download; it is not a reports destination. Rename it to an explicit export action or implement a real reports page in the reporting phase.
- **Global search:** placeholder/hotkey are global in appearance, but the query filters the product catalog only. It does not search all navigation pages or forecasting rows.
- **Notifications:** the alert button scrolls to the dashboard reorder section. When the AI Forecasting view is active, the dashboard section is conditionally unmounted, so the immediate DOM scroll may find no target.
- **Supplier field:** editing a supplier name on a product is not supplier management and cannot support purchasing.
- **Demand data correction:** the UI can import but cannot inspect/correct/void an existing product/date observation. Errors need a safe audited remediation route.
- **No user-management controls:** ADMIN can create staff via API but cannot manage users in the frontend.
- **No purchase approval controls:** no purchase flow currently exists; when introduced, draft/submit/approve/reject/receive controls must enforce the same rules in the API, not only hide buttons.

These findings should be converted into frontend acceptance tests as each workflow is implemented. A control is complete only when its enabled state has a real authorized action, success/failure feedback, keyboard behavior, and API-level permission enforcement.

## 5. Database changes required

Use additive Alembic migrations and explicit reconciliation. Never drop existing tables or delete legacy rows as a shortcut. Preserve current product, user, adjustment, and demand data, and include rollback/forward-recovery notes for each migration.

| Capability | Target entities/changes | Notes |
|---|---|---|
| Tenancy | `companies`, `company_memberships`, company status/settings; nullable-to-required tenant key migration on existing business rows | Backfill legacy users/products/observations into an explicitly selected initial company, verify counts and constraints, then enforce non-null. Do not infer tenant ownership silently. |
| Authorization | Membership role/permission grants, warehouse scopes, approval delegation if needed | Keep ADMIN/STAFF compatibility mapping during transition. Enforce company scope in application queries and consider PostgreSQL RLS as defense in depth. |
| Warehouses | `warehouses`, `locations`/bins, `inventory_balances` by company/product/warehouse/location | Establish quantity reconciliation against existing `products.quantity_on_hand` before any source-of-truth cutover. Keep compatibility reads/writes during migration. |
| Inventory ledger | Immutable `inventory_transactions` with type, source, quantity delta, before/after or ledger linkage, actor, idempotency key, warehouse/location, timestamps | Classify sale, receipt, adjustment, transfer, return, count, reservation, and release distinctly. Do not relabel old generic adjustments as sales. |
| Traceability | Product barcode aliases; lots/batches, expiry, optional serials; lot-level balance and transaction links | Add unique scope rules, expiry validation, and recall trace indexes. QR payloads should avoid secrets or uncontrolled personal data. |
| Supplier/purchasing | `suppliers`, supplier-product terms, lead-time observations, `purchase_orders`, lines, approval events, receipts and receipt lines | Persist states and approver identity/time. Enforce no order issue/receipt before required ADMIN approval. Support partial receipts and idempotent receiving. |
| Demand lineage | Extend `demand_observations` with tenant, warehouse/channel where known, source system, external key, import batch, correction/void lineage, verified status | Keep provenance and prevent duplicate imports; preserve existing rows and their source labels. Distinguish fulfilled demand, returns, cancellations, and explicit zero-demand days. |
| Forecast lifecycle | `forecast_runs`, per-product/horizon forecast values, evaluation results, model metadata/version, input watermark; artifact reference only if needed | Persist immutable run lineage; store artifacts outside relational rows if size/retention requires. Forecasts must be reproducible from recorded inputs/code version. |
| Alerts and audit | `risk_assessments`/anomaly evidence, `audit_events`, notification records, job/outbox records | Record actor, tenant, subject, operation, correlation id, before/after policy, delivery/retry state. Avoid placing credentials or sensitive tokens in logs. |
| Financial reporting | Effective-dated cost/valuation records and receipt landed-cost allocations, according to an explicitly chosen accounting policy | Current “inventory value” is quantity × current selling price, not accounting inventory valuation. Do not call it financial valuation until policy and cost basis are defined. |

Index and constraint design should follow actual query plans. Candidate keys include tenant/product/SKU uniqueness, tenant-scoped foreign keys, warehouse/product balance uniqueness, demand source/external-key idempotency, product/date/channel observation lookup, PO state/tenant/date, and ledger subject/time. Avoid adding indexes without migration and write-cost review.

## 6. API changes required

Keep current endpoints operational while adding capabilities. Introduce versioned `/api/v1` routes incrementally, with compatibility adapters or documented deprecation; do not make a broad rewrite prerequisite.

- Add company/membership/session endpoints and company-scoped product, inventory, user, and permission administration. Resolve tenant from the authenticated membership and validate it on every resource lookup.
- Add warehouse/location, stock balance, stock transfer, cycle count, barcode lookup/scan, batch/expiry, and inventory ledger endpoints with pagination and idempotency keys.
- Add supplier CRUD and vendor product terms. Add PO draft, submit, approve/reject, issue, receive/partial receive, and cancel endpoints with explicit state transitions. Approval must be checked server-side and recorded; STAFF must not bypass by crafting a request.
- Add demand import batch preview/validation/commit, source integration, completeness status, and audited correction/void operations. Do not allow imports to overwrite history silently.
- Add forecast-run status/history/detail endpoints, evaluation/benchmark endpoints, freshness/source coverage, and risk/reorder recommendation endpoints. Keep unavailable states explicit. Separate expensive refresh/training requests from normal read APIs.
- Add audit-log, notification, report/export, and job status APIs with tenant and role filters.
- Define pagination, stable sort, filtering, idempotency, error schemas, and OpenAPI contract tests consistently. Apply request size limits to CSV imports and safe file parsing.

## 7. Security and performance improvements

### Security

- **Tenant isolation is a release blocker** for multi-company launch. Apply company scope to every select, update, delete/archive, export, background job, cache key, and object reference. Add adversarial IDOR tests for every resource. Composite foreign keys and optional PostgreSQL RLS can provide a second boundary.
- Replace global role checks with deny-by-default membership permissions and warehouse scope. Keep business approval policy in the service/API layer, never only in frontend visibility.
- Add login throttling and account abuse controls, session expiry/revocation/rotation strategy, safe password reset lifecycle, and audited user activation/deactivation. Review JWT lifetime and cookie settings for deployment; use secure cookies and HTTPS in production.
- Define CSRF protection for cookie-authenticated state-changing requests, strict production CORS, security headers including a tested CSP, and secure secret rotation procedures. Do not put credentials in logs, reports, exceptions, or roadmap artifacts.
- Validate uploads by size, encoding, structure, row count, field limits, and tenant access; make imports idempotent. Neutralize spreadsheet formula cells in CSV exports.
- Add audit coverage for role changes, product edits, inventory transactions, imports, approvals, forecast runs, and report exports. Ensure logs have correlation IDs and redact authorization headers and passwords.

### Performance and reliability

- Product listing currently fetches all pages in the browser through repeated API calls; move filtering/sorting/pagination to the backend as catalog size grows.
- Dashboard reconstruction scans recent movement history and uses current prices for historical trend estimates. Label this as an operational estimate, or persist proper snapshots and effective-dated cost/value history for historical reporting.
- Forecast summaries fit a model per eligible product per request and aggregate demand history. Profile query counts and worker time; move refresh/evaluation to jobs, persist immutable runs, and serve the latest completed run with explicit freshness.
- Add query-plan and load checks for large tenant/product/ledger tables, bounded API timeouts, pool sizing, pagination limits, indexes selected from measured queries, and request/worker metrics.
- Use a queue worker separate from web request workers for imports, model evaluations, report generation, and notifications. Add retries with limits, dead-letter visibility, idempotency, and transactional outbox semantics.
- Test locking and migration behavior against PostgreSQL. SQLite unit tests remain useful but do not prove PostgreSQL behavior.

## 8. Dependencies and integrations

Retain the current FastAPI/SQLAlchemy/Alembic/PostgreSQL/Redis/Next.js stack. Add dependencies only when a phase requires them and document supported versions.

- **Queue:** select one maintained Redis-backed Python worker (for example, Celery, ARQ, or Dramatiq) after workload and operational needs are defined. Keep jobs in the same modular monolith initially.
- **Sales/demand:** integrate one real POS/ERP/order source at a time with documented fulfilled-demand semantics, backfill windows, retries, reconciliation, and source identifiers. CSV remains a manual governed ingestion path.
- **Barcode/QR:** start with scanner keyboard-wedge input and camera browser capability only when needed. No paid scanning service is required; gate camera access and provide manual entry.
- **Supplier communications:** define email/webhook integration behind configuration and an outbox. Do not make a paid provider a hard dependency; allow an organization-operated SMTP/provider or disabled delivery.
- **BI/export:** use database queries and bounded CSV/XLSX generation initially. Choose an additional reporting dependency only after requirements and data volumes are known.
- **AI assistant:** begin with read-only, allowlisted query tools and structured outputs. A local model or optional organization-provided model endpoint can be evaluated later; there must be no hidden paid API requirement. Model responses must cite the data/time window and obey tenant and role scope.
- **Frontend testing:** add a browser runner such as Playwright when the first enterprise workflows need end-to-end assurance. Keep component tests focused on actual interactive state and accessibility.

## 9. Implementation phases, acceptance criteria, and tests

### Phase 0 — Baseline, contracts, and safe change process

**Deliver:** OpenAPI snapshots/contracts, migration rehearsal process, structured error conventions, API integration-test fixtures on PostgreSQL, frontend browser-test harness, baseline security/performance measurements, and a documented compatibility policy.

**Acceptance:** existing login, product CRUD, adjustment, dashboard, and unavailable forecast behavior remain unchanged; an upgrade rehearsal preserves row counts and key relationships; no credentials or generated secrets enter the repository; UI interactions are mapped to tests.

**Tests:** run current backend suite; run API tests against PostgreSQL; upgrade a disposable database from every supported migration state; test rollback/forward recovery on a copy; add Playwright smoke coverage for login, product actions, adjustment, navigation, and responsive layouts; run typecheck/lint/build and dependency/security scanning.

### Phase 1 — Company tenancy and scoped authorization

**Deliver:** companies, memberships, scoped role/permission policy, company context, tenant-aware APIs, admin user management, and legacy data mapping plan. Preserve existing ADMIN/STAFF semantics through an explicit mapping.

**Acceptance:** each legacy row is assigned to a verified company without deletion; all product, movement, user, dashboard, demand, and forecast queries are tenant scoped; cross-company object IDs return no data; ADMIN/STAFF controls and authorization are consistent in UI and API.

**Tests:** migration count/relation reconciliation; API permission matrix; cross-tenant IDOR tests for read/write/export/background paths; PostgreSQL constraint/RLS tests if RLS is enabled; browser tests for user and membership administration; concurrency tests for membership changes.

### Phase 2 — Warehouse ledger, barcode, batch, and expiry

**Deliver:** warehouses/locations, per-location balances, immutable typed inventory transactions, transfers, cycle counts, barcode aliases, and optional batch/expiry tracking. Introduce through dual-write/backfill/reconciliation before changing read source.

**Acceptance:** sum of migrated warehouse balances reconciles exactly with each legacy global product quantity before cutover; every new quantity change has an attributable typed ledger entry; transfers are atomic and idempotent; expired/lot selection rules are explicit; old product and movement records remain accessible.

**Tests:** PostgreSQL concurrent adjustment/transfer tests; ledger-to-balance invariant/property tests; replay/idempotency tests; barcode collision and expiry validation tests; migration reconciliation; browser tests for receiving/counting/transferring and narrow screens.

### Phase 3 — Suppliers and approved purchasing

**Deliver:** supplier master, supplier-specific product terms/lead-time history, PO drafts, admin approval/rejection, issue, partial receipt, and cancellation workflow.

**Acceptance:** Staff can prepare/submit a draft but cannot approve, issue, or receive a PO unless an authorized ADMIN approval is recorded; approval actor/time and state transitions are immutable/audited; partial receipts update stock through ledger transactions exactly once; supplier records are tenant scoped.

**Tests:** positive/negative role matrix including direct API calls as STAFF; invalid state-transition tests; duplicate receipt idempotency and concurrent approval tests; purchase/stock reconciliation; browser approval and receiving flows; audit trail assertions.

### Phase 4 — Governed real demand ingestion

**Deliver:** demand-source contract, source adapters/import batches, stable external keys, completeness/freshness watermarks, reconciliation, audited correction/void flow, and clear demand coverage UI. Keep returns/cancellations distinct from fulfilled demand.

**Acceptance:** each demand point can be traced to an approved source and import batch; repeat delivery is idempotent; corrections preserve prior values and actor/reason; zero demand is distinguished from missing data; generic stock adjustments never enter demand automatically; forecast UI reports actual coverage and freshness.

**Tests:** source contract/CSV schema tests, duplicate/retry and correction tests, malformed/oversized upload tests, reconciliation totals against source fixtures, tenant isolation, and end-to-end import/error/correction UI tests. Synthetic fixtures are test-only and never seeded into production.

### Phase 5 — Forecasting v2, evaluation, and model lifecycle

**Deliver:** reproducible forecast runs and model metadata; naive and seasonal-naive baselines; rolling-origin backtests by horizon; segment-level MAE/WAPE/MASE/bias with sample counts; data quality/freshness gates; calibrated intervals only if measured; asynchronous refresh and run history.

**Acceptance:** no forecast is marked ready below explicit data thresholds; model beats or justifies comparison to baseline using declared metrics before promotion; train/test chronology is enforced; run records include input window/watermark, code/model version, horizon, evaluation and generated time; stale/failed runs are visible; forecast values remain distinguishable from confirmed stock.

**Tests:** leakage tests on chronological splits; deterministic data validation/unit tests; rolling-origin evaluation tests; benchmark regression tests; interval coverage tests before enabling intervals; PostgreSQL persistence and job retry tests; API/UI tests for ready, unavailable, stale, and failed states.

### Phase 6 — Stockout risk, anomaly detection, and reorder optimization

**Deliver:** explainable risk assessments and alert evidence; lead-time-aware projected inventory; reorder constraints for open POs, reservations, transfers, MOQ, pack size, supplier, service level, and budget where data exists; recommendation lifecycle.

**Acceptance:** every alert shows source window, assumptions, and evidence; confirmed inventory and predicted quantities are visually distinct; missing lead time or demand produces a limitation/unavailable status; recommendations never create or issue a PO automatically; execution always follows Phase 3 ADMIN approval.

**Tests:** scenario/property tests for inventory conservation and reorder arithmetic; anomaly false-positive review on historical backtests; missing-data and supplier constraint cases; forecast uncertainty propagation; role tests proving recommendations cannot bypass PO approval; alert acknowledgement UI tests.

### Phase 7 — Business intelligence and financial reporting

**Deliver:** real Reports workspace, inventory movement and aging reports, stock valuation under an approved accounting method, purchase/supplier performance, forecast accuracy, and permission-aware exports.

**Acceptance:** every metric has a documented definition, as-of time, currency/cost basis, and source; current selling-price extension is never mislabeled as accounting inventory value; report totals reconcile with ledger/receipts; exports honor filters, tenant scope, and roles; large exports run asynchronously.

**Tests:** report reconciliation against known ledger fixtures; cost-method/date-boundary tests; tenant and role export tests; CSV formula-injection tests; large-report memory/time tests; browser tests for filters, empty states, download, and failure/retry.

### Phase 8 — Background jobs and notifications

**Deliver:** Redis-backed worker, outbox, scheduled imports/forecast refresh, retry/dead-letter monitoring, in-app notifications, and optional configured email delivery.

**Acceptance:** web requests enqueue bounded jobs and return status; duplicate job delivery does not duplicate business writes; failures are observable and retryable; notification delivery is auditable and does not expose sensitive data; Redis/worker outage leaves API health and recovery behavior clear.

**Tests:** worker unit/integration tests, idempotency and retry exhaustion, outbox crash/replay, Redis unavailable behavior, tenant scoping, notification preference/authorization, and end-to-end job status/notification tests.

### Phase 9 — Governed natural-language business assistant

**Deliver:** read-only assistant over allowlisted analytics tools first; citations/data windows, role/tenant enforcement, explicit limitations, and audited sessions. Add mutations only later with preview plus explicit human confirmation and existing permission checks.

**Acceptance:** assistant cannot execute arbitrary SQL or access another tenant; every numeric response links to a permitted query/result and as-of period; unknown/insufficient data yields an explicit limitation; prompt-injected content cannot widen tool permissions; purchase order creation/approval remains behind the normal ADMIN approval workflow.

**Tests:** adversarial prompt/tool tests, tenant and role matrix, citation/source correctness, sensitive-data redaction, rate/timeout tests, human-confirmation tests for any later action, and UI accessibility/mobile tests. No paid external model is required for acceptance.

## 10. Recommended implementation order

1. **Phase 0 first:** establish migration, API, PostgreSQL, and browser regression gates before expanding schema or controls.
2. **Phase 1 tenancy next:** company scope must exist before new warehouse, supplier, purchase, or analytics records are created.
3. **Phase 2 inventory foundations:** establish warehouse balances and typed ledger before receiving purchase orders or making warehouse-aware predictions.
4. **Phase 3 purchasing:** use the ledger and tenant boundaries; enforce ADMIN approval at the API/service layer.
5. **Phase 4 data provenance:** connect a genuine demand source and measure coverage. Do not train/publish operational forecasts until this gate passes.
6. **Phase 5 forecasting:** benchmark only after governed history exists; use background execution as needed for actual workload.
7. **Phase 6 intelligence:** build risks/reorder from trusted demand, lead time, warehouse balances, and open supply. Recommendations remain advisory.
8. **Phase 7 reporting:** define financial policy and reconciliations before publishing finance-like totals.
9. **Phase 8 operations:** queue and notifications can begin alongside Phase 5 implementation when measured workload justifies it, but must be in place before expensive scheduled workloads or large exports ship.
10. **Phase 9 assistant last:** expose only governed, permission-aware data tools after stable reporting and audit controls exist.

## Audit limitations

This is a repository and current-state audit, not a penetration test, load test, accounting-policy review, or data-quality certification. Database-state statements reflect the most recently verified local state: Alembic at `0004_demand_observations` and zero demand observations. The roadmap does not modify `.env`, credentials, application code, migrations, or database records.
