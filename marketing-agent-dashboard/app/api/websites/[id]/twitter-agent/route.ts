import { backendUnavailableResponse, proxyBackendResponse } from "@/lib/backendProxy";

const BACKEND_API_URL = process.env.BACKEND_API_URL ?? "http://127.0.0.1:8000";

async function proxy(id: string, path = "") {
  try {
    const response = await fetch(`${BACKEND_API_URL}/websites/${id}/twitter-agent${path}`, {
      method: path ? "POST" : "GET",
      cache: "no-store",
    });
    return proxyBackendResponse(response);
  } catch (error) {
    return backendUnavailableResponse(error);
  }
}

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  return proxy(id);
}

export async function POST(
  request: Request,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id } = await params;
  const action = new URL(request.url).searchParams.get("action");
  if (action !== "start" && action !== "stop") {
    return Response.json({ detail: "Action must be start or stop." }, { status: 400 });
  }
  return proxy(id, `/${action}`);
}
