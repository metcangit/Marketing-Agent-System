import { NextResponse } from "next/server";
import { BACKEND_API_URL } from "@/lib/backend";

export async function POST(request: Request) {
  try {
    const response = await fetch(`${BACKEND_API_URL}/auth/forgot-password`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: await request.text(),
    });
    const payload = await response.json().catch(() => null);
    return NextResponse.json(payload, { status: response.status });
  } catch {
    return NextResponse.json({ detail: "Password reset service is unavailable." }, { status: 502 });
  }
}
