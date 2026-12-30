"use client";

import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { ComplaintStatsResponse } from "@/lib/types";

const CATEGORY_COLORS = [
  "#0284c7",
  "#7c3aed",
  "#e11d48",
  "#d97706",
  "#0d9488",
];

const PRIORITY_COLORS: Record<string, string> = {
  High: "#dc2626",
  Medium: "#f59e0b",
  Low: "#10b981",
};

export function StatsCharts({ stats }: { stats: ComplaintStatsResponse }) {
  if (stats.total === 0) {
    return null;
  }

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
      {/* Category breakdown */}
      <div className="lg:col-span-2 bg-white border border-slate-200 rounded-2xl p-5 shadow-sm">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Complaints by Category
          </h3>
          <span className="text-xs text-slate-500">Auto-classified by LLM</span>
        </div>
        <div className="h-52 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={stats.by_category}
              margin={{ top: 4, right: 12, left: -16, bottom: 4 }}
            >
              <XAxis
                dataKey="label"
                tick={{ fontSize: 11, fill: "#475569" }}
                axisLine={{ stroke: "#e2e8f0" }}
                tickLine={false}
                interval={0}
                tickFormatter={(v: string) =>
                  v.length > 14 ? `${v.slice(0, 12)}…` : v
                }
              />
              <YAxis
                allowDecimals={false}
                tick={{ fontSize: 11, fill: "#64748b" }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{ fill: "#f1f5f9" }}
                contentStyle={{
                  borderRadius: "0.75rem",
                  border: "1px solid #e2e8f0",
                  fontSize: "12px",
                }}
              />
              <Bar dataKey="count" radius={[8, 8, 0, 0]} maxBarSize={52}>
                {stats.by_category.map((entry, index) => (
                  <Cell
                    key={entry.label}
                    fill={CATEGORY_COLORS[index % CATEGORY_COLORS.length]}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Priority breakdown */}
      <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm flex flex-col">
        <div className="flex items-center justify-between mb-2">
          <h3 className="text-sm font-semibold text-slate-900">
            Priority Mix
          </h3>
          <span className="text-xs text-slate-500">{stats.total} total</span>
        </div>
        <div className="h-40 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={stats.by_priority.filter((d) => d.count > 0)}
                dataKey="count"
                nameKey="label"
                cx="50%"
                cy="50%"
                innerRadius={42}
                outerRadius={66}
                paddingAngle={3}
              >
                {stats.by_priority
                  .filter((d) => d.count > 0)
                  .map((entry) => (
                    <Cell
                      key={entry.label}
                      fill={PRIORITY_COLORS[entry.label] || "#64748b"}
                    />
                  ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  borderRadius: "0.75rem",
                  border: "1px solid #e2e8f0",
                  fontSize: "12px",
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <div className="mt-auto grid grid-cols-3 gap-2 pt-2 border-t border-slate-100">
          {stats.by_priority.map((p) => (
            <div key={p.label} className="text-center">
              <div className="inline-flex items-center gap-1.5 text-xs text-slate-600">
                <span
                  className="w-2 h-2 rounded-full"
                  style={{
                    backgroundColor: PRIORITY_COLORS[p.label] || "#64748b",
                  }}
                />
                <span>{p.label}</span>
              </div>
              <p className="text-base font-bold text-slate-900">{p.count}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
