import type { ComplaintPriority } from "@/lib/types";
import { AlertCircle, ArrowDown, Minus } from "lucide-react";

const STYLES: Record<ComplaintPriority, string> = {
  High: "bg-red-50 text-red-700 ring-red-200",
  Medium: "bg-amber-50 text-amber-700 ring-amber-200",
  Low: "bg-emerald-50 text-emerald-700 ring-emerald-200",
};

const ICONS: Record<ComplaintPriority, React.ReactNode> = {
  High: <AlertCircle className="w-3.5 h-3.5 shrink-0" />,
  Medium: <Minus className="w-3.5 h-3.5 shrink-0" />,
  Low: <ArrowDown className="w-3.5 h-3.5 shrink-0" />,
};

export function PriorityBadge({
  priority,
  size = "sm",
}: {
  priority: ComplaintPriority;
  size?: "sm" | "md";
}) {
  const padding = size === "md" ? "px-3 py-1 text-xs" : "px-2.5 py-0.5 text-xs";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-semibold ring-1 ring-inset whitespace-nowrap ${padding} ${STYLES[priority]}`}
    >
      {ICONS[priority]}
      {priority}
    </span>
  );
}
