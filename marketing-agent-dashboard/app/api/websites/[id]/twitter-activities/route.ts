import { authenticatedBackendFetch, backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";


export async function GET(
  request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  const type = new URL(request.url).searchParams.get("type");
  const query = type ? `?activity_type=${encodeURIComponent(type)}` : "";
  try {
    const response = await authenticatedBackendFetch(
      `/websites/${id}/twitter-activities${query}`,
      { cache: "no-store" }
    );
    return proxyBackendResponse(response);
  } catch (error) {
    return backendUnavailableResponse(error);
  }
}
