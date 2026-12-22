"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { InventoryTrendPoint, TopProduct } from "@/lib/api";

const currency = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  notation: "compact",
  maximumFractionDigits: 1,
});
const integer = new Intl.NumberFormat("en-US");

function formatDay(value: string, year = false) {
  return new Date(`${value}T12:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    ...(year ? { year: "numeric" } : {}),
    timeZone: "UTC",
  });
}

function EmptyChart({ children }: { children: React.ReactNode }) {
  return <div className="chart-empty" role="status">{children}</div>;
}

export function InventoryOverviewChart({ data }: { data: InventoryTrendPoint[] }) {
  if (data.length === 0) {
    return <EmptyChart><strong>Movement history is not available yet</strong><span>Inventory trends will appear after a stock adjustment is recorded.</span></EmptyChart>;
  }

  const chartData = data.map(point => ({
    ...point,
    inventory_value: Number(point.inventory_value),
  }));
  const maxValue = Math.max(...chartData.map(point => point.inventory_value));
  const maxUnits = Math.max(...chartData.map(point => point.total_units));
  return <div className="inventory-chart-wrap">
    <div className="mb-1 text-[11px] text-slate-400">Daily stock position · trailing 30 days</div>
    <div className="inventory-chart" style={{ height: 264 }}>
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={chartData} margin={{ top: 12, right: 8, bottom: 0, left: 4 }}>
          <CartesianGrid stroke="#e9eef5" strokeDasharray="3 5" vertical={false}/>
          <XAxis
            dataKey="date"
            tickFormatter={value => formatDay(String(value))}
            tick={{ fill: "#8793a5", fontSize: 10 }}
            tickLine={false}
            axisLine={{ stroke: "#cbd5e1" }}
            minTickGap={24}
          />
          <YAxis
            yAxisId="value"
            domain={[0, Math.max(1, maxValue)]}
            tickFormatter={value => currency.format(Number(value))}
            tick={{ fill: "#8793a5", fontSize: 10 }}
            tickLine={false}
            axisLine={false}
            width={54}
          />
          <YAxis
            yAxisId="units"
            orientation="right"
            domain={[0, Math.max(1, maxUnits)]}
            tickFormatter={value => integer.format(Number(value))}
            tick={{ fill: "#8793a5", fontSize: 10 }}
            tickLine={false}
            axisLine={false}
            width={42}
          />
          <Tooltip
            labelFormatter={value => formatDay(String(value), true)}
            formatter={(value, name) => name === "Inventory value"
              ? [currency.format(Number(value)), name]
              : [`${integer.format(Number(value))} units`, name]}
            contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 10, boxShadow: "0 8px 24px rgba(15,23,42,.12)", fontSize: 12 }}
          />
          <Legend wrapperStyle={{ fontSize: 11, color: "#64748b", paddingTop: 4 }} iconType="circle" iconSize={8}/>
          <Line
            yAxisId="value"
            name="Inventory value"
            type="monotone"
            dataKey="inventory_value"
            stroke="#3569e8"
            strokeWidth={2.5}
            dot={{ r: 3, fill: "#3569e8", stroke: "#fff", strokeWidth: 1.5 }}
            activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }}
            connectNulls={false}
          />
          <Line
            yAxisId="units"
            name="Units on hand"
            type="monotone"
            dataKey="total_units"
            stroke="#19a879"
            strokeWidth={2.5}
            dot={{ r: 3, fill: "#19a879", stroke: "#fff", strokeWidth: 1.5 }}
            activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }}
            connectNulls={false}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
    <div className="chart-axis-caption"><span>Value axis · current price basis</span><span>Quantity axis · units</span></div>
  </div>;
}

type TopProductChartItem = TopProduct & { inventory_value_number: number };

export function TopProductsChart({ products }: { products: TopProduct[] }) {
  if (products.length === 0) {
    return <EmptyChart><strong>No product inventory to chart</strong><span>Products and available units will appear here when they are added.</span></EmptyChart>;
  }

  const chartData: TopProductChartItem[] = products.map(product => ({
    ...product,
    inventory_value_number: Number(product.inventory_value),
  }));
  return <div className="top-products-chart-wrap">
    <div className="mb-1 text-[11px] text-slate-400">Top {products.length} by current inventory value · bars show units on hand</div>
    <div className="top-products-chart" style={{ height: Math.max(220, products.length * 48 + 44) }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} layout="vertical" margin={{ top: 4, right: 42, bottom: 4, left: 0 }}>
          <CartesianGrid stroke="#e9eef5" strokeDasharray="3 5" horizontal={false}/>
          <XAxis
            type="number"
            allowDecimals={false}
            tickFormatter={value => integer.format(Number(value))}
            tick={{ fill: "#8793a5", fontSize: 10 }}
            tickLine={false}
            axisLine={{ stroke: "#cbd5e1" }}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={126}
            tickFormatter={value => String(value).length > 18 ? `${String(value).slice(0, 17)}…` : String(value)}
            tick={{ fill: "#475569", fontSize: 10, fontWeight: 600 }}
            tickLine={false}
            axisLine={false}
          />
          <Tooltip
            labelFormatter={value => String(value)}
            formatter={(value, _name, item) => [
              `${integer.format(Number(value))} units · ${currency.format(Number((item.payload as TopProductChartItem).inventory_value_number))} value`,
              "On hand",
            ]}
            contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 10, boxShadow: "0 8px 24px rgba(15,23,42,.12)", fontSize: 12 }}
          />
          <Bar dataKey="quantity_on_hand" name="Units on hand" fill="#3973e6" radius={[0, 6, 6, 0]} maxBarSize={22}>
            <LabelList dataKey="quantity_on_hand" position="right" formatter={value => integer.format(Number(value))} fill="#334155" fontSize={10} fontWeight={600}/>
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
    <div className="top-products-chart-caption"><span>Units on hand</span><span>Bar tooltip includes current inventory value.</span></div>
  </div>;
}
