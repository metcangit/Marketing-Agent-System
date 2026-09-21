import { backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";

const BACKEND_API_URL = process.env.BACKEND_API_URL ?? "http://127.0.0.1:8000";

export async function POST(
  _request: Request,
  { params }: { params: Promise<{ id: string; activityId: string }> }
) {
  const { id, activityId } = await params;
  try {
    const response = await fetch(
      `${BACKEND_API_URL}/websites/${id}/twitter-activities/${activityId}/refresh-tracking`,
      { method: "POST", cache: "no-store" }
    );
    return proxyBackendResponse(response);
  } catch (error) {
    return backendUnavailableResponse(error);
  }
}
