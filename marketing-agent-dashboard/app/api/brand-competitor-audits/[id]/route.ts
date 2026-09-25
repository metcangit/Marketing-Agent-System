import { NextRequest } from "next/server";
import { authenticatedBackendFetch, backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";


export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;

  let response: Response;
  try {
    response = await authenticatedBackendFetch(`/brand-competitor-audits/${id}`);
  } catch (error) {
    return backendUnavailableResponse(error);
  }

  return proxyBackendResponse(response);
}
