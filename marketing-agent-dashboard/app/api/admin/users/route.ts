import { authenticatedBackendFetch } from "@/lib/backend";
import { proxyBackendResponse } from "@/lib/backendProxy";

export async function POST(request: Request) {
  const response = await authenticatedBackendFetch("/admin/users", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
  return proxyBackendResponse(response);
}
