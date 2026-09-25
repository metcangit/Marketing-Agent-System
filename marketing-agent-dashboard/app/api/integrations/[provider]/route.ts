import { authenticatedBackendFetch } from "@/lib/backend";
import { proxyBackendResponse } from "@/lib/backendProxy";

function valid(provider: string) {
  return provider === "twitter" || provider === "instagram";
}

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ provider: string }> }
) {
  const { provider } = await params;
  if (!valid(provider)) return Response.json({ detail: "Unknown provider" }, { status: 404 });
  return proxyBackendResponse(await authenticatedBackendFetch(`/integrations/${provider}`));
}

export async function PUT(
  request: Request,
  { params }: { params: Promise<{ provider: string }> }
) {
  const { provider } = await params;
  if (!valid(provider)) return Response.json({ detail: "Unknown provider" }, { status: 404 });
  const response = await authenticatedBackendFetch(`/integrations/${provider}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
  });
  return proxyBackendResponse(response);
}
