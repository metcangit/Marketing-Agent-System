import { authenticatedBackendFetch } from "@/lib/backend";
import { proxyBackendResponse } from "@/lib/backendProxy";

export async function POST(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return proxyBackendResponse(await authenticatedBackendFetch(`/admin/users/${id}/subscription`, { method: "POST", headers: { "Content-Type": "application/json" }, body: await request.text() }));
}
