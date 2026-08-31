import { NextRequest, NextResponse } from "next/server";
import { Prisma } from "@prisma/client";
import { prisma } from "@/lib/prisma";

interface CompetitorGap {
  domain: string;
  frequency: number;
  confirmed: boolean;
}

export async function POST(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  const { id: rawId } = await params;
  const id = Number(rawId);
  if (!Number.isInteger(id)) {
    return NextResponse.json({ error: "Invalid id" }, { status: 400 });
  }

  const body = await request.json().catch(() => null);
  const domain = body?.domain;
  const confirmed = body?.confirmed;
  if (typeof domain !== "string" || typeof confirmed !== "boolean") {
    return NextResponse.json(
      { error: "domain (string) and confirmed (boolean) are required" },
      { status: 400 }
    );
  }

  const auditRun = await prisma.auditRun.findUnique({ where: { id } });
  if (!auditRun) {
    return NextResponse.json({ error: "Audit run not found" }, { status: 404 });
  }

  const gaps = Array.isArray(auditRun.competitor_gaps_json)
    ? (auditRun.competitor_gaps_json as unknown as CompetitorGap[])
    : [];

  let found = false;
  const updatedGaps = gaps.map((gap) => {
    if (gap.domain === domain) {
      found = true;
      return { ...gap, confirmed };
    }
    return gap;
  });

  if (!found) {
    return NextResponse.json(
      { error: "Domain not found in competitor_gaps" },
      { status: 404 }
    );
  }

  const updated = await prisma.auditRun.update({
    where: { id },
    data: { competitor_gaps_json: updatedGaps as unknown as Prisma.InputJsonValue },
  });

  return NextResponse.json(updated);
}
