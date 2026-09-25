import { authenticatedBackendFetch, backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";


export async function POST(
  _request: Request,
  { params }: { params: Promise<{ id: string; activityId: string }> }
) {
  const { id, activityId } = await params;
  try {
    const response = await authenticatedBackendFetch(
      `/websites/${id}/twitter-activities/${activityId}/refresh-tracking`,
      { method: "POST", cache: "no-store" }
    );
    return proxyBackendResponse(response);
  } catch (error) {
    return backendUnavailableResponse(error);
  }
}
