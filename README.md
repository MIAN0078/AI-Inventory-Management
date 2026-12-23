# Stockwise Inventory Management

Stockwise is an inventory management application with a Next.js dashboard, FastAPI API, PostgreSQL persistence, Alembic migrations, JWT authentication, and Redis readiness checks.

## Requirements

- Node.js 20.19 or newer and npm
- Python 3.11 or newer
- Docker Engine or Docker Desktop with Docker Compose

## Local environment and services

Docker Compose reads the root `.env`. On a clean checkout, create it from the safe example. Keep an existing `.env`; do not replace it. The API rejects placeholder JWT keys, so generate a new local key after creating the file:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
$jwtKey = py -c "import secrets; print(secrets.token_urlsafe(48))"
$envLines = [IO.File]::ReadAllLines('.env')
$envLines = $envLines | ForEach-Object { if ($_ -match '^JWT_SECRET_KEY=') { "JWT_SECRET_KEY=$jwtKey" } else { $_ } }
[IO.File]::WriteAllLines('.env', $envLines, [Text.UTF8Encoding]::new($false))
Remove-Variable jwtKey
docker compose up -d postgres redis
docker compose ps
```

The generated key stays in the ignored local `.env`; do not commit or share it. The Compose services bind to `127.0.0.1`, and PostgreSQL data persists in the `postgres_data` volume. Example database and Redis credentials are only for local development.

## Run the backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

The API listens at <http://localhost:8000>. OpenAPI documentation is at <http://localhost:8000/docs>. `/health` checks the API process. `/health/ready` checks PostgreSQL and Redis using `DATABASE_URL` and `REDIS_URL`.

The first visit to the dashboard offers **Create the initial admin**. That endpoint serializes first-run requests in PostgreSQL and is disabled once any user exists. Admins can create user accounts with `POST /auth/users`. Admins can create, edit, and archive products; both roles can view products and record stock adjustments.

Browser login uses an HttpOnly, SameSite Strict cookie. The JWT is not returned to or stored by frontend JavaScript. Set `SECURE_COOKIES=true` when serving over HTTPS; keep it false for local HTTP development. Use the same hostname for the frontend and API (the defaults use `localhost`). Non-browser clients may authenticate with a Bearer JWT.

## Run the frontend

In a second terminal:

```powershell
cd frontend
if (-not (Test-Path .env.local)) { Copy-Item .env.example .env.local }
npm.cmd install
npm.cmd run dev
```

Open <http://localhost:3000>. `NEXT_PUBLIC_API_URL` defaults to `http://localhost:8000`.

The dashboard gets inventory totals from the authenticated summary API and loads the complete active catalog through paginated product requests. It includes active product and unit totals, valuation, average unit value, stock health, low and out-of-stock alerts, top products, recent movements, 30-day received/removed totals, replenishment actions, product search/category/status filters, sorting, catalog pagination, CSV export, product create/edit/archive, stock adjustments, and per-product movement history.

Inventory valuation is `quantity_on_hand × unit_price` and uses the product selling price. `cost_price` is an optional separate field and is not used in valuation. Reorder alerts compare on-hand quantity with the saved reorder point; zero quantity is classified as out of stock. Archived products are excluded from active dashboard totals.

## Configuration

Environment variables are read from the process environment first, then the root `.env`, then `backend/.env` (later sources override earlier file values; process environment values take precedence):

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection URL |
| `REDIS_URL` | Redis connection URL, including local authentication if configured |
| `JWT_SECRET_KEY` | Random secret, at least 32 characters; example placeholders are rejected |
| `JWT_ALGORITHM` | HS256, HS384, or HS512 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT and cookie lifetime (1–1440 minutes) |
| `SECURE_COOKIES` | Set true behind HTTPS; false for localhost HTTP |
| `FRONTEND_ORIGIN` | Exact allowed browser origin for FastAPI CORS |
| `NEXT_PUBLIC_API_URL` | Browser API origin; defaults to `http://localhost:8000` |

Keep real credentials in ignored `.env` files. The committed `.env.example` files contain local-only examples and placeholders.

## Tests and builds

Run backend checks from `backend/`:

```powershell
py -m pytest -q
py -m compileall -q app migrations tests
alembic upgrade head --sql
```

The SQLite migration safety test is included in `pytest`. It rehearses the pre-tenancy migration path through `0004_demand_observations` on a temporary database; the later tenancy migration uses PostgreSQL-specific DDL. The opt-in PostgreSQL migration rehearsal upgrades a fresh, dedicated loopback test database through the current Alembic head and checks preservation of representative legacy rows. Neither test connects to or alters the configured application database. Do not run `alembic downgrade` against a database containing records.

Run frontend checks from `frontend/`:

```powershell
npm.cmd run test:regression
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
```

The backend tests use isolated SQLite databases for CRUD, authorization, stock, forecasting, and calculation checks. Frontend regression tests use Node's built-in test runner to check that the existing navigation, authentication, forms, filters, and chart components remain connected to their API/data contracts. These are source-level checks; they do not replace browser interaction tests. Apply migrations against the configured PostgreSQL service with `alembic upgrade head` only when intentionally deploying a schema upgrade.

## Migrations and API routes

The migration chain creates users, products, and stock adjustments, then adds product cost/supplier fields, stock-history indexes, and an additive daily demand observations table. The forecasting migration does not rewrite or delete existing inventory records:

```powershell
cd backend
alembic upgrade head
```

Key routes include `POST /auth/setup`, `POST /auth/login`, `GET /auth/me`, `POST /auth/logout`, `GET /dashboard/summary`, product CRUD under `/products`, paginated stock history under `/products/{id}/adjustments`, and stock adjustments via `POST /products/{id}/adjustments`. Authenticated forecasting routes are `GET /forecasting/summary?horizon_days=7|15|30`, `GET /forecasting/products/{product_id}?horizon_days=7|15|30`, and `POST /forecasting/demand`.

## AI scope and known limits

Stock adjustments are not sales records and are never used as demand by the forecaster. No sales/demand history is available from the existing product or stock APIs. The authenticated demand import accepts actual, completed daily demand from an existing sales or fulfillment source. Its CSV header is `sku,demand_date,units,source`; every product/date pair is unique, and explicit zero-demand days should be included where verified.

The forecasting module uses a per-product scikit-learn Ridge regression with a linear time trend and weekday sine/cosine features. It requires 28 consecutive completed demand days, with the latest observation no more than seven days old. It evaluates the latest seven days chronologically, fitting the scaler and model only on earlier observations, then refits on all available consecutive history for 7, 15, or 30-day estimates. There is no confidence interval because this model does not have a statistically calibrated prediction interval. Projected stock is current recorded stock minus estimated demand (clamped at zero); reorder suggestions target forecast demand plus the saved reorder point. These are planning estimates, not purchase orders. Models are calculated on request in FastAPI's synchronous worker pool and are not persisted; only supplied demand observations are stored.

No forecast is presented until verified data meets the minimum coverage and freshness checks. No paid service or external AI API is used.
