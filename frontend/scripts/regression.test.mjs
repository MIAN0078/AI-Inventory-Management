import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { escapeCsvCell } from "../src/lib/csv.mjs";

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

test("navigation exposes implemented views and routes selection to their content", () => {
  const navItems = page.match(/const navItems = \[([\s\S]*?)\n\];/);
  assert.ok(navItems, "navigation item definitions are missing");

  for (const [label, id] of [
    ["Overview", "overview"],
    ["Products", "products"],
    ["Inventory", "inventory"],
    ["Stock movements", "movements"],
    ["Suppliers", "suppliers"],
    ["Purchase Orders", "purchase-orders"],
    ["Analytics", "analytics"],
    ["AI Forecasting", "forecasting"],
    ["Reports", "reports"],
  ]) {
    assert.ok(
      navItems[1].includes(`{ label: "${label}", id: "${id}"`),
      `missing navigation destination: ${label}`,
    );
  }

  const navigationHandler = page.match(
    /<a key=\{item\.label\} href="#"([\s\S]*?)aria-current=/,
  );
  assert.ok(navigationHandler, "navigation links are missing their click handler");
  assert.match(navigationHandler[1], /event\.preventDefault\(\)/);
  assert.match(navigationHandler[1], /onNavigate\(item\.id\)/);
  assert.match(navigationHandler[1], /item\.id === "reports"[\s\S]*?onReport\(\)/);
  assert.match(page, /onNavigate=\{id => \{\s*setActive\(id\)/);
});

test("product form and actions remain connected to create, edit, adjustment, and archive APIs", () => {
  for (const fn of ["createProduct", "updateProduct", "adjustStock", "deleteProduct"]) {
    assert.ok(api.includes(`export const ${fn} =`), `missing API function ${fn}`);
    assert.ok(page.includes(`${fn}(`), `UI no longer calls ${fn}`);
  }
  assert.match(page, /user\.role === "ADMIN"/);
  assert.match(page, /window\.confirm\(/);
});

test("catalog filters, sorting, and page controls update the displayed rows", () => {
  assert.match(page, /setQuery\(event\.target\.value\); setPage\(1\)/);
  assert.match(page, /setCategoryFilter\(event\.target\.value\); setPage\(1\)/);
  assert.match(page, /setStatusFilter\(event\.target\.value\); setPage\(1\)/);
  assert.match(page, /setSortBy\(event\.target\.value\); setPage\(1\)/);
  assert.match(
    page,
    /const visible = matched\.slice\(\(currentPage\s*-\s*1\)\s*\*\s*pageSize,\s*currentPage\s*\*\s*pageSize\)/,
  );
  assert.match(page, /disabled=\{currentPage <= 1\} onClick=\{\(\) => setPage\(currentPage\s*-\s*1\)\}/);
  assert.match(page, /disabled=\{currentPage >= pageCount\} onClick=\{\(\) => setPage\(currentPage\s*\+\s*1\)\}/);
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

test("CSV export neutralizes formula-like text and preserves CSV quoting", () => {
  for (const value of [
    "=1+1",
    "+SUM(A1:A2)",
    "-1+1",
    "@SUM(A1:A2)",
    "\t=1+1",
    "\r=1+1",
    "\n=1+1",
    " \uFEFF=1+1",
  ]) {
    const escaped = `'${value}`.replaceAll('"', '""');
    assert.equal(escapeCsvCell(value), `"${escaped}"`);
  }

  assert.equal(escapeCsvCell('Acme, "North"'), '"Acme, ""North"""');
  assert.equal(escapeCsvCell(-2), '"-2"');
  assert.match(page, /import \{ escapeCsvCell \} from "@\/lib\/csv\.mjs"/);
  assert.match(page, /\.map\(escapeCsvCell\)\.join\(","\)/);
});
