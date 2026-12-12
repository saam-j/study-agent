const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "study_agent_token";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export const tokenStore = {
  get: () => (typeof window === "undefined" ? null : localStorage.getItem(TOKEN_KEY)),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

function errorMessage(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown })?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg).replace(/^Value error, /, "");
  return fallback;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData) && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Is the backend running?");
  }
  const body = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, errorMessage(body, `Request failed (${res.status})`));
  return body as T;
}

export type User = { id: string; email: string; full_name: string; created_at: string };
export type AuthResponse = { access_token: string; token_type: string; user: User };

export const authApi = {
  register: (email: string, password: string, full_name: string) =>
    apiFetch<AuthResponse>("/api/auth/register", { method: "POST", body: JSON.stringify({ email, password, full_name }) }),
  login: (email: string, password: string) =>
    apiFetch<AuthResponse>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  me: () => apiFetch<User>("/api/auth/me"),
};

export type Subject = { id: string; name: string; description: string | null; created_at: string };
export type DocStatus = "pending" | "processing" | "completed" | "failed";
export type DocumentItem = {
  id: string; subject_id: string | null; filename: string; file_type: string; file_size: number;
  status: DocStatus; error_message: string | null; page_count: number | null; created_at: string;
};
export type SearchResult = {
  chunk_id: string; document_id: string; document_name: string; page_number: number | null;
  heading: string | null; content: string; score: number;
};

export const libraryApi = {
  subjects: () => apiFetch<Subject[]>("/api/subjects"),
  createSubject: (name: string) => apiFetch<Subject>("/api/subjects", { method: "POST", body: JSON.stringify({ name }) }),
  deleteSubject: (id: string) => apiFetch<null>(`/api/subjects/${id}`, { method: "DELETE" }),
  documents: (subjectId?: string) =>
    apiFetch<DocumentItem[]>(`/api/documents${subjectId ? `?subject_id=${subjectId}` : ""}`),
  upload: (file: File, subjectId?: string) => {
    const form = new FormData();
    form.append("file", file);
    if (subjectId) form.append("subject_id", subjectId);
    return apiFetch<DocumentItem>("/api/documents", { method: "POST", body: form });
  },
  deleteDocument: (id: string) => apiFetch<null>(`/api/documents/${id}`, { method: "DELETE" }),
  retryDocument: (id: string) => apiFetch<DocumentItem>(`/api/documents/${id}/retry`, { method: "POST" }),
  search: (query: string, subjectId?: string) =>
    apiFetch<{ results: SearchResult[] }>("/api/search", {
      method: "POST",
      body: JSON.stringify({ query, subject_id: subjectId || null, top_k: 5 }),
    }),
};
