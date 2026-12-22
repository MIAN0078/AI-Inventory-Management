"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, ArrowDownRight, BrainCircuit, Check, Database, Download, FileUp, Package, RefreshCw, ShieldAlert, TrendingUp } from "lucide-react";
import {
  DemandObservationInput,
  ForecastHorizon,
  ForecastSummary,
  Product,
  ProductForecastDetail,
  getForecastSummary,
  getProductForecast,
  importDemandObservations,
} from "@/lib/api";
import DemandChart from "@/components/demand-chart";

const currency = new Intl.NumberFormat("en-US", { style: "decimal", maximumFractionDigits: 1 });
const horizons: ForecastHorizon[] = [7, 15, 30];
const templateCsv = "sku,demand_date,units,source\r\n";

function errorText(error: unknown) {
  return error instanceof Error ? error.message : "The request could not be completed.";
}

function parseCsv(text: string): DemandObservationInput[] {
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  for (let index = 0; index < text.length; index += 1) {
    const character = text[index];
    if (quoted && character === '"' && text[index + 1] === '"') { cell += '"'; index += 1; }
    else if (character === '"') quoted = !quoted;
    else if (character === "," && !quoted) { row.push(cell); cell = ""; }
    else if ((character === "\n" || character === "\r") && !quoted) {
      if (character === "\r" && text[index + 1] === "\n") index += 1;
      row.push(cell); cell = "";
      if (row.some(value => value.trim())) rows.push(row);
      row = [];
    } else cell += character;
  }
  if (quoted) throw new Error("The CSV contains an unclosed quoted field.");
  if (cell || row.length) { row.push(cell); if (row.some(value => value.trim())) rows.push(row); }
  if (rows.length < 2) throw new Error("Add at least one actual daily demand record below the CSV header.");
  const headers = rows[0].map(value => value.replace(/^\uFEFF/, "").trim().toLowerCase());
  const indexes = ["sku", "demand_date", "units", "source"].map(name => headers.indexOf(name));
  if (indexes.some(index => index < 0)) throw new Error("The CSV must include sku, demand_date, units, and source columns.");
  if (rows.length - 1 > 5000) throw new Error("Import no more than 5,000 daily observations at a time.");

  const observations = rows.slice(1).map((values, index) => {
    const [sku, demandDate, unitText, source] = indexes.map(column => values[column]?.trim() ?? "");
    if (!sku || !source || !/^\d{4}-\d{2}-\d{2}$/.test(demandDate)) {
      throw new Error(`Row ${index + 2} needs a SKU, source, and date in YYYY-MM-DD format.`);
    }
    const parsedDate = new Date(`${demandDate}T00:00:00Z`);
    if (Number.isNaN(parsedDate.valueOf()) || parsedDate.toISOString().slice(0, 10) !== demandDate || demandDate >= new Date().toISOString().slice(0, 10)) {
      throw new Error(`Row ${index + 2} must contain a valid completed date in the past.`);
    }
    if (!/^\d+$/.test(unitText)) throw new Error(`Row ${index + 2} units must be a whole number greater than or equal to zero.`);
    return { sku, demand_date: demandDate, units: Number(unitText), source };
  });
  return observations;
}

function SummaryCard({ label, value, detail, icon: Icon, tone }: { label: string; value: string; detail: string; icon: typeof Package; tone: string }) {
  return <article className="forecast-metric"><div className="flex items-start justify-between gap-3"><div><p className="text-xs font-medium text-slate-500">{label}</p><p className="mt-3 text-[26px] font-semibold tracking-tight text-slate-950">{value}</p></div><span className={`forecast-metric-icon ${tone}`}><Icon size={18}/></span></div><p className="mt-2 text-[11px] leading-5 text-slate-400">{detail}</p></article>;
}

function riskClass(risk: ProductForecastDetail["stockout_risk"]) {
  return risk === "high" ? "forecast-risk forecast-risk-high" : risk === "watch" ? "forecast-risk forecast-risk-watch" : "forecast-risk forecast-risk-low";
}

export default function ForecastingPage({ products }: { products: Product[] }) {
  const [horizon, setHorizon] = useState<ForecastHorizon>(7);
  const [summary, setSummary] = useState<ForecastSummary | null>(null);
  const [selectedProductId, setSelectedProductId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ProductForecastDetail | null>(null);
  const [completedSummaryKey, setCompletedSummaryKey] = useState("");
  const [completedDetailKey, setCompletedDetailKey] = useState("");
  const [detailProductId, setDetailProductId] = useState<number | null>(null);
  const [detailResultKey, setDetailResultKey] = useState("");
  const [importing, setImporting] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [reload, setReload] = useState(0);
  const fileRef = useRef<HTMLInputElement>(null);
  const summaryKey = `${horizon}:${reload}`;
  const detailKey = `${selectedProductId ?? "none"}:${horizon}:${reload}`;
  const loading = completedSummaryKey !== summaryKey;
  const detailLoading = Boolean(selectedProductId) && completedDetailKey !== detailKey;
  const visibleSummary = summary?.horizon_days === horizon ? summary : null;
  const visibleDetail = detailProductId === selectedProductId && detailResultKey === detailKey ? detail : null;

  useEffect(() => {
    let active = true;
    getForecastSummary(horizon)
      .then(result => {
        if (!active) return;
        setError("");
        setSummary(result);
        const forecastable = result.products.filter(product => product.forecast_status === "available");
        setSelectedProductId(current => forecastable.some(product => product.product_id === current) ? current : forecastable[0]?.product_id ?? null);
      })
      .catch(failure => { if (active) setError(errorText(failure)); })
      .finally(() => { if (active) setCompletedSummaryKey(summaryKey); });
    return () => { active = false; };
  }, [horizon, reload, summaryKey]);

  useEffect(() => {
    if (!selectedProductId) return;
    let active = true;
    getProductForecast(selectedProductId, horizon)
      .then(result => { if (active) { setDetail(result); setDetailProductId(selectedProductId); setDetailResultKey(detailKey); } })
      .catch(failure => { if (active) setError(errorText(failure)); })
      .finally(() => { if (active) setCompletedDetailKey(detailKey); });
    return () => { active = false; };
  }, [horizon, reload, selectedProductId, detailKey]);

  const reorderRows = useMemo(() => visibleSummary?.products.filter(product => product.forecast_status === "available" && (product.suggested_reorder_units ?? 0) > 0) ?? [], [visibleSummary]);
  const unavailableCount = visibleSummary?.unavailable_products ?? 0;

  const downloadTemplate = useCallback(() => {
    const url = URL.createObjectURL(new Blob([templateCsv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "stockwise-actual-demand-template.csv";
    link.click();
    URL.revokeObjectURL(url);
  }, []);

  async function importFile(file: File | undefined) {
    if (!file) return;
    setError("");
    setNotice("");
    setImporting(true);
    try {
      const observations = parseCsv(await file.text());
      if (!window.confirm(`Import ${observations.length.toLocaleString()} completed daily demand records from ${file.name}? Confirm these values come from actual sales or fulfilled demand; stock adjustments are not accepted as demand.`)) return;
      const result = await importDemandObservations(observations);
      setNotice(`${result.imported_count.toLocaleString()} actual demand observations imported (${result.earliest_date} to ${result.latest_date}).`);
      setReload(value => value + 1);
    } catch (failure) { setError(errorText(failure)); }
    finally { setImporting(false); if (fileRef.current) fileRef.current.value = ""; }
  }

  return <section id="forecasting" className="space-y-5">
    <header className="page-intro !pb-2"><div><div className="flex items-center gap-2"><span className="eyebrow">INVENTORY INTELLIGENCE</span><span className={`forecast-model-badge ${visibleSummary?.model_status === "ready" ? "forecast-model-ready" : "forecast-model-pending"}`}><i/>{visibleSummary?.model_status === "ready" ? "Model active" : loading ? "Loading model status" : "Model status unavailable"}</span></div><h1 className="mt-2 text-[28px] font-semibold tracking-[-.045em] text-slate-950 sm:text-[34px]">AI demand forecasting</h1><p className="mt-1.5 max-w-2xl text-sm leading-6 text-slate-500">Product-level demand estimates and stock risk, based on recorded daily demand only.</p></div><button type="button" onClick={() => setReload(value => value + 1)} disabled={loading} className="button-secondary"><RefreshCw size={14} className={loading ? "animate-spin" : ""}/> Refresh forecasts</button></header>

    {error && <div role="alert" className="alert-banner alert-error"><AlertTriangle size={16}/><span className="flex-1">{error}</span><button type="button" onClick={() => setError("")} aria-label="Dismiss error">×</button></div>}
    {notice && <div role="status" className="alert-banner alert-success"><Check size={16}/><span className="flex-1">{notice}</span><button type="button" onClick={() => setNotice("")} aria-label="Dismiss message">×</button></div>}

    <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <SummaryCard label="Forecastable products" value={loading ? "…" : visibleSummary ? visibleSummary.forecastable_products.toLocaleString() : "—"} detail={visibleSummary ? `${visibleSummary.demand_observation_count.toLocaleString()} explicit daily demand records` : "Forecast summary unavailable"} icon={BrainCircuit} tone="forecast-tone-blue"/>
      <SummaryCard label="Predicted demand" value={visibleSummary?.predicted_demand_units == null ? "—" : currency.format(visibleSummary.predicted_demand_units)} detail={visibleSummary?.forecastable_products ? `Expected units over ${horizon} days · forecast only` : "Unavailable until verified demand history is recorded"} icon={TrendingUp} tone="forecast-tone-violet"/>
      <SummaryCard label="Stockout risks" value={visibleSummary?.high_stockout_risk_products == null ? "—" : visibleSummary.high_stockout_risk_products.toLocaleString()} detail={visibleSummary?.forecastable_products ? "Products where forecast demand exceeds current stock" : "Risk is not estimated without a valid forecast"} icon={ShieldAlert} tone="forecast-tone-rose"/>
      <SummaryCard label="Suggested reorder units" value={visibleSummary?.suggested_reorder_units == null ? "—" : visibleSummary.suggested_reorder_units.toLocaleString()} detail={visibleSummary?.forecastable_products ? `Forecast demand plus saved reorder point · ${horizon}-day horizon` : "No order quantity is suggested without demand data"} icon={ArrowDownRight} tone="forecast-tone-amber"/>
    </section>

    <section className="grid gap-5 xl:grid-cols-[1.5fr_.8fr]">
      <article className="panel min-w-0"><div className="mb-5 flex flex-wrap items-start justify-between gap-4"><div><p className="eyebrow">Demand profile</p><h2 className="mt-1 text-lg font-semibold tracking-tight text-slate-950">Product demand forecast</h2><p className="mt-1 text-xs text-slate-500">Recorded daily units and estimated future demand</p></div><div className="flex rounded-lg border border-slate-200 bg-slate-50 p-1" aria-label="Forecast horizon">{horizons.map(days => <button key={days} type="button" aria-pressed={horizon === days} onClick={() => setHorizon(days)} className={`forecast-horizon ${horizon === days ? "forecast-horizon-active" : ""}`}>{days} days</button>)}</div></div>
        {visibleSummary?.forecastable_products ? <><label className="mb-3 flex max-w-md flex-col gap-1 text-[10px] font-semibold uppercase tracking-wide text-slate-400">Product<select aria-label="Select forecast product" className="filter-select mt-1 w-full max-w-md text-xs normal-case tracking-normal" value={selectedProductId ?? ""} onChange={event => setSelectedProductId(Number(event.target.value))}>{visibleSummary.products.filter(product => product.forecast_status === "available").map(product => <option key={product.product_id} value={product.product_id}>{product.name} · {product.sku}</option>)}</select></label>
          {detailLoading ? <div className="h-[310px] animate-pulse rounded-xl bg-slate-50"/> : visibleDetail ? <DemandChart history={visibleDetail.demand_history} forecast={visibleDetail.daily_forecast}/> : null}
          {visibleDetail && <p className="mt-2 text-[11px] text-slate-400">Evaluation: 7-day chronological holdout · MAE {visibleDetail.evaluation_mae_units?.toFixed(2) ?? "—"} units{visibleDetail.evaluation_wape_percent == null ? "" : ` · WAPE ${visibleDetail.evaluation_wape_percent.toFixed(1)}%`} · no prediction interval is reported.</p>}
        </> : <div className="forecast-empty"><span><TrendingUp size={21}/></span><h3>No product forecast is available yet</h3><p>Import verified daily demand records. Stock adjustments are deliberately excluded because they are not labelled as sales.</p><button type="button" onClick={() => fileRef.current?.click()} className="button-primary mt-3"><FileUp size={15}/> Import demand history</button></div>}
      </article>

      <article className="panel"><div className="mb-5"><p className="eyebrow">Model information</p><h2 className="mt-1 text-lg font-semibold tracking-tight text-slate-950">Data &amp; methodology</h2><p className="mt-1 text-xs text-slate-500">Forecasts are estimates, never confirmed inventory.</p></div>
        <div className="space-y-3"><div className="forecast-info-row"><span className="forecast-info-icon"><BrainCircuit size={15}/></span><div><p className="forecast-info-label">Model</p><p className="forecast-info-value">Weekly trend regression</p><p className="forecast-info-detail">Ridge trend with weekday seasonality</p></div></div><div className="forecast-info-row"><span className="forecast-info-icon"><Database size={15}/></span><div><p className="forecast-info-label">Verified demand records</p><p className="forecast-info-value">{visibleSummary ? visibleSummary.demand_observation_count.toLocaleString() : "—"}</p><p className="forecast-info-detail">Latest: {visibleSummary?.latest_demand_date ?? "No recorded date"}</p></div></div><div className="forecast-info-row"><span className="forecast-info-icon"><Package size={15}/></span><div><p className="forecast-info-label">Minimum history</p><p className="forecast-info-value">28 consecutive completed days</p><p className="forecast-info-detail">Latest observation must be within 7 days.</p></div></div></div>
        <div className="mt-5 rounded-xl border border-indigo-100 bg-indigo-50/70 p-3.5"><p className="text-[11px] font-semibold text-indigo-950">{visibleSummary?.model_name ?? "Weekly trend regression"} · {visibleSummary?.model_version ?? "ridge-weekday-trend-v1"}</p><p className="mt-1.5 text-[10px] leading-5 text-indigo-950/70">{visibleSummary?.evaluation_method ?? "The latest seven consecutive days are held out chronologically before fitting the final model."}</p></div>
      </article>
    </section>

    <details className="panel demand-import-panel" open={unavailableCount > 0 && (visibleSummary?.demand_observation_count ?? 0) === 0}><summary className="flex cursor-pointer list-none flex-wrap items-center justify-between gap-3"><div><p className="eyebrow">Actual data source</p><h2 className="mt-1 text-base font-semibold text-slate-950">Import daily demand history</h2><p className="mt-1 text-xs text-slate-500">Use confirmed sales or fulfilled-demand exports. No stock-adjustment inference is performed.</p></div><span className="button-secondary"><FileUp size={14}/> Choose CSV</span></summary><div className="mt-4 border-t border-slate-100 pt-4"><div className="flex flex-wrap items-center justify-between gap-3"><p className="max-w-2xl text-xs leading-5 text-slate-500">Required columns: <code>sku,demand_date,units,source</code>. One completed date per active product, including explicit zero-demand days. Dates must be in the past. Duplicate product/date rows are rejected and existing history is never overwritten.</p><button type="button" onClick={downloadTemplate} className="button-secondary"><Download size={14}/> Download CSV header</button></div><input ref={fileRef} type="file" accept=".csv,text/csv" aria-label="Import verified daily demand CSV" className="mt-4 block w-full max-w-lg text-xs text-slate-500 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-blue-700 hover:file:bg-blue-100" onChange={event => void importFile(event.target.files?.[0])}/>{importing && <p role="status" className="mt-3 text-xs text-blue-700">Validating and importing recorded demand…</p>}</div></details>

    <section className="panel !p-0"><div className="flex flex-wrap items-end justify-between gap-3 border-b border-slate-100 px-5 py-5 sm:px-6"><div><p className="eyebrow">Product intelligence</p><h2 className="mt-1 text-lg font-semibold tracking-tight text-slate-950">Product-wise forecast</h2><p className="mt-1 text-xs text-slate-500">Current stock is confirmed; future demand and ending stock are estimates.</p></div><span className="rounded-md bg-slate-100 px-2 py-1 text-[10px] font-medium text-slate-500">{horizon}-day horizon</span></div>
      <div className="overflow-x-auto"><table className="forecast-table"><thead><tr><th>Product</th><th>Actual stock</th><th>Demand estimate</th><th>Est. ending stock</th><th>Risk</th><th>Suggested reorder</th><th>Data status</th></tr></thead><tbody>{loading ? <tr><td colSpan={7}><div className="h-16 animate-pulse rounded bg-slate-50"/></td></tr> : (visibleSummary?.products.length ? visibleSummary.products.map(product => <tr key={product.product_id}><td><span className="block text-xs font-semibold text-slate-800">{product.name}</span><span className="mt-1 block text-[10px] text-slate-400">{product.sku}</span></td><td><span className="font-semibold text-slate-700">{product.current_stock_units.toLocaleString()}</span><span className="ml-1 text-[10px] text-slate-400">units</span></td><td>{product.forecast_status === "available" ? `${currency.format(product.predicted_demand_units ?? 0)} units` : "—"}</td><td>{product.forecast_status === "available" ? `${currency.format(product.estimated_stock_after_horizon ?? 0)} units` : "—"}</td><td>{product.forecast_status === "available" && product.stockout_risk ? <span className={riskClass(product.stockout_risk)}>{product.stockout_risk === "high" ? "Stockout risk" : product.stockout_risk === "watch" ? "Watch" : "Low risk"}</span> : <span className="text-[10px] text-slate-400">Unavailable</span>}</td><td>{product.forecast_status === "available" ? `${(product.suggested_reorder_units ?? 0).toLocaleString()} units` : "—"}</td><td><span className={`forecast-data-status ${product.forecast_status === "available" ? "forecast-data-ready" : "forecast-data-missing"}`}>{product.forecast_status === "available" ? `${product.history_days} days ready` : product.unavailable_reason}</span></td></tr>) : <tr><td colSpan={7} className="py-10 text-center text-xs text-slate-400">{visibleSummary ? products.length ? "No active product data was returned." : "Add active products before recording demand." : "Forecast table unavailable"}</td></tr>)}</tbody></table></div>
    </section>

    <section className="panel"><div className="mb-4 flex items-center gap-2"><span className="grid h-8 w-8 place-items-center rounded-lg bg-blue-50 text-blue-700"><ArrowDownRight size={16}/></span><div><p className="eyebrow">Planning support</p><h2 className="mt-1 text-base font-semibold text-slate-950">Forecast-based reorder suggestions</h2></div></div>
      {reorderRows.length ? <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{reorderRows.map(product => <article key={product.product_id} className="reorder-card"><div className="flex items-start justify-between gap-3"><div className="min-w-0"><p className="truncate text-sm font-semibold text-slate-800">{product.name}</p><p className="mt-1 text-[10px] text-slate-400">{product.sku} · {horizon}-day forecast</p></div><span className={riskClass(product.stockout_risk)}>{product.stockout_risk === "high" ? "Stockout risk" : product.stockout_risk === "watch" ? "Watch" : "Low risk"}</span></div><div className="mt-3 flex items-end justify-between border-t border-slate-100 pt-3"><div><p className="text-[10px] text-slate-400">Estimated demand · current stock</p><p className="mt-1 text-xs font-semibold text-slate-700">{currency.format(product.predicted_demand_units ?? 0)} · {product.current_stock_units.toLocaleString()} units</p></div><p className="text-right text-sm font-semibold text-blue-700">+{product.suggested_reorder_units?.toLocaleString()}<span className="block text-[9px] font-medium text-slate-400">suggested units</span></p></div></article>)}</div> : <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 px-4 py-4"><span className="grid h-9 w-9 place-items-center rounded-lg bg-white text-slate-400"><Check size={16}/></span><div><p className="text-sm font-semibold text-slate-700">No forecast-based reorder suggestions</p><p className="mt-0.5 text-xs text-slate-500">Suggestions appear only for products with enough recent actual demand history.</p></div></div>}
    </section>
  </section>;
}
