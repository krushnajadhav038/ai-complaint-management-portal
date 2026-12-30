import type {
  Complaint,
  ComplaintListResponse,
  ComplaintQueryParams,
  ComplaintStatsResponse,
  ComplaintStatus,
  HealthResponse,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed with status ${res.status}`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        message = data.detail;
      } else if (Array.isArray(data?.detail)) {
        message = data.detail.map((d: { msg?: string }) => d.msg || String(d)).join(", ");
      }
    } catch {
      // keep fallback message
    }
    throw new ApiError(message, res.status);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export function getAudioSrc(audioUrl: string): string {
  if (audioUrl.startsWith("http://") || audioUrl.startsWith("https://")) {
    return audioUrl;
  }
  return `${API_BASE_URL}${audioUrl.startsWith("/") ? "" : "/"}${audioUrl}`;
}

export async function fetchHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_BASE_URL}/api/health`, {
    cache: "no-store",
  });
  return handleResponse<HealthResponse>(res);
}

export async function uploadComplaintAudio(
  file: File,
  metadata?: {
    customer_name?: string;
    customer_email?: string;
    order_reference?: string;
  }
): Promise<Complaint> {
  const formData = new FormData();
  formData.append("file", file);
  if (metadata?.customer_name?.trim()) {
    formData.append("customer_name", metadata.customer_name.trim());
  }
  if (metadata?.customer_email?.trim()) {
    formData.append("customer_email", metadata.customer_email.trim());
  }
  if (metadata?.order_reference?.trim()) {
    formData.append("order_reference", metadata.order_reference.trim());
  }

  const res = await fetch(`${API_BASE_URL}/api/complaints/upload`, {
    method: "POST",
    body: formData,
  });
  return handleResponse<Complaint>(res);
}

export async function fetchComplaints(
  params: ComplaintQueryParams = {}
): Promise<ComplaintListResponse> {
  const qs = new URLSearchParams();
  if (params.product) qs.set("product", params.product);
  if (params.category) qs.set("category", params.category);
  if (params.priority) qs.set("priority", params.priority);
  if (params.status) qs.set("status", params.status);
  if (params.date_from) qs.set("date_from", params.date_from);
  if (params.date_to) qs.set("date_to", params.date_to);
  if (params.search?.trim()) qs.set("search", params.search.trim());
  if (params.sort_by) qs.set("sort_by", params.sort_by);
  if (params.sort_order) qs.set("sort_order", params.sort_order);
  if (params.page) qs.set("page", String(params.page));
  if (params.page_size) qs.set("page_size", String(params.page_size));

  const query = qs.toString();
  const res = await fetch(
    `${API_BASE_URL}/api/complaints${query ? `?${query}` : ""}`,
    { cache: "no-store" }
  );
  return handleResponse<ComplaintListResponse>(res);
}

export async function fetchComplaintById(id: string): Promise<Complaint> {
  const res = await fetch(`${API_BASE_URL}/api/complaints/${id}`, {
    cache: "no-store",
  });
  return handleResponse<Complaint>(res);
}

export async function fetchComplaintStats(): Promise<ComplaintStatsResponse> {
  const res = await fetch(`${API_BASE_URL}/api/complaints/stats`, {
    cache: "no-store",
  });
  return handleResponse<ComplaintStatsResponse>(res);
}

export async function fetchProducts(): Promise<string[]> {
  const res = await fetch(`${API_BASE_URL}/api/products`, {
    cache: "no-store",
  });
  return handleResponse<string[]>(res);
}

export async function updateComplaintStatus(
  id: string,
  status: ComplaintStatus,
  admin_notes?: string
): Promise<Complaint> {
  const body: { status: ComplaintStatus; admin_notes?: string } = { status };
  if (admin_notes !== undefined) {
    body.admin_notes = admin_notes;
  }
  const res = await fetch(`${API_BASE_URL}/api/complaints/${id}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return handleResponse<Complaint>(res);
}

export async function deleteComplaint(id: string): Promise<void> {
  const res = await fetch(`${API_BASE_URL}/api/complaints/${id}`, {
    method: "DELETE",
  });
  return handleResponse<void>(res);
}
