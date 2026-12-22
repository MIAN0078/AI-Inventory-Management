
$ErrorActionPreference = "Stop"

$root = "C:\Users\Consultancy\Desktop\AI-Inventory-Management"
$pagePath = Join-Path $root "frontend\src\app\page.tsx"
$cssPath = Join-Path $root "frontend\src\app\globals.css"

if (!(Test-Path $pagePath) -or !(Test-Path $cssPath)) {
    throw "Project files not found. Check the project path."
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
Copy-Item $pagePath "$pagePath.backup_$stamp"
Copy-Item $cssPath "$cssPath.backup_$stamp"

$page = Get-Content $pagePath -Raw

$pattern = '(?s)<section id="overview".*?<footer className="flex flex-wrap.*?</footer>'

$replacement = @'
<section id="overview" className="page-intro dashboard-welcome">
  <div>
    <div className="flex items-center gap-2">
      <span className="eyebrow">INVENTORY OVERVIEW</span>
      <span className="live-pill"><i/>Live data</span>
    </div>
    <h1 className="mt-2 text-[28px] font-semibold tracking-[-.045em] text-slate-950 sm:text-[34px]">
      Welcome back, {user.email.split("@")[0]}
    </h1>
    <p className="mt-1.5 text-sm text-slate-500">Your inventory performance and stock priorities, all in one place.</p>
    <p className="mt-3 flex items-center gap-2 text-xs font-medium text-slate-400">
      <CalendarDays size={14} className="text-blue-500"/>{currentDate}
    </p>
  </div>
  <div className="flex gap-2">
    <button className="button-secondary hidden sm:inline-flex" onClick={exportCsv}>
      <Download size={15}/> Export report
    </button>
    {user.role === "ADMIN" && (
      <button className="button-primary" onClick={()=>setProductDialog("new")}>
        <Plus size={16}/> Add product
      </button>
    )}
  </div>
</section>

{pageError && <div role="alert" className="alert-banner alert-error mb-5"><AlertCircle size={16}/><span className="flex-1">{pageError}</span><button onClick={()=>setPageError("")} aria-label="Dismiss error"><X size={15}/></button></div>}
{notice && <div role="status" className="alert-banner alert-success mb-5"><Check size={16}/><span className="flex-1">{notice}</span><button onClick={()=>setNotice("")} aria-label="Dismiss message"><X size={15}/></button></div>}

<section className="dashboard-kpis grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
  <MetricCard label="Inventory value" value={Math.abs(Number(summary.inventory_value)) >= 1_000_000 ? shortCurrency.format(Number(summary.inventory_value)) : currency.format(Number(summary.inventory_value))} valueTitle={currency.format(Number(summary.inventory_value))} detail="Current stock value" icon={BarChart3} color="icon-blue"/>
  <MetricCard label="Active products" value={summary.total_products.toLocaleString()} detail="Active catalog items" icon={Package} color="icon-violet" onClick={()=>{document.getElementById("products")?.scrollIntoView({behavior:"smooth"});setActive("products");}}/>
  <MetricCard label="Units in stock" value={summary.total_units.toLocaleString()} detail="Total available units" icon={Boxes} color="icon-cyan" onClick={()=>{document.getElementById("inventory")?.scrollIntoView({behavior:"smooth"});setActive("inventory");}}/>
  <MetricCard label="Low stock" value={summary.low_stock_products.toLocaleString()} detail="Need replenishment" icon={Bell} color="icon-amber" onClick={()=>{setStatusFilter("low");document.getElementById("products")?.scrollIntoView({behavior:"smooth"});setActive("products");}}/>
  <MetricCard label="Out of stock" value={summary.out_of_stock_products.toLocaleString()} detail="Zero quantity items" icon={AlertTriangle} color="icon-rose" onClick={()=>{setStatusFilter("out");document.getElementById("products")?.scrollIntoView({behavior:"smooth"});setActive("products");}}/>
</section>

<section id="analytics" className="dashboard-primary-grid mt-6">
  <article className="panel dashboard-chart-panel">
    <SectionHeading eyebrow="PERFORMANCE ANALYTICS" title="Inventory Overview" detail="Daily stock value and units · last 30 days"/>
    <p className="mb-1 mt-1 text-[11px] text-slate-400">Value uses current unit prices; historical prices are not stored.</p>
    <InventoryOverviewChart data={summary.inventory_trend_30d}/>
  </article>

  <article className="panel dashboard-alert-panel">
    <SectionHeading eyebrow="ATTENTION REQUIRED" title="Stock Alerts" detail={`${summary.replenishment.length} products at or below reorder level`}/>
    <div className="dashboard-alert-summary">
      <div><span className="alert-dot alert-dot-amber"/><span>Low stock</span><strong>{summary.low_stock_products.toLocaleString()}</strong></div>
      <div><span className="alert-dot alert-dot-red"/><span>Out of stock</span><strong>{summary.out_of_stock_products.toLocaleString()}</strong></div>
    </div>
    <div className="dashboard-alert-list">
      {summary.replenishment.length === 0 ? (
        <div className="empty-state">
          <Check size={25}/>
          <p className="mt-3 font-semibold text-slate-800">All stock levels look good</p>
          <p className="mt-1 text-sm text-slate-500">No products currently need replenishment.</p>
        </div>
      ) : summary.replenishment.slice(0,4).map(product=>(
        <div className="dashboard-alert-item" key={product.id}>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold text-slate-800">{product.name}</p>
            <p className="mt-1 text-xs text-slate-400">{product.sku} · Reorder at {product.reorder_level}</p>
          </div>
          <div className="text-right">
            <strong className={product.quantity_on_hand===0?"text-rose-700":"text-amber-700"}>{product.quantity_on_hand} left</strong>
            <button className="dashboard-receive-link" onClick={()=>setStockProduct(products.find(item=>item.id===product.id)??product)}>Receive stock</button>
          </div>
        </div>
      ))}
    </div>
    <button className="dashboard-view-all" onClick={()=>{setStatusFilter("attention");document.getElementById("products")?.scrollIntoView({behavior:"smooth"});setActive("products");}}>
      View all stock alerts <ChevronRight size={15}/>
    </button>
  </article>
</section>

<section id="inventory" className="dashboard-secondary-grid mt-5">
  <article className="panel">
    <SectionHeading eyebrow="PRODUCT PERFORMANCE" title="Top Products" detail="Highest current inventory value · actual units on hand"/>
    <TopProductsChart products={topProducts}/>
  </article>

  <article className="panel">
    <SectionHeading eyebrow="STOCK HEALTH" title="Inventory Health" detail={`${total.toLocaleString()} active products by current stock status`}/>
    {total === 0 ? (
      <div className="empty-state">
        <Boxes size={26}/>
        <p className="mt-3 font-semibold text-slate-800">Your inventory is ready to take shape</p>
        <p className="mt-1 max-w-sm text-sm text-slate-500">Add products to see stock health and inventory distribution.</p>
      </div>
    ) : (
      <>
        <div className="inventory-health-bar dashboard-health-bar mt-8" role="img" aria-label={`Inventory health: ${summary.healthy_products} healthy, ${summary.low_stock_products} low stock, ${summary.out_of_stock_products} out of stock`}>
          {stockStatus.map(item=><div key={item.label} title={`${item.label}: ${item.count} products`} className={`${item.color} transition-all duration-500`} style={{width:`${(item.count/total)*100}%`}}/>)}
        </div>
        <div className="mt-6 grid gap-3 sm:grid-cols-3">
          {stockStatus.map(item=>(
            <div key={item.label} className="health-stat">
              <div className="flex items-center gap-2"><i className={`h-2 w-2 rounded-full ${item.color}`}/><span className="text-xs font-medium text-slate-500">{item.label}</span></div>
              <p className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">{item.count.toLocaleString()}</p>
              <p className={`mt-1 text-xs font-medium ${item.text}`}>{total ? Math.round(item.count/total*100) : 0}% of catalog</p>
            </div>
          ))}
        </div>
      </>
    )}
  </article>
</section>

<section id="movements" className="panel mt-5 dashboard-activity-panel">
  <SectionHeading eyebrow="RECENT TRANSACTIONS" title="Recent Activity" detail={`Last 30 days · ${summary.stock_received_30d.toLocaleString()} received and ${summary.stock_removed_30d.toLocaleString()} removed`}/>
  {summary.recent_movements.length === 0 ? (
    <div className="empty-state">
      <Activity size={26}/>
      <p className="mt-3 font-semibold text-slate-800">No activity recorded yet</p>
      <p className="mt-1 text-sm text-slate-500">Stock receipts and removals will appear here.</p>
    </div>
  ) : (
    <div className="mt-4 overflow-x-auto">
      <table className="dashboard-activity-table w-full text-left">
        <thead><tr><th>PRODUCT</th><th>TRANSACTION</th><th>USER</th><th>DATE</th><th className="text-right">QUANTITY</th></tr></thead>
        <tbody>
          {summary.recent_movements.slice(0,8).map((movement:StockMovement)=>(
            <tr key={movement.id}>
              <td><span className="font-semibold text-slate-800">{movement.product_name}</span></td>
              <td><span className={`dashboard-movement-type ${movement.delta>0?"movement-in":"movement-out"}`}>{movement.reason}</span></td>
              <td>{movement.user_email??"Unknown user"}</td>
              <td>{new Date(movement.created_at).toLocaleDateString()}</td>
              <td className={`text-right font-semibold ${movement.delta>0?"text-emerald-700":"text-rose-700"}`}>{movement.delta>0?"+":""}{movement.delta}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )}
</section>

<footer className="flex flex-wrap items-center justify-between gap-2 py-7 text-[11px] text-slate-400">
  <span>© {new Date().getFullYear()} Stockwise Inventory</span>
  <span>Live database data · {user.role.toLowerCase()} access</span>
</footer>
'@

$regex = [regex]::new($pattern)
$count = $regex.Matches($page).Count

if ($count -ne 1) {
    throw "Expected exactly one dashboard block, found $count. No files changed."
}

$updatedPage = $regex.Replace($page, [System.Text.RegularExpressions.MatchEvaluator]{ param($m) $replacement }, 1)

$cssAddition = @'

/* Inventory Pro dashboard layout */
.dashboard-welcome { margin-bottom: 4px; }
.dashboard-kpis { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.dashboard-primary-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.65fr) minmax(300px, .85fr);
  gap: 20px;
  align-items: stretch;
}
.dashboard-secondary-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, .85fr);
  gap: 20px;
  align-items: stretch;
}
.dashboard-chart-panel, .dashboard-alert-panel { min-width: 0; }
.dashboard-chart-panel { min-height: 390px; }
.dashboard-alert-panel { display: flex; flex-direction: column; }
.dashboard-alert-summary {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin: 20px 0 12px;
}
.dashboard-alert-summary > div {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 12px;
  border: 1px solid #e9edf4;
  border-radius: 11px;
  color: #64748b;
  font-size: 11px;
}
.dashboard-alert-summary strong { margin-left: auto; color: #17243b; font-size: 16px; }
.alert-dot { width: 8px; height: 8px; flex: 0 0 8px; border-radius: 50%; }
.alert-dot-amber { background: #f59e0b; }
.alert-dot-red { background: #ef4444; }
.dashboard-alert-list { display: grid; gap: 2px; }
.dashboard-alert-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px 2px;
  border-bottom: 1px solid #edf0f5;
}
.dashboard-alert-item strong { font-size: 11px; }
.dashboard-receive-link {
  display: block;
  margin-top: 5px;
  color: #326be5;
  font-size: 10px;
  font-weight: 700;
}
.dashboard-receive-link:hover, .dashboard-view-all:hover { color: #1749b5; }
.dashboard-view-all {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  width: 100%;
  margin-top: auto;
  padding-top: 16px;
  color: #326be5;
  font-size: 11px;
  font-weight: 700;
}
.dashboard-health-bar { height: 12px; overflow: hidden; border-radius: 20px; }
.dashboard-activity-table { min-width: 620px; border-collapse: collapse; }
.dashboard-activity-table th {
  padding: 13px 12px;
  background: #f7f9fc;
  color: #8290a4;
  font-size: 9px;
  font-weight: 750;
  letter-spacing: .08em;
}
.dashboard-activity-table td {
  padding: 15px 12px;
  border-bottom: 1px solid #edf0f5;
  color: #718096;
  font-size: 11px;
}
.dashboard-activity-table tbody tr:last-child td { border-bottom: 0; }
.dashboard-activity-table tbody tr:hover { background: #fafbfd; }
.dashboard-movement-type {
  display: inline-flex;
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  border-radius: 7px;
  padding: 5px 8px;
  background: #f1f5f9;
  color: #526176;
  font-size: 10px;
}
@media (max-width: 1279px) {
  .dashboard-kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 900px) {
  .dashboard-primary-grid, .dashboard-secondary-grid { grid-template-columns: 1fr; }
  .dashboard-chart-panel { min-height: 0; }
}
@media (max-width: 640px) {
  .dashboard-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .dashboard-alert-summary { grid-template-columns: 1fr; }
}
'@

Set-Content -Path $pagePath -Value $updatedPage -Encoding UTF8
Add-Content -Path $cssPath -Value $cssAddition -Encoding UTF8

Write-Host ""
Write-Host "Inventory Pro dashboard layout applied successfully." -ForegroundColor Green
Write-Host "Backup files:"
Write-Host "$pagePath.backup_$stamp"
Write-Host "$cssPath.backup_$stamp"
