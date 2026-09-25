import { NextResponse } from "next/server";
import { authenticatedBackendFetch, backendUnavailableResponse } from "@/lib/backendProxy";


export async function GET(
  _request: Request,
  { params }: { params: Promise<{ filename: string }> }
) {
  const { filename } = await params;

  try {
    const response = await authenticatedBackendFetch(
      `/generated-images/${encodeURIComponent(filename)}`,
      { cache: "no-store" }
    );

    if (!response.ok) {
      return NextResponse.json(
        { detail: `Generated image not found (${response.status})` },
        { status: response.status }
      );
    }

    const contentType = response.headers.get("content-type") ?? "image/png";
    const body = await response.arrayBuffer();

    return new NextResponse(body, {
      status: response.status,
      headers: {
        "Content-Type": contentType,
        "Cache-Control": "public, max-age=3600",
      },
    });
  } catch (error) {
    return backendUnavailableResponse(error);
  }
}
