import type { ComplaintStatus } from "@/lib/types";
import { CheckCircle2, Clock, Loader2 } from "lucide-react";

const STYLES: Record<ComplaintStatus, string> = {
  Pending: "bg-slate-100 text-slate-700 ring-slate-200",
  "In Progress": "bg-indigo-50 text-indigo-700 ring-indigo-200",
  Resolved: "bg-emerald-50 text-emerald-700 ring-emerald-200",
};

const ICONS: Record<ComplaintStatus, React.ReactNode> = {
  Pending: <Clock className="w-3.5 h-3.5 shrink-0" />,
  "In Progress": <Loader2 className="w-3.5 h-3.5 shrink-0" />,
  Resolved: <CheckCircle2 className="w-3.5 h-3.5 shrink-0" />,
};

export function StatusBadge({
  status,
  size = "sm",
}: {
  status: ComplaintStatus;
  size?: "sm" | "md";
}) {
  const padding = size === "md" ? "px-3 py-1 text-xs" : "px-2.5 py-0.5 text-xs";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-semibold ring-1 ring-inset whitespace-nowrap ${padding} ${STYLES[status]}`}
    >
      {ICONS[status]}
      {status}
    </span>
  );
}
