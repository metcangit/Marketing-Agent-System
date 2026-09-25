import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

export const BACKEND_API_URL = process.env.BACKEND_API_URL ?? "http://127.0.0.1:8001";

export async function authenticatedBackendFetch(path: string, init: RequestInit = {}) {
  const token = (await cookies()).get("saas_session")?.value;
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(`${BACKEND_API_URL}${path}`, { ...init, headers, cache: init.cache ?? "no-store" });
}

export async function apiGet<T>(path: string): Promise<T> {
  const response = await authenticatedBackendFetch(path);
  if (response.status === 401) redirect("/login");
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(payload?.detail ?? `Backend request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export async function apiGetOrNull<T>(path: string): Promise<T | null> {
  const response = await authenticatedBackendFetch(path);
  if (response.status === 401) redirect("/login");
  if (response.status === 404) return null;
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(payload?.detail ?? `Backend request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}
