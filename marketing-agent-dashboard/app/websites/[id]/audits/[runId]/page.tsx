import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import IssuesTable from "./IssuesTable";
import CompetitorList from "./CompetitorList";

export const dynamic = "force-dynamic";

interface Issue {
  type: string;
  severity: "critical" | "warning" | "info";
  detail: string;
  data?: unknown;
}

interface CompetitorGap {
  domain: string;
  frequency: number;
  confirmed: boolean;
}

function scoreColor(score: number | null) {
  if (score === null) return "text-neutral-400";
  if (score >= 80) return "text-emerald-600";
  if (score >= 50) return "text-amber-600";
  return "text-red-600";
}

export default async function AuditRunPage({
  params,
}: {
  params: Promise<{ id: string; runId: string }>;
}) {
  const { id, runId } = await params;
  const websiteId = Number(id);
  const auditRunId = Number(runId);

  if (!Number.isInteger(websiteId) || !Number.isInteger(auditRunId)) {
    notFound();
  }

  const auditRun = await prisma.auditRun.findUnique({
    where: { id: auditRunId },
    include: { website: true },
  });

  if (!auditRun || auditRun.website_id !== websiteId) {
    notFound();
  }

  const issues = (
    Array.isArray(auditRun.issues_json) ? auditRun.issues_json : []
  ) as unknown as Issue[];
  const competitorGaps = (
    Array.isArray(auditRun.competitor_gaps_json) ? auditRun.competitor_gaps_json : []
  ) as unknown as CompetitorGap[];

  return (
    <div>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-neutral-900">Audit #{auditRun.id}</h1>
          <p className="mt-1 text-sm text-neutral-500">{auditRun.website.url}</p>
        </div>
        <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-xs font-medium text-neutral-700">
          {auditRun.status}
        </span>
      </div>

      <div className="mt-6 flex items-center gap-6 rounded-lg border border-neutral-200 p-6">
        <div>
          <div className={`text-4xl font-semibold ${scoreColor(auditRun.score)}`}>
            {auditRun.score ?? "—"}
          </div>
          <div className="mt-1 text-xs text-neutral-500">Score / 100</div>
        </div>
        <div className="text-sm text-neutral-500">
          <div>Started: {auditRun.started_at.toLocaleString()}</div>
          <div>
            Completed: {auditRun.completed_at ? auditRun.completed_at.toLocaleString() : "—"}
          </div>
        </div>
      </div>

      <h2 className="mt-8 text-sm font-semibold text-neutral-900">Issues</h2>
      <IssuesTable issues={issues} />

      <h2 className="mt-8 text-sm font-semibold text-neutral-900">Suggested Competitors</h2>
      <CompetitorList auditRunId={auditRun.id} initialGaps={competitorGaps} />
    </div>
  );
}
