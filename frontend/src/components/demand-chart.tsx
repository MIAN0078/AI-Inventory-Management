"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ForecastPoint } from "@/lib/api";

type ChartPoint = ForecastPoint & { forecast_anchor?: boolean };

const units = new Intl.NumberFormat("en-US", { maximumFractionDigits: 1 });

function label(date: string) {
  return new Date(`${date}T12:00:00Z`).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}

export default function DemandChart({ history, forecast }: { history: ForecastPoint[]; forecast: ForecastPoint[] }) {
  const lastActual = history.at(-1);
  const points: ChartPoint[] = [
    ...history.map(point => ({ ...point })),
    ...(lastActual ? [{ date: lastActual.date, actual_units: null, predicted_units: lastActual.actual_units, forecast_anchor: true }] : []),
    ...forecast,
  ];
  const forecastStart = forecast[0]?.date;
  return <div className="demand-chart" style={{ height: 310 }}>
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={points} margin={{ top: 12, right: 14, bottom: 4, left: 0 }}>
        <CartesianGrid stroke="#e8edf4" strokeDasharray="3 5" vertical={false}/>
        <XAxis dataKey="date" allowDuplicatedCategory={false} tickFormatter={value => label(String(value))} tick={{ fill: "#8793a5", fontSize: 10 }} tickLine={false} axisLine={{ stroke: "#cbd5e1" }} minTickGap={20}/>
        <YAxis allowDecimals={false} tickFormatter={value => units.format(Number(value))} tick={{ fill: "#8793a5", fontSize: 10 }} tickLine={false} axisLine={false} width={38}/>
        {forecastStart && <ReferenceLine x={forecastStart} stroke="#a5b4fc" strokeDasharray="4 4" label={{ value: "Forecast", fill: "#64748b", fontSize: 10, position: "insideTopRight" }}/>}
        <Tooltip
          labelFormatter={value => label(String(value))}
          formatter={(value, name, item) => [
            `${units.format(Number(value))} units${item.payload.forecast_anchor ? " · forecast starting point" : ""}`,
            name,
          ]}
          contentStyle={{ border: "1px solid #e2e8f0", borderRadius: 10, boxShadow: "0 8px 24px rgba(15,23,42,.12)", fontSize: 12 }}
        />
        <Legend wrapperStyle={{ fontSize: 11, color: "#64748b", paddingTop: 5 }} iconType="circle" iconSize={8}/>
        <Line type="monotone" dataKey="actual_units" name="Recorded demand" stroke="#3973e6" strokeWidth={2.25} dot={{ r: 3, fill: "#3973e6", stroke: "white", strokeWidth: 1.25 }} activeDot={{ r: 5 }}/>
        <Line type="monotone" dataKey="predicted_units" name="Model forecast" stroke="#7457d5" strokeWidth={2.5} strokeDasharray="6 4" dot={{ r: 3, fill: "#7457d5", stroke: "white", strokeWidth: 1.25 }} activeDot={{ r: 5 }}/>
      </LineChart>
    </ResponsiveContainer>
  </div>;
}
