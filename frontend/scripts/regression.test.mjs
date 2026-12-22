import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

const page = await readFile(new URL("../src/app/page.tsx", import.meta.url), "utf8");
const api = await readFile(new URL("../src/lib/api.ts", import.meta.url), "utf8");
const dashboardCharts = await readFile(new URL("../src/components/dashboard-charts.tsx", import.meta.url), "utf8");
const forecastingPage = await readFile(new URL("../src/components/forecasting-page.tsx", import.meta.url), "utf8");
const demandChart = await readFile(new URL("../src/components/demand-chart.tsx", import.meta.url), "utf8");

test("authentication UI calls the existing login, setup, current-user, and logout APIs", () => {
  assert.match(page, /setupAdmin\(email, password\) : await signIn\(email, password\)/);
  assert.match(page, /await getCurrentUser\(\)/);
  assert.match(api, /request<SessionResponse>\("\/auth\/login"/);
  assert.match(api, /request<SessionResponse>\("\/auth\/setup"/);
  assert.match(api, /request<User>\("\/auth\/me"\)/);
  assert.match(api, /request<void>\("\/auth\/logout"/);
  assert.match(api, /credentials: "include"/);
});

test("navigation keeps supported pages actionable and unsupported destinations disabled", () => {
  for (const label of ["Overview", "Products", "Inventory", "Stock movements", "Analytics", "AI Forecasting"]) {
    assert.ok(page.includes(`label: "${label}"`), `missing navigation item: ${label}`);
  }
  assert.match(page, /aria-disabled="true"/);
  assert.match(page, /label: "Suppliers"/);
  assert.match(page, /label: "Settings"/);
});

test("product form and actions remain connected to create, edit, adjustment, and archive APIs", () => {
  for (const fn of ["createProduct", "updateProduct", "adjustStock", "deleteProduct"]) {
    assert.ok(api.includes(`export const ${fn} =`), `missing API function ${fn}`);
    assert.ok(page.includes(`${fn}(`), `UI no longer calls ${fn}`);
  }
  assert.match(page, /user\.role === "ADMIN"/);
  assert.match(page, /window\.confirm\(/);
});

test("catalog regression wiring retains search, category/status filters, sorting, and pagination", () => {
  for (const marker of ["setQuery", "setCategoryFilter", "setStatusFilter", "setSortBy", "setPage(currentPage-1)", "setPage(currentPage+1)"]) {
    assert.ok(page.includes(marker), `missing catalog interaction ${marker}`);
  }
  assert.match(page, /aria-label="Filter by category"/);
  assert.match(page, /aria-label="Filter by stock status"/);
  assert.match(page, /aria-label="Sort products"/);
});

test("dashboard charts use real API response fields and have empty states", () => {
  assert.match(page, /<InventoryOverviewChart data=\{summary\.inventory_trend_30d\}/);
  assert.match(page, /<TopProductsChart products=\{topProducts\}/);
  assert.match(dashboardCharts, /ResponsiveContainer/);
  assert.match(dashboardCharts, /LineChart/);
  assert.match(dashboardCharts, /BarChart/);
  assert.match(dashboardCharts, /Movement history is not available yet/);
  assert.match(dashboardCharts, /No product inventory to chart/);
});

test("forecast controls retain horizon, import, real API data, and unavailable chart states", () => {
  for (const marker of ["setHorizon(days)", "importDemandObservations", "getForecastSummary", "Import daily demand history"]) {
    assert.ok(forecastingPage.includes(marker), `missing forecast interaction ${marker}`);
  }
  assert.match(api, /request<ForecastSummary>\(`\/forecasting\/summary\?/);
  assert.match(demandChart, /ResponsiveContainer/);
  assert.match(forecastingPage, /No product forecast is available yet/);
});
