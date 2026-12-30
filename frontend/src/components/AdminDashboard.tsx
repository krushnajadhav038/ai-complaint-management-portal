"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowUpDown,
  CheckCircle2,
  Clock,
  FolderKanban,
  Inbox,
  LayoutList,
  Loader2,
  RefreshCw,
  RotateCcw,
  Search,
  Volume2,
  X,
} from "lucide-react";
import {
  fetchComplaints,
  fetchComplaintStats,
  fetchProducts,
  updateComplaintStatus,
} from "@/lib/api";
import { formatShortDate } from "@/lib/format";
import {
  COMPLAINT_CATEGORIES,
  COMPLAINT_PRIORITIES,
  COMPLAINT_STATUSES,
  type Complaint,
  type ComplaintCategory,
  type ComplaintPriority,
  type ComplaintStatsResponse,
  type ComplaintStatus,
  type SortField,
  type SortOrder,
} from "@/lib/types";
import { CategoryBadge } from "./CategoryBadge";
import { ComplaintDrawer } from "./ComplaintDrawer";
import { PriorityBadge } from "./PriorityBadge";
import { StatsCharts } from "./StatsCharts";

type ViewMode = "table" | "grouped";

export function AdminDashboard() {
  const [complaints, setComplaints] = useState<Complaint[]>([]);
  const [total, setTotal] = useState(0);
  const [stats, setStats] = useState<ComplaintStatsResponse | null>(null);
  const [products, setProducts] = useState<string[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [selected, setSelected] = useState<Complaint | null>(null);

  // Filters & sorting (defaults to auto-sort by Product & Category)
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [product, setProduct] = useState("");
  const [category, setCategory] = useState<ComplaintCategory | "">("");
  const [priority, setPriority] = useState<ComplaintPriority | "">("");
  const [status, setStatus] = useState<ComplaintStatus | "">("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sortBy, setSortBy] = useState<SortField>("product_category");
  const [sortOrder, setSortOrder] = useState<SortOrder>("asc");
  const [viewMode, setViewMode] = useState<ViewMode>("table");

  useEffect(() => {
    const id = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(id);
  }, [search]);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [listRes, statsRes, productsRes] = await Promise.all([
        fetchComplaints({
          product: product || undefined,
          category: category || undefined,
          priority: priority || undefined,
          status: status || undefined,
          date_from: dateFrom || undefined,
          date_to: dateTo || undefined,
          search: debouncedSearch || undefined,
          sort_by: sortBy,
          sort_order: sortOrder,
          page: 1,
          page_size: 100,
        }),
        fetchComplaintStats(),
        fetchProducts(),
      ]);
      setComplaints(listRes.items);
      setTotal(listRes.total);
      setStats(statsRes);
      setProducts(productsRes);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load complaints from the FastAPI backend."
      );
    } finally {
      setLoading(false);
    }
  }, [
    product,
    category,
    priority,
    status,
    dateFrom,
    dateTo,
    debouncedSearch,
    sortBy,
    sortOrder,
  ]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleQuickStatus = async (
    complaint: Complaint,
    nextStatus: ComplaintStatus
  ) => {
    if (complaint.status === nextStatus) return;
    setUpdatingId(complaint.id);
    try {
      const updated = await updateComplaintStatus(complaint.id, nextStatus);
      setComplaints((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
      if (selected?.id === updated.id) setSelected(updated);
      const statsRes = await fetchComplaintStats();
      setStats(statsRes);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to update status."
      );
    } finally {
      setUpdatingId(null);
    }
  };

  const handleUpdated = async (updated: Complaint) => {
    setComplaints((prev) =>
      prev.map((item) => (item.id === updated.id ? updated : item))
    );
    setSelected(updated);
    try {
      const statsRes = await fetchComplaintStats();
      setStats(statsRes);
    } catch {
      // ignore background stats error
    }
  };

  const handleDeleted = async (deletedId: string) => {
    setComplaints((prev) => prev.filter((item) => item.id !== deletedId));
    setTotal((prev) => Math.max(0, prev - 1));
    try {
      const [statsRes, productsRes] = await Promise.all([
        fetchComplaintStats(),
        fetchProducts(),
      ]);
      setStats(statsRes);
      setProducts(productsRes);
    } catch {
      // ignore
    }
  };

  const resetFilters = () => {
    setSearch("");
    setDebouncedSearch("");
    setProduct("");
    setCategory("");
    setPriority("");
    setStatus("");
    setDateFrom("");
    setDateTo("");
    setSortBy("product_category");
    setSortOrder("asc");
  };

  const hasActiveFilters = Boolean(
    search ||
      product ||
      category ||
      priority ||
      status ||
      dateFrom ||
      dateTo ||
      sortBy !== "product_category" ||
      sortOrder !== "asc"
  );

  // Grouped structure: Product -> Category -> Complaints[]
  const groupedComplaints = useMemo(() => {
    const productMap = new Map<string, Map<string, Complaint[]>>();
    for (const item of complaints) {
      if (!productMap.has(item.product)) {
        productMap.set(item.product, new Map());
      }
      const catMap = productMap.get(item.product)!;
      if (!catMap.has(item.category)) {
        catMap.set(item.category, []);
      }
      catMap.get(item.category)!.push(item);
    }
    return Array.from(productMap.entries()).sort(([a], [b]) =>
      a.localeCompare(b)
    );
  }, [complaints]);

  const statusCount = (label: ComplaintStatus) =>
    stats?.by_status.find((s) => s.label === label)?.count ?? 0;
  const highPriorityCount =
    stats?.by_priority.find((p) => p.label === "High")?.count ?? 0;

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900">
            Admin Complaint Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Automatically sorted by <strong>Product</strong> and{" "}
            <strong>Complaint Category</strong>. Filter, inspect transcripts, play recordings, and manage resolution status.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={loadData}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-slate-300 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50 transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 shadow-sm transition-colors"
          >
            <span>+ New Recording</span>
          </Link>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <KpiCard
          label="Total Complaints"
          value={stats?.total ?? 0}
          icon={<Inbox className="w-5 h-5 text-indigo-600" />}
          accent="bg-indigo-50"
        />
        <KpiCard
          label="Pending"
          value={statusCount("Pending")}
          icon={<Clock className="w-5 h-5 text-slate-600" />}
          accent="bg-slate-100"
        />
        <KpiCard
          label="In Progress"
          value={statusCount("In Progress")}
          icon={<Loader2 className="w-5 h-5 text-blue-600" />}
          accent="bg-blue-50"
        />
        <KpiCard
          label="Resolved"
          value={statusCount("Resolved")}
          icon={<CheckCircle2 className="w-5 h-5 text-emerald-600" />}
          accent="bg-emerald-50"
        />
        <KpiCard
          label="High Priority"
          value={highPriorityCount}
          icon={<AlertCircle className="w-5 h-5 text-red-600" />}
          accent="bg-red-50"
          highlight={highPriorityCount > 0}
        />
      </div>

      {/* Charts */}
      {stats && stats.total > 0 && <StatsCharts stats={stats} />}

      {/* Filter & Sort Toolbar */}
      <div className="bg-white border border-slate-200 rounded-2xl p-4 sm:p-5 shadow-sm space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center gap-3">
          {/* Search */}
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search product, summary, transcript, customer, or order ref…"
              className="w-full rounded-xl border border-slate-300 bg-slate-50/50 pl-10 pr-8 py-2 text-sm text-slate-900 placeholder:text-slate-400 focus:bg-white focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
            {search && (
              <button
                type="button"
                onClick={() => setSearch("")}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                aria-label="Clear search"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {/* Sort controls */}
          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm">
              <ArrowUpDown className="w-3.5 h-3.5 text-slate-500" />
              <select
                aria-label="Sort by"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as SortField)}
                className="bg-transparent font-medium text-slate-800 focus:outline-none cursor-pointer"
              >
                <option value="product_category">Product &amp; Category (Auto)</option>
                <option value="product">Product</option>
                <option value="category">Complaint Category</option>
                <option value="priority">Priority</option>
                <option value="created_at">Date Submitted</option>
                <option value="status">Status</option>
              </select>
            </div>

            <button
              type="button"
              onClick={() =>
                setSortOrder((prev) => (prev === "asc" ? "desc" : "asc"))
              }
              className="px-3 py-2 rounded-xl border border-slate-300 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50 transition-colors"
              title="Toggle sort direction"
            >
              {sortOrder === "asc" ? "ASC ↑" : "DESC ↓"}
            </button>

            <div className="inline-flex rounded-xl border border-slate-300 bg-slate-100 p-0.5">
              <button
                type="button"
                onClick={() => setViewMode("table")}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  viewMode === "table"
                    ? "bg-white text-indigo-700 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <LayoutList className="w-3.5 h-3.5" />
                <span>Table</span>
              </button>
              <button
                type="button"
                onClick={() => setViewMode("grouped")}
                className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors ${
                  viewMode === "grouped"
                    ? "bg-white text-indigo-700 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <FolderKanban className="w-3.5 h-3.5" />
                <span>Grouped</span>
              </button>
            </div>
          </div>
        </div>

        {/* Filter Row */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3 pt-1">
          <select
            aria-label="Filter by product"
            value={product}
            onChange={(e) => setProduct(e.target.value)}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            <option value="">All Products</option>
            {products.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by category"
            value={category}
            onChange={(e) =>
              setCategory(e.target.value as ComplaintCategory | "")
            }
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            <option value="">All Categories</option>
            {COMPLAINT_CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by priority"
            value={priority}
            onChange={(e) =>
              setPriority(e.target.value as ComplaintPriority | "")
            }
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            <option value="">All Priorities</option>
            {COMPLAINT_PRIORITIES.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by status"
            value={status}
            onChange={(e) => setStatus(e.target.value as ComplaintStatus | "")}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            <option value="">All Statuses</option>
            {COMPLAINT_STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>

          <input
            type="date"
            aria-label="Date from"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          />

          <div className="flex items-center gap-2">
            <input
              type="date"
              aria-label="Date to"
              value={dateTo}
              onChange={(e) => setDateTo(e.target.value)}
              className="flex-1 min-w-0 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
            {hasActiveFilters && (
              <button
                type="button"
                onClick={resetFilters}
                title="Reset filters"
                className="p-2 rounded-xl border border-slate-300 text-slate-500 hover:text-indigo-700 hover:bg-indigo-50 transition-colors"
              >
                <RotateCcw className="w-3.5 h-3.5" />
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Results Area */}
      {loading && complaints.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-2xl p-16 text-center text-slate-500">
          <Loader2 className="w-7 h-7 animate-spin mx-auto text-indigo-600 mb-3" />
          <p className="text-sm font-medium">Loading complaints…</p>
        </div>
      ) : complaints.length === 0 ? (
        <div className="bg-white border border-slate-200 rounded-2xl p-14 text-center space-y-3">
          <div className="w-12 h-12 rounded-2xl bg-slate-100 text-slate-400 flex items-center justify-center mx-auto">
            <Inbox className="w-6 h-6" />
          </div>
          <h3 className="text-base font-semibold text-slate-900">
            No matching complaints
          </h3>
          <p className="text-sm text-slate-500 max-w-md mx-auto">
            {hasActiveFilters
              ? "Try adjusting or clearing your active filters."
              : "Upload a customer voice recording on the Submit Audio page to see AI-analyzed complaints appear here."}
          </p>
          <div className="pt-2">
            {hasActiveFilters ? (
              <button
                type="button"
                onClick={resetFilters}
                className="px-4 py-2 rounded-xl border border-slate-300 text-sm font-medium text-slate-700 hover:bg-slate-50 transition-colors"
              >
                Clear All Filters
              </button>
            ) : (
              <Link
                href="/"
                className="inline-flex items-center px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 transition-colors"
              >
                Upload First Recording
              </Link>
            )}
          </div>
        </div>
      ) : viewMode === "table" ? (
        <div className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-100 flex items-center justify-between text-xs text-slate-500">
            <span>
              Showing <strong className="text-slate-800">{complaints.length}</strong>{" "}
              of <strong className="text-slate-800">{total}</strong> complaints
            </span>
            <span>Click any row to play audio &amp; inspect transcript</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="bg-slate-50/80 border-b border-slate-200 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                  <th className="py-3 px-4">Product</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4 min-w-[260px]">Summary</th>
                  <th className="py-3 px-4">Priority</th>
                  <th className="py-3 px-4">Date</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Audio</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-sm">
                {complaints.map((c) => (
                  <tr
                    key={c.id}
                    onClick={() => setSelected(c)}
                    className="hover:bg-indigo-50/30 cursor-pointer transition-colors"
                  >
                    <td className="py-3.5 px-4 font-semibold text-slate-900 whitespace-nowrap">
                      {c.product}
                      {c.order_reference && (
                        <span className="block text-[11px] font-mono font-normal text-slate-400">
                          {c.order_reference}
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-4">
                      <CategoryBadge category={c.category} />
                    </td>
                    <td className="py-3.5 px-4 text-slate-600 max-w-md">
                      <p className="line-clamp-2 text-xs leading-relaxed">
                        {c.summary}
                      </p>
                    </td>
                    <td className="py-3.5 px-4">
                      <PriorityBadge priority={c.priority} />
                    </td>
                    <td className="py-3.5 px-4 text-xs text-slate-500 whitespace-nowrap">
                      {formatShortDate(c.created_at)}
                    </td>
                    <td
                      className="py-3.5 px-4"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <select
                        aria-label={`Status for ${c.product}`}
                        value={c.status}
                        disabled={updatingId === c.id}
                        onChange={(e) =>
                          handleQuickStatus(
                            c,
                            e.target.value as ComplaintStatus
                          )
                        }
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold text-slate-700 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 disabled:opacity-50 cursor-pointer"
                      >
                        {COMPLAINT_STATUSES.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td
                      className="py-3.5 px-4 text-right"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <button
                        type="button"
                        onClick={() => setSelected(c)}
                        className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-indigo-100 text-slate-700 hover:text-indigo-700 text-xs font-medium transition-colors"
                      >
                        <Volume2 className="w-3.5 h-3.5" />
                        <span>Inspect</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        /* Grouped View: Product -> Complaint Category */
        <div className="space-y-5">
          {groupedComplaints.map(([productName, categoryMap]) => {
            const productTotal = Array.from(categoryMap.values()).reduce(
              (acc, arr) => acc + arr.length,
              0
            );
            return (
              <section
                key={productName}
                className="bg-white border border-slate-200 rounded-2xl shadow-sm overflow-hidden"
              >
                <div className="px-5 py-3.5 bg-slate-50 border-b border-slate-200 flex items-center justify-between">
                  <h2 className="text-base font-bold text-slate-900">
                    {productName}
                  </h2>
                  <span className="text-xs font-semibold text-slate-500">
                    {productTotal}{" "}
                    {productTotal === 1 ? "complaint" : "complaints"}
                  </span>
                </div>
                <div className="divide-y divide-slate-100">
                  {Array.from(categoryMap.entries())
                    .sort(([a], [b]) => a.localeCompare(b))
                    .map(([catName, rows]) => (
                      <div key={catName} className="p-4 space-y-2.5">
                        <div className="flex items-center gap-2">
                          <CategoryBadge
                            category={catName as ComplaintCategory}
                          />
                          <span className="text-xs text-slate-400">
                            ({rows.length})
                          </span>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                          {rows.map((item) => (
                            <button
                              key={item.id}
                              type="button"
                              onClick={() => setSelected(item)}
                              className="text-left rounded-xl border border-slate-200 p-3.5 hover:border-indigo-300 hover:bg-indigo-50/20 transition-all space-y-2"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <PriorityBadge priority={item.priority} />
                                <span className="text-[11px] font-medium text-slate-500">
                                  {item.status} ·{" "}
                                  {formatShortDate(item.created_at)}
                                </span>
                              </div>
                              <p className="text-xs text-slate-700 leading-relaxed line-clamp-2">
                                {item.summary}
                              </p>
                            </button>
                          ))}
                        </div>
                      </div>
                    ))}
                </div>
              </section>
            );
          })}
        </div>
      )}

      {/* Inspection Slide-over Drawer */}
      <ComplaintDrawer
        complaint={selected}
        onClose={() => setSelected(null)}
        onUpdated={handleUpdated}
        onDeleted={handleDeleted}
      />
    </div>
  );
}

function KpiCard({
  label,
  value,
  icon,
  accent,
  highlight = false,
}: {
  label: string;
  value: number;
  icon: React.ReactNode;
  accent: string;
  highlight?: boolean;
}) {
  return (
    <div
      className={`bg-white border rounded-2xl p-4 shadow-sm flex items-center gap-3.5 ${
        highlight ? "border-red-200" : "border-slate-200"
      }`}
    >
      <div
        className={`w-11 h-11 rounded-xl flex items-center justify-center shrink-0 ${accent}`}
      >
        {icon}
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-slate-500 truncate">{label}</p>
        <p className="text-2xl font-bold text-slate-900 leading-tight">
          {value}
        </p>
      </div>
    </div>
  );
}
