
from pathlib import Path

root = Path.cwd()
backup = root / "src/app/page_before_manual_navigation.tsx"
target = root / "src/app/page.tsx"

if not backup.exists():
    raise SystemExit("STOP: Backup file not found.")

source = backup.read_text(encoding="utf-8")

start_marker = '        {active === "forecasting" ? <ForecastingPage products={products}/> : <>'
end_marker = '        </>}'

if start_marker not in source:
    raise SystemExit("STOP: Original screen start not found.")

start = source.index(start_marker)
end = source.index(end_marker, start) + len(end_marker)
original = source[start:end]

def section(first, next_marker):
    a = original.index(first)
    b = original.index(next_marker, a)
    return original[a:b].strip()

def article(first):
    a = original.index(first)
    b = original.index("</article>", a) + len("</article>")
    return original[a:b]

# Extract existing, real UI sections.
overview_header = section(
    '<section id="overview"',
    '<section className="grid gap-4'
)

alerts_start = original.index("{pageError &&")
alerts_end = original.index('<section className="grid gap-4', alerts_start)
alerts = original[alerts_start:alerts_end].strip()

kpis = section(
    '<section className="grid gap-4',
    '<section id="inventory"'
)

inventory = section(
    '<section id="inventory"',
    '<section id="reorder"'
)

reorder = section(
    '<section id="reorder"',
    '<section id="analytics"'
)

analytics = section(
    '<section id="analytics"',
    '<section id="products"'
)

products = section(
    '<section id="products"',
    '<footer className='
)

footer_start = original.index('<footer className=')
footer_end = original.rfind(end_marker)
footer = original[footer_start:footer_end].strip()

stock_health = article(
    '<article className="panel"><SectionHeading eyebrow="Stock health"'
)

inventory_trend = article(
    '<article className="panel"><SectionHeading eyebrow="Inventory trends"'
)

top_products = article(
    '<article className="panel"><SectionHeading eyebrow="Value analysis"'
)

movements = article(
    '<article id="movements"'
)

def heading(eyebrow, title, description):
    return f'''
        <section className="page-intro">
          <div>
            <span className="eyebrow">{eyebrow}</span>
            <h1 className="mt-2 text-[28px] font-semibold tracking-tight text-slate-950">{title}</h1>
            <p className="mt-1.5 text-sm text-slate-500">{description}</p>
          </div>
        </section>
    '''

overview_screen = (
    overview_header + "\n" + alerts + "\n" + kpis + "\n"
    + inventory + "\n" + reorder + "\n" + analytics + "\n" + footer
)

products_screen = (
    heading("PRODUCT CATALOG", "Products", "Manage your existing product catalog.")
    + "\n" + alerts + "\n" + products
)

inventory_screen = (
    heading("STOCK CONTROL", "Inventory", "Monitor stock health and replenishment priorities.")
    + "\n" + alerts + "\n"
    + '<section className="mt-5">' + stock_health + '</section>\n'
    + reorder
)

analytics_screen = (
    heading("BUSINESS INSIGHTS", "Analytics", "Explore inventory trends and product value.")
    + "\n" + alerts + "\n"
    + '<section className="mt-5 grid gap-5 xl:grid-cols-2">\n'
    + inventory_trend + "\n" + top_products + "\n</section>"
)

movements_screen = (
    heading("STOCK ACTIVITY", "Stock movements", "Review recent stock receipts and removals.")
    + "\n" + alerts + "\n"
    + '<section className="panel mt-5">\n' + movements + "\n</section>"
)

new_jsx = (
    '        {active === "forecasting" ? <ForecastingPage products={products}/> : '
    'active === "products" ? <>\n' + products_screen + '\n        </> : '
    'active === "inventory" ? <>\n' + inventory_screen + '\n        </> : '
    'active === "analytics" ? <>\n' + analytics_screen + '\n        </> : '
    'active === "movements" ? <>\n' + movements_screen + '\n        </> : <>\n'
    + overview_screen + '\n        </>}'
)

updated = source[:start] + new_jsx + source[end:]

# Reports should export the CSV and return to Overview.
old_click = 'onNavigate(item.id); if (item.id === "reports") onReport();'
new_click = 'if (item.id === "reports") { onReport(); onNavigate("overview"); } else { onNavigate(item.id); }'

if old_click not in updated:
    raise SystemExit("STOP: Sidebar click handler not found. No file written.")

updated = updated.replace(old_click, new_click, 1)

# Validate important screens before writing.
for required in [
    'active === "products"',
    'active === "inventory"',
    'active === "analytics"',
    'active === "movements"',
    '<ForecastingPage products={products}/>',
    '<TopProductsChart products={topProducts}/>',
    '<InventoryOverviewChart data={summary.inventory_trend_30d}/>',
]:
    if required not in updated:
        raise SystemExit(f"STOP: Validation failed: {required}")

target.write_text(updated, encoding="utf-8")
print("SUCCESS: Separate React screens have been created.")
print("Preserved: Forecasting, product catalog, inventory charts and real movements.")
print("Backend and database were not modified.")
