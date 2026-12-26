import type { ApiError } from "./types";
import { getIdToken } from "./auth";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export class ApiRequestError extends Error {
  code: string;
  correlationId: string;
  status: number;
  retryGuidance: string | null;

  constructor(status: number, payload: ApiError) {
    super(payload.message);
    this.name = "ApiRequestError";
    this.code = payload.code;
    this.correlationId = payload.correlation_id;
    this.status = status;
    this.retryGuidance = payload.retry_guidance ?? null;
  }
}

async function request<T>(
  path: string,
  user: string,
  init?: RequestInit,
): Promise<T> {
  const isForm = typeof FormData !== "undefined" && init?.body instanceof FormData;
  const token = getIdToken();
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: {
      ...(isForm ? {} : { "Content-Type": "application/json" }),
      "X-Demo-User": user,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    const payload = (await response.json().catch(() => ({}))) as Partial<ApiError>;
    throw new ApiRequestError(response.status, {
      code: payload.code ?? "HTTP_ERROR",
      message: payload.message ?? `Request failed with status ${response.status}`,
      correlation_id: payload.correlation_id ?? "unknown",
      retry_guidance: payload.retry_guidance ?? null,
    });
  }

  return (await response.json()) as T;
}

export function apiGet<T>(path: string, user: string, signal?: AbortSignal): Promise<T> {
  return request<T>(path, user, { signal });
}

export function apiPost<T>(path: string, user: string, body: unknown): Promise<T> {
  return request<T>(path, user, { method: "POST", body: JSON.stringify(body) });
}

export function apiPatch<T>(path: string, user: string, body: unknown): Promise<T> {
  return request<T>(path, user, { method: "PATCH", body: JSON.stringify(body) });
}

export function apiUpload<T>(path: string, user: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  return request<T>(path, user, { method: "POST", body: form });
}
