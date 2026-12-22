# Stockwise project audit

Audit and implementation review: 2026-12-18.

## Scope

Reviewed the app/API structure, schemas and ORM, migrations, authentication and authorization, Redis use, CORS/configuration, frontend state and API calls, tests, environment examples, and run instructions. Preserved both root `AGENTS.md` and the Next.js-managed `frontend/AGENTS.md`.

## Findings and fixes

- **Dashboard data and arithmetic:** The supplied example (`10` units at `$150,050`) multiplies to `$1,500,500`; the arithmetic is internally consistent, while the entered unit price may be wrong. PostgreSQL could not be reached from this execution environment, so the actual Wireless Mouse row and its source price could not be inspected. No product rows were changed. Dashboard totals now come from database aggregates over active products; valuation uses `NUMERIC(12,2)` unit price × integer quantity, and the weighted average is total value ÷ total units.
- **Safe price correction:** Confirm the SKU and intended price against an invoice/catalog, then update only the unit price through the authenticated admin API: `PATCH /products/{id}` with `{"unit_price":"<verified price>"}`. Do not infer a correction from the suspicious display alone. Quantity remains unchanged. A read-only SQL query to inspect the row is included below.
- **Misleading/stale dashboard values:** Replaced client-only sample totals with an authenticated summary endpoint. Active product count, units, value, average value, health counts, top products, replenishment list, and recent stock movements use PostgreSQL records; archived products are excluded. The frontend retrieves every page of the active catalog before filtering, sorting, export, and UI pagination.
- **Price/unit handling:** The product form sends monetary inputs as decimal strings, schemas validate decimal precision and integer stock fields, and the ORM stores prices as `NUMERIC(12,2)`. Selling `unit_price` is distinct from optional `cost_price`; supplier name is also optional. Migration `0002_product_cost_supplier` adds nullable columns and preserves existing rows.
- **Stock safety and traceability:** Product creation records opening stock as an adjustment. Receipts and reductions lock the product row, reject negative resulting quantities, update quantity and movement in the same transaction, and attribute movements to the current user. The adjustment history is paginated and the UI shows actor, reason, delta, time, and resulting balance. Unique SKU/email indexes and database quantity checks remain in place.
- **Authentication:** Passwords use the recommended Argon2 hash. Initial admin creation is PostgreSQL-advisory-lock serialized and closes after the first account. ADMIN-only writes are enforced by backend dependencies. Browser JWTs now use an HttpOnly, SameSite Strict cookie; tokens are not placed in JavaScript storage or returned in the login body. Bearer authentication remains available to API clients. Placeholder/short JWT secrets and non-HMAC algorithms are rejected. The ignored local `.env` received a newly generated JWT secret because the prior effective fallback was a known placeholder; its value was not displayed or committed. This invalidates any tokens signed with that placeholder.
- **Redis and readiness:** `/health/ready` checks PostgreSQL and calls Redis `PING` through the configured `REDIS_URL`, closing its client afterward. Redis client import is lazy so API import and unit tests do not require a live Redis socket.
- **Frontend quality:** Added responsive filters, sorting, UI pagination, product create/edit/archive, stock adjustment, per-product movement history, CSV export, accessible labels/dialog semantics/Escape closing, loading skeletons, empty states, and success/error feedback. Added standard browser security headers. Removed AI wording from the interface because no AI model is implemented.
- **Migration source:** The initial schema is retained. The second migration is additive; the live database was not available here, so no migration was applied to user data.

## Wireless Mouse inspection query

When PostgreSQL is available, this read-only query reports the stored values without changing them:

```sql
SELECT id, sku, name, quantity_on_hand, unit_price, reorder_level, is_active
FROM products
WHERE lower(name) LIKE '%wireless mouse%'
ORDER BY id;
```

Compare `unit_price` to the source of truth before changing it. The application does not assume the intended value is `$150.05` or any other amount.

## Verification

- Backend: `py -m pytest` passed (19 tests); `py -m compileall -q app migrations tests` passed. The suite covers settings/secret validation, JWT cookie setup/login/logout, role checks, product CRUD and SKU conflicts, stock adjustment validation and attribution, summary arithmetic, archived-product exclusion, Redis URL plumbing, health/readiness, and route registration. Tests use isolated SQLite; they do not prove PostgreSQL locking or migration behavior.
- Frontend: `npm.cmd run typecheck`, `npm.cmd run lint`, and `npm.cmd run build` all passed. The build generated the dashboard and not-found routes.
- Alembic: `py -m alembic upgrade head --sql` generated SQL through `0003_stock_movement_indexes`. This validates migration ordering and SQL generation only; it does not apply migrations to PostgreSQL.
- Live PostgreSQL migration, actual Wireless Mouse lookup, and Redis `PING` could not be verified from this execution environment. Docker Desktop's named pipe was unavailable and mapped localhost ports refused connections. The user reported successful service checks from their own terminal; those service results do not prove this tool runtime could connect.

## AI scope and remaining limitations

There is no trained model, demand forecast, stockout probability, or anomaly model in this version. Health and replenishment are explicit deterministic threshold calculations, not AI predictions. The code keeps the dashboard summary and product routes as separate API boundaries so future forecasting, anomaly, or overstock providers can be added behind separate services once trustworthy historical data and validation criteria exist. No paid API is used.

Supplier is currently a name field, not a supplier entity/contact workflow. The catalog uses typed category strings rather than a separate category table. Login rate limiting and a full production account recovery workflow are not implemented. Production deployments must set `SECURE_COOKIES=true`, use HTTPS, and manage environment secrets outside source control.
