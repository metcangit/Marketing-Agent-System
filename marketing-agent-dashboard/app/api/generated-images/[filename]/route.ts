import { NextResponse } from "next/server";
import { backendUnavailableResponse } from "@/lib/backendProxy";

const BACKEND_API_URL = process.env.BACKEND_API_URL ?? "http://127.0.0.1:8000";

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ filename: string }> }
) {
  const { filename } = await params;

  try {
    const response = await fetch(
      `${BACKEND_API_URL}/generated-images/${encodeURIComponent(filename)}`,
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
