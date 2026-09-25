import { NextResponse } from "next/server";
import { authenticatedBackendFetch } from "@/lib/backend";

export async function POST() {
  await authenticatedBackendFetch("/auth/logout", { method: "POST" }).catch(() => null);
  const response = NextResponse.json({ ok: true });
  response.cookies.delete("saas_session");
  return response;
}
