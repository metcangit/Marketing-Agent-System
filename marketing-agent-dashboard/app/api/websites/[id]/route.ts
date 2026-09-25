import { NextRequest, NextResponse } from "next/server";
import { authenticatedBackendFetch, backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";


export async function DELETE(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;

  let response: Response;
  try {
    response = await authenticatedBackendFetch(`/websites/${id}`, { method: "DELETE" });
  } catch (error) {
    return backendUnavailableResponse(error);
  }

  if (response.status === 204) {
    return new NextResponse(null, { status: 204 });
  }

  return proxyBackendResponse(response);
}
