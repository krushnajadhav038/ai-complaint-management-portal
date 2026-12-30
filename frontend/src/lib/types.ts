export type ComplaintCategory =
  | "Late Delivery"
  | "Product Bug"
  | "Manufacturing Issue"
  | "Invoice Issue"
  | "Assembling Issue";

export type ComplaintPriority = "Low" | "Medium" | "High";

export type ComplaintStatus = "Pending" | "In Progress" | "Resolved";

export type SortField =
  | "product_category"
  | "product"
  | "category"
  | "priority"
  | "created_at"
  | "status";

export type SortOrder = "asc" | "desc";

export const COMPLAINT_CATEGORIES: ComplaintCategory[] = [
  "Late Delivery",
  "Product Bug",
  "Manufacturing Issue",
  "Invoice Issue",
  "Assembling Issue",
];

export const COMPLAINT_PRIORITIES: ComplaintPriority[] = [
  "High",
  "Medium",
  "Low",
];

export const COMPLAINT_STATUSES: ComplaintStatus[] = [
  "Pending",
  "In Progress",
  "Resolved",
];

export interface Complaint {
  id: string;
  customer_name: string | null;
  customer_email: string | null;
  order_reference: string | null;

  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  audio_url: string;

  transcript: string;
  detected_language: string | null;
  stt_provider: string;

  product: string;
  category: ComplaintCategory;
  summary: string;
  priority: ComplaintPriority;
  priority_reason: string | null;
  llm_provider: string;

  status: ComplaintStatus;
  admin_notes: string | null;

  created_at: string;
  updated_at: string;
}

export interface ComplaintListResponse {
  items: Complaint[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  sort_by: SortField;
  sort_order: SortOrder;
}

export interface CountItem {
  label: string;
  count: number;
}

export interface ComplaintStatsResponse {
  total: number;
  by_status: CountItem[];
  by_priority: CountItem[];
  by_category: CountItem[];
  by_product: CountItem[];
}

export interface ProviderStatus {
  configured: boolean;
  provider: string;
  detail: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  database: "connected" | "error";
  database_error: string | null;
  stt: ProviderStatus;
  llm: ProviderStatus;
}

export interface ComplaintQueryParams {
  product?: string;
  category?: ComplaintCategory | "";
  priority?: ComplaintPriority | "";
  status?: ComplaintStatus | "";
  date_from?: string;
  date_to?: string;
  search?: string;
  sort_by?: SortField;
  sort_order?: SortOrder;
  page?: number;
  page_size?: number;
}
