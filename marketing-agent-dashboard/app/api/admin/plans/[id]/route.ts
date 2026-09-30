import { authenticatedBackendFetch } from "@/lib/backend";
import { proxyBackendResponse } from "@/lib/backendProxy";

export async function PUT(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return proxyBackendResponse(await authenticatedBackendFetch(`/admin/plans/${id}`, { method: "PUT", headers: { "Content-Type": "application/json" }, body: await request.text() }));
}
