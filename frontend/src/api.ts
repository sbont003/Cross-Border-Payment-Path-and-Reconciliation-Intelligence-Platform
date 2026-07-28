const API_BASE = import.meta.env.VITE_API_BASE ?? "";

async function request<T>(path: string, options: RequestInit = {}, token?: string | null): Promise<T> {
  const headers = new Headers(options.headers || {});
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof URLSearchParams) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch {
      /* ignore */
    }
    throw new Error(typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return res.json();
}

export async function login(email: string, password: string) {
  const body = new URLSearchParams({ username: email, password });
  return request<{ access_token: string }>("/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
}

export type User = { id: string; email: string; full_name: string; role: string };
export type DashboardStats = {
  total_payments: number;
  delayed: number;
  open_cases: number;
  total_value_leakage: number | string;
  avg_delay_hours: number;
  cases_by_priority: Record<string, number>;
  leakage_trend_7d: { date: string; value_leakage: number }[];
};
export type Payment = {
  id: string;
  transaction_id: string;
  uetr: string;
  sender_name: string;
  beneficiary_name: string;
  sender_country: string;
  beneficiary_country: string;
  source_currency: string;
  target_currency: string;
  original_amount: number | string;
  expected_beneficiary_amount: number | string;
  received_beneficiary_amount?: number | string | null;
  status: string;
  current_stage: string;
  current_location: string;
  hops?: JourneyHop[];
};
export type JourneyHop = {
  id: string;
  sequence: number;
  stage: string;
  institution: string;
  status: string;
  fee_amount: number | string;
  delay_hours: number;
  delay_reason?: string;
  message?: string;
  iso_status_code?: string;
};
export type Case = {
  id: string;
  title: string;
  summary: string;
  priority: string;
  value_difference: number | string;
  delay_duration_hours: number;
  delay_location?: string;
  leakage_report: Record<string, unknown>;
  technical_report: Record<string, unknown>;
  business_report: Record<string, unknown>;
  payment?: Payment;
};

export const api = {
  me: (token: string) => request<User>("/api/v1/auth/me", {}, token),
  stats: (token: string) => request<DashboardStats>("/api/v1/dashboard/stats", {}, token),
  payments: (token: string) => request<Payment[]>("/api/v1/payments", {}, token),
  payment: (token: string, id: string) => request<Payment>(`/api/v1/payments/${id}`, {}, token),
  cases: (token: string) => request<Case[]>("/api/v1/cases", {}, token),
  case: (token: string, id: string) => request<Case>(`/api/v1/cases/${id}`, {}, token),
  investigate: (token: string, id: string) =>
    request<Case>(`/api/v1/payments/${id}/investigate`, { method: "POST" }, token),
};
