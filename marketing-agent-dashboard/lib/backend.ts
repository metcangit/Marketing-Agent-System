import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getSessionToken } from "./sessionCookies";
import { isSubscriptionExpired, SUBSCRIPTION_EXPIRED_URL } from "./subscriptionExpiry";

export const BACKEND_API_URL = process.env.BACKEND_API_URL ?? "http://127.0.0.1:8001";

export async function authenticatedBackendFetch(path: string, init: RequestInit = {}) {
  const token = getSessionToken(await cookies());
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  return fetch(`${BACKEND_API_URL}${path}`, { ...init, headers, cache: init.cache ?? "no-store" });
}

async function throwBackendError(response: Response): Promise<never> {
  const payload = await response.json().catch(() => null);
  if (isSubscriptionExpired(response.status, payload?.detail)) redirect(SUBSCRIPTION_EXPIRED_URL);
  throw new Error(payload?.detail ?? `Backend request failed (${response.status})`);
}

export async function apiGet<T>(path: string, loginUrl = "/login"): Promise<T> {
  const response = await authenticatedBackendFetch(path);
  if (response.status === 401) redirect(loginUrl);
  if (!response.ok) return throwBackendError(response);
  return response.json() as Promise<T>;
}

export async function apiGetOrNull<T>(path: string, loginUrl = "/login"): Promise<T | null> {
  const response = await authenticatedBackendFetch(path);
  if (response.status === 401) redirect(loginUrl);
  if (response.status === 404) return null;
  if (!response.ok) return throwBackendError(response);
  return response.json() as Promise<T>;
}
