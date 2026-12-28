import type {
  DashboardStats,
  DetailedReport,
  DocumentStatus,
  DocumentSummary,
  InstitutionalPolicy,
  RagChunk,
  TokenResponse,
  User,
} from "../types";

const TOKEN_KEY = "docudetect_token";
const API_URL_KEY = "docudetect_api_url";

function normalizeApiUrl(raw: string): string {
  const trimmed = raw.trim().replace(/\/+$/, "");
  if (!trimmed) return "";
  return trimmed.endsWith("/api") ? trimmed : `${trimmed}/api`;
}

export function getApiBase(): string {
  if (typeof window !== "undefined") {
    const paramApi = new URLSearchParams(window.location.search).get("api");
    if (paramApi) {
      const normalized = normalizeApiUrl(paramApi);
      if (normalized) {
        localStorage.setItem(API_URL_KEY, normalized);
        return normalized;
      }
    }
  }
  const custom = localStorage.getItem(API_URL_KEY);
  if (custom) return normalizeApiUrl(custom);
  if (import.meta.env.VITE_API_URL) return normalizeApiUrl(String(import.meta.env.VITE_API_URL));
  if (typeof window !== "undefined" && window.location.hostname.endsWith("github.io")) {
    return "https://docudetect-ai.onrender.com/api";
  }
  return "/api";
}

export function setApiBase(url: string | null): void {
  if (url && url.trim()) {
    localStorage.setItem(API_URL_KEY, normalizeApiUrl(url));
  } else {
    localStorage.removeItem(API_URL_KEY);
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let res: Response;
  try {
    res = await fetch(`${getApiBase()}${path}`, { ...init, headers });
  } catch {
    throw new Error(
      `Cannot reach backend API (${getApiBase()}). Ensure the backend server is running.`
    );
  }
  if (!res.ok) {
    let detail =
      res.status >= 502
        ? "Backend API is starting up or unreachable (port 8000). Please wait a moment and retry."
        : `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      } else if (Array.isArray(errBody?.detail)) {
        detail = errBody.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join("; ");
      } else if (errBody?.detail) {
        detail = JSON.stringify(errBody.detail);
      }
    } catch {
      if (res.status === 500) {
        detail = "Backend API connection error (port 8000 may still be starting).";
      }
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  register(email: string, full_name: string, password: string): Promise<TokenResponse> {
    return request<TokenResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password }),
    });
  },
  login(email: string, password: string): Promise<TokenResponse> {
    return request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
  me(): Promise<User> {
    return request<User>("/auth/me");
  },
  getModelsStatus(): Promise<DashboardStats["models_status"]> {
    return request<DashboardStats["models_status"]>("/models/status");
  },
  getDashboardSummary(): Promise<DashboardStats> {
    return request<DashboardStats>("/dashboard/summary");
  },
  uploadDocument(file: File): Promise<DocumentSummary> {
    const form = new FormData();
    form.append("file", file);
    return request<DocumentSummary>("/documents/upload", {
      method: "POST",
      body: form,
    });
  },
  listDocuments(params?: { q?: string; file_type?: string; status?: string }): Promise<DocumentSummary[]> {
    const qs = new URLSearchParams();
    if (params?.q) qs.set("q", params.q);
    if (params?.file_type) qs.set("file_type", params.file_type);
    if (params?.status) qs.set("status", params.status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<DocumentSummary[]>(`/documents${suffix}`);
  },
  getDocumentStatus(id: string): Promise<DocumentStatus> {
    return request<DocumentStatus>(`/documents/${id}/status`);
  },
  getDocumentReport(id: string): Promise<DetailedReport> {
    return request<DetailedReport>(`/documents/${id}/report`);
  },
  async downloadPdfReport(id: string, filename: string): Promise<void> {
    const token = getStoredToken();
    const res = await fetch(`${getApiBase()}/documents/${id}/report.pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) {
      throw new Error("Failed to download PDF report.");
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `docudetect_report_${filename}.pdf`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  },
  deleteDocument(id: string): Promise<void> {
    return request<void>(`/documents/${id}`, { method: "DELETE" });
  },
  getRagSources(): Promise<{ sources: Array<{ source_id: string; title: string; type: string }> }> {
    return request("/rag/sources");
  },
  queryRag(query: string, top_k = 4): Promise<{ query: string; retrieval_backend: string; chunks: RagChunk[] }> {
    return request("/rag/query", {
      method: "POST",
      body: JSON.stringify({ query, top_k }),
    });
  },
  listPolicies(): Promise<InstitutionalPolicy[]> {
    return request<InstitutionalPolicy[]>("/rag/policies");
  },
  createPolicy(payload: { title: string; organization: string; content: string }): Promise<InstitutionalPolicy> {
    return request<InstitutionalPolicy>("/rag/policies", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  deletePolicy(id: string): Promise<void> {
    return request<void>(`/rag/policies/${id}`, { method: "DELETE" });
  },
  updateSettings(payload: {
    retention_hours?: number;
    preferred_theme?: "light" | "dark";
    auto_delete_raw_files?: boolean;
  }): Promise<User> {
    return request<User>("/settings", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },
};
