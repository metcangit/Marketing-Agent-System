import { NextResponse } from "next/server";
import { authenticatedBackendFetch } from "@/lib/backend";
import { dashboardSessionCookie, embeddedSessionCookie } from "@/lib/sessionCookies";

export async function POST() {
  await authenticatedBackendFetch("/auth/logout", { method: "POST" }).catch(() => null);
  const response = NextResponse.json({ ok: true });
  response.cookies.set({ ...dashboardSessionCookie, value: "", maxAge: 0 });
  if (dashboardSessionCookie.secure) {
    response.cookies.set({ ...embeddedSessionCookie, value: "", maxAge: 0 });
  }
  return response;
}
