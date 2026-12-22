
from pathlib import Path

path = Path("src/app/page.tsx")
source = path.read_text(encoding="utf-8")

def extract(start_marker, end_marker, text=source):
    start = text.find(start_marker)
    if start == -1:
        raise ValueError(f"Start marker not found: {start_marker}")
    end = text.find(end_marker, start)
    if end == -1:
        raise ValueError(f"End marker not found: {end_marker}")
    return start, end, text[start:end]

# Locate the three existing dashboard sections.
inv_start, inv_end, inv = extract(
    '<section id="inventory" className="mt-7 grid gap-5 xl:grid-cols-[1.15fr_.85fr]">',
    '</section>'
)

reorder_start, reorder_end, reorder = extract(
    '<section id="reorder" className="panel mt-5">',
    '</section>'
)

analytics_start, analytics_end, analytics = extract(
    '<section id="analytics" className="mt-5 grid gap-5 xl:grid-cols-2">',
    '</section>'
)

# Split the inventory section into its two existing chart panels.
health_start = inv.find('<article className="panel">')
health_end = inv.find('</article>', health_start) + len('</article>')
trend_start = inv.find('<article className="panel">', health_end)
trend_end = inv.find('</article>', trend_start) + len('</article>')

if min(health_start, health_end, trend_start, trend_end) < 0:
    raise ValueError("Could not identify both inventory panels.")

health = inv[health_start:health_end]
trend = inv[trend_start:trend_end]

# Split analytics into Top Products and Recent Movements.
top_start = analytics.find('<article className="panel">')
top_end = analytics.find('</article>', top_start) + len('</article>')
movement_start = analytics.find('<article id="movements"')
movement_end = analytics.find('</article>', movement_start) + len('</article>')

if min(top_start, top_end, movement_start, movement_end) < 0:
    raise ValueError("Could not identify analytics panels.")

top = analytics[top_start:top_end]
movement = analytics[movement_start:movement_end]

# Turn Reorder Recommendations into a panel inside the Stock Health grid.
reorder_panel = reorder.replace(
    '<section id="reorder" className="panel mt-5">',
    '<article className="panel">',
    1
)
reorder_panel = reorder_panel.rsplit('</section>', 1)[0] + '</article>'

# Put Recent Movements into its own full-width section.
movement_panel = movement.replace(
    '<article id="movements" className="panel">',
    '<section id="movements" className="panel mt-5">',
    1
)
movement_panel = movement_panel.rsplit('</article>', 1)[0] + '</section>'

new_dashboard = (
    '<section id="analytics" className="mt-7 grid gap-5 xl:grid-cols-2">\n'
    + trend + '\n' + top +
    '\n</section>\n'
    '<section id="inventory" className="mt-5 grid gap-5 xl:grid-cols-2">\n'
    + health + '\n' + reorder_panel +
    '\n</section>\n'
    + movement_panel
)

# Replace the old three sections in one operation.
old_start = inv_start
old_end = analytics_end
source = source[:old_start] + new_dashboard + source[old_end:]

path.write_text(source, encoding="utf-8")
print("Dashboard layout rearranged successfully.")
print("Real API data, chart components and action handlers preserved.")
