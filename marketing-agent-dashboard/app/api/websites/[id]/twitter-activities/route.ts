import { backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";

const BACKEND_API_URL = process.env.BACKEND_API_URL ?? "http://127.0.0.1:8000";

export async function GET(
  request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  const type = new URL(request.url).searchParams.get("type");
  const query = type ? `?activity_type=${encodeURIComponent(type)}` : "";
  try {
    const response = await fetch(
      `${BACKEND_API_URL}/websites/${id}/twitter-activities${query}`,
      { cache: "no-store" }
    );
    return proxyBackendResponse(response);
  } catch (error) {
    return backendUnavailableResponse(error);
  }
}
