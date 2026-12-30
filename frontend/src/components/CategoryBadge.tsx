import type { ComplaintCategory } from "@/lib/types";
import {
  Bug,
  Factory,
  FileWarning,
  Truck,
  Wrench,
} from "lucide-react";

const STYLES: Record<ComplaintCategory, string> = {
  "Late Delivery": "bg-sky-50 text-sky-700 ring-sky-200",
  "Product Bug": "bg-violet-50 text-violet-700 ring-violet-200",
  "Manufacturing Issue": "bg-rose-50 text-rose-700 ring-rose-200",
  "Invoice Issue": "bg-amber-50 text-amber-800 ring-amber-200",
  "Assembling Issue": "bg-teal-50 text-teal-700 ring-teal-200",
};

const ICONS: Record<ComplaintCategory, React.ReactNode> = {
  "Late Delivery": <Truck className="w-3.5 h-3.5 shrink-0" />,
  "Product Bug": <Bug className="w-3.5 h-3.5 shrink-0" />,
  "Manufacturing Issue": <Factory className="w-3.5 h-3.5 shrink-0" />,
  "Invoice Issue": <FileWarning className="w-3.5 h-3.5 shrink-0" />,
  "Assembling Issue": <Wrench className="w-3.5 h-3.5 shrink-0" />,
};

export function CategoryBadge({
  category,
  size = "sm",
}: {
  category: ComplaintCategory;
  size?: "sm" | "md";
}) {
  const padding = size === "md" ? "px-3 py-1 text-xs" : "px-2.5 py-0.5 text-xs";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-medium ring-1 ring-inset whitespace-nowrap ${padding} ${STYLES[category]}`}
    >
      {ICONS[category]}
      {category}
    </span>
  );
}
