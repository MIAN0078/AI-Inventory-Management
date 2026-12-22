
$ErrorActionPreference = "Stop"

$root = "C:\Users\Consultancy\Desktop\AI-Inventory-Management"
$cssPath = Join-Path $root "frontend\src\app\globals.css"

if (!(Test-Path $cssPath)) {
    throw "globals.css nahi mili. Project path check karein."
}

$oldCss = Get-Content $cssPath -Raw
$marker = "/* ==========================================" 
$index = $oldCss.IndexOf($marker)

if ($index -lt 0) {
    throw "Existing theme marker nahi mila. File change nahi ki gayi."
}

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$backup = Join-Path $root "frontend\src\app\globals_before_inventory_pro_$stamp.css"
Copy-Item $cssPath $backup

$baseCss = $oldCss.Substring(0, $index)

$newTheme = @'
/* STOCKWISE INVENTORY PRO — CONSOLIDATED THEME */

:root {
  --sw-navy: #111c31;
  --sw-navy-deep: #0b1425;
  --sw-blue: #356cf2;
  --sw-blue-soft: #edf3ff;
  --sw-cyan: #12aebe;
  --sw-ink: #17243a;
  --sw-muted: #8491a5;
  --sw-border: #e8edf5;
  --sw-surface: #ffffff;
  --sw-bg: #f4f7fc;
}

html { scroll-behavior: smooth; }

body {
  background: var(--sw-bg);
  color: var(--sw-ink);
  font-family: Inter, ui-sans-serif, system-ui, sans-serif;
}

.app-frame { min-height: 100vh; background: var(--sw-bg); }

/* Sidebar */
.app-sidebar {
  width: 258px;
  background:
    radial-gradient(ellipse at 10% 0%, rgba(61,113,239,.20), transparent 38%),
    linear-gradient(180deg, #14223a 0%, #0c1628 100%);
  border-right: 1px solid rgba(255,255,255,.06);
  box-shadow: 8px 0 30px rgba(15,23,42,.055);
}

.sidebar-collapsed { width: 82px; }

.brand-mark {
  width: 39px;
  height: 39px;
  border: 1px solid rgba(147,183,255,.3);
  border-radius: 12px;
  background: linear-gradient(145deg,#5790ff,#2855d5);
  box-shadow: 0 6px 18px rgba(37,99,235,.28);
}

.sidebar-section {
  padding-top: 12px;
  color: #74839d;
  font-size: 9px;
  letter-spacing: .16em;
}

.sidebar-link {
  min-height: 44px;
  margin: 3px 0;
  border-radius: 10px;
  color: #a4b1c5;
  font-size: 12px;
  font-weight: 550;
}

.sidebar-link:hover {
  background: rgba(255,255,255,.075);
  color: #fff;
}

.sidebar-link-active {
  color: #fff;
  background: linear-gradient(100deg,rgba(55,109,239,.30),rgba(55,109,239,.10));
  box-shadow: inset 0 0 0 1px rgba(113,157,255,.16);
}

.sidebar-link-active::before {
  left: -12px;
  width: 3px;
  background: #70a2ff;
  box-shadow: 0 0 12px rgba(112,162,255,.55);
}

.workspace-card {
  border-color: rgba(255,255,255,.09);
  background: rgba(255,255,255,.055);
  border-radius: 13px;
}

.sidebar-user { border-color: rgba(255,255,255,.09); }

/* Main workspace and header */
.app-main { background: var(--sw-bg); }

.topbar {
  height: 74px;
  padding: 0 34px;
  border-bottom: 1px solid #e9edf4;
  background: rgba(255,255,255,.94);
  box-shadow: 0 3px 14px rgba(25,42,70,.025);
  backdrop-filter: blur(16px);
}

.global-search {
  width: min(260px, 23vw);
  height: 40px;
  border-color: #e7ebf2;
  border-radius: 11px;
  background: #f7f9fc;
}

.notification-button {
  width: 39px;
  height: 39px;
  border: 1px solid #edf0f5;
  border-radius: 11px;
}

.profile-button { border-radius: 11px; }
.profile-button:hover { background: #f5f8fd; }

.page-content {
  width: 100%;
  max-width: 1660px;
  padding: 34px 38px 48px;
}

/* Page heading */
.page-intro {
  align-items: center;
  padding: 5px 0 28px;
}

.page-intro h1 {
  color: #14233b;
  font-size: clamp(27px,2.4vw,35px);
  font-weight: 750;
  letter-spacing: -.055em;
  line-height: 1.2;
}

.page-intro p { line-height: 1.65; }

.eyebrow {
  color: #75849a;
  font-size: 9px;
  font-weight: 750;
  letter-spacing: .16em;
}

.live-pill {
  border-color: #ccefe2;
  background: #effbf6;
  color: #07815d;
}

/* KPI cards */
.metric-card,
.forecast-metric {
  position: relative;
  min-width: 0;
  overflow: hidden;
  padding: 21px;
  border: 1px solid #e7ecf4;
  border-radius: 16px;
  background: linear-gradient(145deg,#fff 0%,#fcfdff 100%);
  box-shadow: 0 3px 9px rgba(20,39,70,.025), 0 12px 28px rgba(20,39,70,.035);
  transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease;
}

.metric-card::after {
  position: absolute;
  top: 0;
  right: 18px;
  left: 18px;
  height: 2px;
  border-radius: 0 0 5px 5px;
  background: linear-gradient(90deg,#3978f6,#18b7c4);
  opacity: 0;
  content: "";
  transition: opacity .2s ease;
}

.metric-card:hover::after { opacity: 1; }

.metric-card:hover,
.forecast-metric:hover {
  transform: translateY(-3px);
  border-color: #dce5f3;
  box-shadow: 0 13px 30px rgba(20,39,70,.075);
}

.metric-card-button { border: 1px solid #e7ecf4; }
.metric-icon { width: 39px; height: 39px; border-radius: 11px; }

.icon-blue { background: #edf3ff; color: #3268e8; }
.icon-violet { background: #f3efff; color: #7951d8; }
.icon-cyan { background: #e9f9fb; color: #0796a8; }
.icon-amber { background: #fff7e8; color: #c78316; }
.icon-rose { background: #fff0f2; color: #d74765; }

/* Dashboard panels */
.panel {
  min-width: 0;
  padding: 24px;
  border: 1px solid #e6ebf3;
  border-radius: 17px;
  background: #fff;
  box-shadow: 0 3px 9px rgba(20,39,70,.025), 0 12px 28px rgba(20,39,70,.03);
  transition: box-shadow .2s ease, border-color .2s ease;
}

.panel:hover {
  border-color: #e0e7f1;
  box-shadow: 0 9px 26px rgba(20,39,70,.05);
}

#analytics { margin-top: 24px; gap: 20px; }
#inventory { margin-top: 20px; gap: 20px; }
#movements { margin-top: 20px; }

/* Charts */
.inventory-chart-wrap,
.top-products-chart-wrap { width: 100%; min-width: 0; }

.inventory-chart,
.top-products-chart {
  display: block;
  width: 100%;
  min-width: 0;
  min-height: 220px;
}

.chart-axis-caption,
.top-products-chart-caption {
  padding-top: 12px;
  border-top: 1px solid #f0f3f8;
  color: #8492a7;
  font-size: 10px;
}

.chart-empty { min-height: 220px; }

/* Stock health */
.inventory-health-bar {
  height: 13px;
  gap: 4px;
  border-radius: 99px;
  background: #edf1f7;
}

.inventory-health-bar > div { border-radius: 99px; }

.health-stat {
  min-height: 120px;
  padding: 16px;
  border: 1px solid #e9edf4;
  border-radius: 13px;
  background: linear-gradient(145deg,#fff,#fafcff);
  transition: transform .18s ease, box-shadow .18s ease;
}

.health-stat:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 20px rgba(20,39,70,.05);
}

/* Reorder and activity */
.reorder-card {
  min-height: 145px;
  padding: 16px;
  border: 1px solid #e7ecf4;
  border-radius: 13px;
  background: linear-gradient(145deg,#fff,#fcfdff);
  transition: transform .18s ease, box-shadow .18s ease, border-color .18s ease;
}

.reorder-card:hover {
  transform: translateY(-2px);
  border-color: #d5e1f2;
  box-shadow: 0 9px 22px rgba(20,39,70,.06);
}

.reorder-card button {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 7px 10px;
  border: 1px solid #dbe7ff;
  border-radius: 8px;
  background: #f0f5ff;
  color: #245bd1;
  font-weight: 650;
}

.reorder-card button:hover { background: #e3edff; }

.movement-icon { width: 36px; height: 36px; border-radius: 11px; }

/* Buttons */
.button-primary,
.button-secondary {
  min-height: 40px;
  border-radius: 10px;
  font-size: 11px;
  font-weight: 650;
}

.button-primary {
  background: linear-gradient(135deg,#3979f6,#285bd8);
  box-shadow: 0 4px 12px rgba(47,103,226,.2);
}

.button-primary:hover:not(:disabled) {
  background: linear-gradient(135deg,#2869ed,#204fc6);
  box-shadow: 0 7px 17px rgba(47,103,226,.25);
}

.button-secondary {
  border-color: #e1e7f0;
  background: #fff;
  color: #43516a;
}

/* Catalog and tables */
.catalog-table th,
.forecast-table th {
  height: 46px;
  background: #f7f9fc;
  color: #78869b;
  font-size: 9px;
  letter-spacing: .09em;
}

.catalog-table td { height: 68px; }
.catalog-table tbody tr:hover { background: #f7faff; }

.product-avatar {
  border-color: #e3eaf4;
  border-radius: 11px;
  background: linear-gradient(145deg,#f4f7fc,#eaf0f9);
}

.filter-select,
.catalog-search {
  min-height: 40px;
  border-radius: 9px;
  background-color: #fff;
}

/* Dialogs and sign-in */
.dialog-panel {
  border-color: #e7ecf3;
  border-radius: 18px;
  box-shadow: 0 28px 85px rgba(15,23,42,.25);
}

.signin-shell {
  background:
    radial-gradient(ellipse at 15% 15%,rgba(53,109,243,.13),transparent 35%),
    radial-gradient(ellipse at 85% 85%,rgba(32,184,197,.10),transparent 32%),
    #f4f7fc;
}

.signin-card {
  border-color: #e4eaf3;
  border-radius: 20px;
  box-shadow: 0 24px 70px rgba(20,39,70,.10);
}

/* Responsive */
@media (min-width: 1440px) {
  .page-content { padding-right: 44px; padding-left: 44px; }
}

@media (max-width: 1023px) {
  .page-content { padding: 26px 22px 38px; }
  .panel { padding: 20px; }
}

@media (max-width: 767px) {
  .page-content { padding: 22px 15px 32px; }
  .topbar { height: 64px; padding-right: 14px; padding-left: 14px; }
  .panel { padding: 16px; border-radius: 14px; }
  .metric-card { padding: 16px; border-radius: 14px; }
  .page-intro { align-items: flex-start; padding-bottom: 20px; }
  #analytics, #inventory { gap: 14px; }
}

@media (prefers-reduced-motion: reduce) {
  .metric-card, .panel, .reorder-card, .button-primary {
    transition: none;
  }
}
'@

Set-Content -Path $cssPath -Value ($baseCss + $newTheme) -Encoding utf8

Write-Host ""
Write-Host "Inventory Pro theme successfully applied." -ForegroundColor Green
Write-Host "Backup: $backup" -ForegroundColor Cyan
