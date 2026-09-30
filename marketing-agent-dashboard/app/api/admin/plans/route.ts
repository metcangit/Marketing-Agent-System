import { authenticatedBackendFetch } from "@/lib/backend";
import { proxyBackendResponse } from "@/lib/backendProxy";

export async function POST(request: Request) {
  return proxyBackendResponse(await authenticatedBackendFetch("/admin/plans", { method: "POST", headers: { "Content-Type": "application/json" }, body: await request.text() }));
}
