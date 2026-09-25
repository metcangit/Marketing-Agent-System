import { NextRequest, NextResponse } from "next/server";
import { authenticatedBackendFetch } from "@/lib/backend";
import { proxyBackendResponse } from "@/lib/backendProxy";

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id: rawId } = await params;
  const id = Number(rawId);
  if (!Number.isInteger(id)) {
    return NextResponse.json({ error: "Invalid id" }, { status: 400 });
  }

  const body = await request.json().catch(() => null);
  const domain = body?.domain;
  const confirmed = body?.confirmed;
  if (typeof domain !== "string" || typeof confirmed !== "boolean") {
    return NextResponse.json(
      { error: "domain (string) and confirmed (boolean) are required" },
      { status: 400 }
    );
  }

  const response = await authenticatedBackendFetch(`/audit-runs/${id}/competitors`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ domain, confirmed }),
  });
  return proxyBackendResponse(response);
}
