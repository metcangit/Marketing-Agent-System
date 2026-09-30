import { authenticatedBackendFetch } from "@/lib/backend";
import { proxyBackendResponse } from "@/lib/backendProxy";

type Context = { params: Promise<{ id: string; agentKey: string }> };

async function forward(request: Request, context: Context, method: string) {
  const { id, agentKey } = await context.params;
  const response = await authenticatedBackendFetch(`/admin/users/${id}/agents/${agentKey}`, {
    method,
    headers: method === "PATCH" ? { "Content-Type": "application/json" } : undefined,
    body: method === "PATCH" ? await request.text() : undefined,
  });
  return proxyBackendResponse(response);
}

export async function PUT(request: Request, context: Context) { return forward(request, context, "PUT"); }
export async function PATCH(request: Request, context: Context) { return forward(request, context, "PATCH"); }
export async function DELETE(request: Request, context: Context) { return forward(request, context, "DELETE"); }
