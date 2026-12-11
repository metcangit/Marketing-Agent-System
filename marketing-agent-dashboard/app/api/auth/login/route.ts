import { NextResponse } from "next/server";
import { BACKEND_API_URL } from "@/lib/backend";
import { dashboardSessionCookie, embeddedSessionCookie, isTwitterEmbedTarget } from "@/lib/sessionCookies";

const SESSION_MAX_AGE = 60 * 60 * 24 * 14;

export async function POST(request: Request) {
  const response = await fetch(`${BACKEND_API_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
  const payload = await response.json().catch(() => null);
  if (!response.ok || !payload?.token) {
    return NextResponse.json(payload, { status: response.status });
  }
  const result = NextResponse.json({ user: payload.user });
  const next = new URL(request.url).searchParams.get("next");
  const cookie = dashboardSessionCookie.secure && isTwitterEmbedTarget(next)
    ? embeddedSessionCookie
    : dashboardSessionCookie;
  result.cookies.set({ ...cookie, value: payload.token, maxAge: SESSION_MAX_AGE });
  return result;
}
