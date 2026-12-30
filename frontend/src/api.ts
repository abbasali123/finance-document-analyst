import type {
  AppConfig, AskResult, Comparison, DocumentInfo, MonthlyReport, Summary, Transaction, TransactionPage,
} from "./types";

const KEY = "finance.apiKey";
export const getApiKey = (): string => localStorage.getItem(KEY) ?? "";
export const setApiKey = (v: string): void => {
  if (v) localStorage.setItem(KEY, v);
  else localStorage.removeItem(KEY);
};

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}, json = true): Promise<T> {
  const headers: Record<string, string> = json ? { "Content-Type": "application/json" } : {};
  const key = getApiKey();
  if (key) headers["X-API-Key"] = key;
  const res = await fetch(`/api${path}`, { ...init, headers: { ...headers, ...init.headers } });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch { /* keep statusText */ }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

const qs = (p: Record<string, string | number | boolean | undefined>): string => {
  const e = Object.entries(p).filter(([, v]) => v !== undefined && v !== "" && v !== false);
  return e.length ? "?" + new URLSearchParams(e.map(([k, v]) => [k, String(v)])).toString() : "";
};

export const api = {
  config: () => request<AppConfig>("/config"),
  summary: () => request<Summary>("/summary"),
  transactions: (p: { month?: string; category?: string; q?: string; anomalies?: boolean; limit?: number }) =>
    request<TransactionPage>(`/transactions${qs(p)}`),
  setCategory: (id: number, category: string) =>
    request<Transaction>(`/transactions/${id}`, { method: "PATCH", body: JSON.stringify({ category }) }),
  documents: () => request<DocumentInfo[]>("/documents"),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentInfo>("/documents", { method: "POST", body: form }, false);
  },
  deleteDocument: (id: number) => request<void>(`/documents/${id}`, { method: "DELETE" }),
  ask: (question: string) => request<AskResult>("/ask", { method: "POST", body: JSON.stringify({ question }) }),
  report: (month: string) => request<MonthlyReport>(`/reports/monthly${qs({ month })}`),
  compare: (a: string, b: string) => request<Comparison>(`/compare${qs({ a, b })}`),
  async reportMarkdown(month: string): Promise<string> {
    const key = getApiKey();
    const res = await fetch(`/api/reports/monthly.md${qs({ month })}`, { headers: key ? { "X-API-Key": key } : {} });
    if (!res.ok) throw new ApiError(res.status, res.statusText);
    return res.text();
  },
};
