import { NextResponse } from "next/server";
export { authenticatedBackendFetch } from "./backend";

export function backendUnavailableResponse(error: unknown) {
  const detail =
    error instanceof Error
      ? `Backend request failed: ${error.message}`
      : "Backend request failed";

  return NextResponse.json({ detail }, { status: 502 });
}

export async function proxyBackendResponse(response: Response) {
  const text = await response.text();
  const contentType = response.headers.get("content-type") ?? "";

  if (contentType.includes("application/json")) {
    return new NextResponse(text, {
      status: response.status,
      headers: { "Content-Type": "application/json" },
    });
  }

  return NextResponse.json(
    {
      detail:
        text.trim() ||
        `Backend request failed with status ${response.status}`,
    },
    { status: response.status }
  );
}
