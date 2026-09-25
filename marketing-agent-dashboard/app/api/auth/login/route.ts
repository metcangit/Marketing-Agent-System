import { NextResponse } from "next/server";
import { BACKEND_API_URL } from "@/lib/backend";

export async function POST(request: Request) {
  const response = await fetch(`${BACKEND_API_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
  const payload = await response.json().catch(() => null);
  const result = NextResponse.json(payload, { status: response.status });
  if (response.ok && payload?.token) {
    result.cookies.set("saas_session", payload.token, {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production",
      path: "/",
      maxAge: 60 * 60 * 24 * 14,
    });
  }
  return result;
}
