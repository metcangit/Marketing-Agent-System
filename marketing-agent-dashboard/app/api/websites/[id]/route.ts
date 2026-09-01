import { NextRequest, NextResponse } from "next/server";
import { backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";

const BACKEND_API_URL = process.env.BACKEND_API_URL ?? "http://127.0.0.1:8000";

export async function DELETE(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;

  let response: Response;
  try {
    response = await fetch(`${BACKEND_API_URL}/websites/${id}`, { method: "DELETE" });
  } catch (error) {
    return backendUnavailableResponse(error);
  }

  if (response.status === 204) {
    return new NextResponse(null, { status: 204 });
  }

  return proxyBackendResponse(response);
}
