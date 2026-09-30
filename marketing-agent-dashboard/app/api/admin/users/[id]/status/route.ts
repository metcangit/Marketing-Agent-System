import { authenticatedBackendFetch } from "@/lib/backend";
import { proxyBackendResponse } from "@/lib/backendProxy";

export async function PATCH(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const response = await authenticatedBackendFetch(`/admin/users/${id}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
  return proxyBackendResponse(response);
}
