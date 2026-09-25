import { NextRequest } from "next/server";
import { authenticatedBackendFetch, backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";


export async function POST(request: NextRequest) {
  const body = await request.text();

  let response: Response;
  try {
    response = await authenticatedBackendFetch(`/instagram-audits/flag-comment`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body || "{}",
    });
  } catch (error) {
    return backendUnavailableResponse(error);
  }

  return proxyBackendResponse(response);
}
