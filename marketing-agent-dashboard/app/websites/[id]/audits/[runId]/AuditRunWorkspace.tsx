"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import { useEffect, useRef, useState } from "react";
import AgentIntroCard from "@/components/AgentIntroCard";
import AuditProgressAnimation from "@/components/AuditProgressAnimation";
import IssuesTable from "./IssuesTable";
import CompetitorList from "./CompetitorList";
import RedditResult, { type RedditData } from "./RedditResult";

const AI_AUDIT_CHECKS = [
  "Text content quality & word counts",
  "Image alt text coverage",
  "Blog content strategy & topic gaps",
  "Mobile page speed",
  "Search visibility & competitors",
  "Relevant Reddit conversations",
];

interface Issue {
  type: string;
  severity: "high" | "medium" | "low";
  detail: string;
  page?: string | null;
  data?: unknown;
}

interface CompetitorGap {
  domain: string;
  frequency: number;
  confirmed: boolean;
}

interface AuditReportSection {
  status?: string;
  findings?: string[];
  recommendations?: string[];
  recommended_topics?: string[];
}

interface AuditReport {
  summary?: {
    site?: string;
    brand?: string | null;
    pages_checked?: number;
    overall_status?: string;
    average_words_per_page?: number;
    average_mobile_speed?: number | null;
  };
  priority_actions?: string[];
  text_content?: AuditReportSection;
  images?: AuditReportSection;
  blog_strategy?: AuditReportSection;
  speed?: AuditReportSection;
  search_visibility?: AuditReportSection;
  page_recommendations?: Array<{
    url: string;
    word_count?: number;
    images_missing_alt?: number;
    suggestions?: string[];
  }>;
}

interface AuditPayload {
  items?: Issue[];
  report?: AuditReport;
}

interface AuditRunData {
  id: number;
  website_id: number;
  status: string;
  score: number | null;
  issues_json: AuditPayload | Issue[] | null;
  competitor_gaps_json: CompetitorGap[] | null;
  reddit_json: RedditData | null;
  started_at: string;
  completed_at: string | null;
}

function scoreColor(score: number | null) {
  if (score === null) return "text-neutral-400";
  if (score >= 80) return "text-emerald-600";
  if (score >= 50) return "text-amber-600";
  return "text-red-600";
}

const DATE_FORMATTER = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "short",
  timeStyle: "medium",
  timeZone: "Asia/Kolkata",
});

function formatDate(value: string) {
  return DATE_FORMATTER.format(new Date(value));
}

export default function AuditRunWorkspace({
  siteUrl,
  clientName,
  cmsType,
  connectionStatus,
  initialAuditRun,
}: {
  websiteId: number;
  siteUrl: string;
  clientName: string;
  cmsType: string;
  connectionStatus: string;
  initialAuditRun: AuditRunData;
}) {
  const [auditRun, setAuditRun] = useState<AuditRunData>(initialAuditRun);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  useEffect(() => {
    if (auditRun.status !== "pending" && auditRun.status !== "running") return;

    pollRef.current = setInterval(async () => {
      const res = await fetchAgentApi(`/api/audits/${auditRun.id}`);
      if (!res.ok) return;
      const data = (await res.json()) as AuditRunData;
      setAuditRun(data);
      if (data.status === "complete" || data.status === "failed") {
        if (pollRef.current) clearInterval(pollRef.current);
      }
    }, 2000);

    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [auditRun.status]);

  const auditPayload = auditRun.issues_json;
  const issues = (
    Array.isArray(auditPayload) ? auditPayload : auditPayload?.items ?? []
  ) as Issue[];
  const report = !Array.isArray(auditPayload) ? auditPayload?.report : undefined;
  const competitorGaps = Array.isArray(auditRun.competitor_gaps_json)
    ? auditRun.competitor_gaps_json
    : [];

  const isWaiting = auditRun.status === "pending" || auditRun.status === "running";
  const isFailed = auditRun.status === "failed";

  return (
    <div>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-neutral-900 dark:text-neutral-100">
            Audit #{auditRun.id}
          </h1>
          <p className="mt-1 text-sm text-neutral-500">{siteUrl}</p>
        </div>
        <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-xs font-medium text-neutral-700 dark:bg-neutral-900 dark:text-neutral-300">
          {auditRun.status}
        </span>
      </div>

      <div className="mt-4">
        <AgentIntroCard
          siteUrl={siteUrl}
          clientName={clientName}
          cmsType={cmsType}
          connectionStatus={connectionStatus}
          agentTitle="AI Website Audit"
          agentDescription="Reviews the site's content, images, blog strategy, speed, and search visibility, then gives prioritized recommendations."
          checks={AI_AUDIT_CHECKS}
        />
      </div>

      {isWaiting || isFailed ? (
        <div className="mt-6">
          <AuditProgressAnimation status={isFailed ? "failed" : (auditRun.status as "pending" | "running")} />
        </div>
      ) : (
        <>
          <div className="mt-6 flex items-center gap-6 rounded-lg border border-neutral-200 p-6 dark:border-neutral-800">
            <div>
              <div className={`text-4xl font-semibold ${scoreColor(auditRun.score)}`}>
                {auditRun.score ?? "—"}
              </div>
              <div className="mt-1 text-xs text-neutral-500">Score / 100</div>
            </div>
            <div className="text-sm text-neutral-500">
              <div>Started: {formatDate(auditRun.started_at)}</div>
              <div>
                Completed:{" "}
                {auditRun.completed_at ? formatDate(auditRun.completed_at) : "—"}
              </div>
            </div>
          </div>

          {report && <AiAuditReport report={report} />}

          <h2 className="mt-8 text-sm font-semibold text-neutral-900 dark:text-neutral-100">Issues</h2>
          <IssuesTable issues={issues} />

          <h2 className="mt-8 text-sm font-semibold text-neutral-900 dark:text-neutral-100">
            Suggested Competitors
          </h2>
          <CompetitorList auditRunId={auditRun.id} initialGaps={competitorGaps} />

          <h2 className="mt-8 text-sm font-semibold text-neutral-900 dark:text-neutral-100">Reddit</h2>
          <RedditResult reddit={auditRun.reddit_json} />
        </>
      )}
    </div>
  );
}

function AiAuditReport({ report }: { report: AuditReport }) {
  const sections = [
    { title: "Text & Content", data: report.text_content },
    { title: "Images", data: report.images },
    { title: "Blog Strategy", data: report.blog_strategy },
    { title: "Speed", data: report.speed },
    { title: "Search Visibility", data: report.search_visibility },
  ];

  return (
    <div className="mt-8">
      <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="text-base font-semibold text-neutral-900 dark:text-neutral-100">
              AI Audit Report
            </h2>
            <p className="mt-1 text-sm text-neutral-500">
              Website improvement report for text, images, blogs, SEO, and speed.
            </p>
          </div>
          <span className="rounded-full bg-neutral-900 px-3 py-1 text-xs font-medium text-white dark:bg-neutral-100 dark:text-neutral-950">
            {report.summary?.overall_status ?? "reviewed"}
          </span>
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-3">
          <Metric label="Pages checked" value={report.summary?.pages_checked ?? "—"} />
          <Metric label="Avg words/page" value={report.summary?.average_words_per_page ?? "—"} />
          <Metric
            label="Avg mobile speed"
            value={
              report.summary?.average_mobile_speed !== null &&
              report.summary?.average_mobile_speed !== undefined
                ? `${report.summary.average_mobile_speed}/100`
                : "—"
            }
          />
        </div>

        <div className="mt-6">
          <h3 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
            Priority Actions
          </h3>
          <ul className="mt-3 space-y-2 text-sm text-neutral-700 dark:text-neutral-300">
            {(report.priority_actions ?? []).map((action, index) => (
              <li
                key={`${action}-${index}`}
                className="rounded-md border border-neutral-200 bg-white px-3 py-2 dark:border-neutral-800 dark:bg-black"
              >
                {action}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        {sections.map((section) => (
          <ReportSection key={section.title} title={section.title} section={section.data} />
        ))}
      </div>

      {!!report.page_recommendations?.length && (
        <div className="mt-4 rounded-lg border border-neutral-200 p-5 dark:border-neutral-800 dark:bg-[#181818]">
          <h3 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
            Page-Level Improvements
          </h3>
          <div className="mt-3 space-y-3">
            {report.page_recommendations.map((page, pageIndex) => (
              <div
                key={`${page.url}-${pageIndex}`}
                className="rounded-md border border-neutral-200 bg-neutral-50 p-4 text-sm dark:border-neutral-800 dark:bg-black"
              >
                <div className="truncate font-medium text-neutral-900 dark:text-neutral-100">
                  {page.url}
                </div>
                <div className="mt-1 text-xs text-neutral-500">
                  {page.word_count ?? 0} words · {page.images_missing_alt ?? 0} image(s) missing alt
                </div>
                <ul className="mt-2 list-disc space-y-1 pl-5 text-neutral-700 dark:text-neutral-300">
                  {(page.suggestions ?? []).map((suggestion, suggestionIndex) => (
                    <li key={`${suggestion}-${suggestionIndex}`}>{suggestion}</li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-md border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-black">
      <div className="text-xs text-neutral-500">{label}</div>
      <div className="mt-1 text-xl font-semibold text-neutral-900 dark:text-neutral-100">{value}</div>
    </div>
  );
}

function ReportSection({ title, section }: { title: string; section?: AuditReportSection }) {
  if (!section) return null;

  const bullets = section.recommended_topics ?? section.recommendations ?? [];

  return (
    <div className="rounded-lg border border-neutral-200 p-5 dark:border-neutral-800 dark:bg-[#181818]">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">{title}</h3>
        {section.status && (
          <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-xs text-neutral-700 dark:bg-neutral-900 dark:text-neutral-300">
            {section.status}
          </span>
        )}
      </div>
      {!!section.findings?.length && (
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-neutral-600 dark:text-neutral-400">
          {section.findings.map((finding, findingIndex) => (
            <li key={`${finding}-${findingIndex}`}>{finding}</li>
          ))}
        </ul>
      )}
      {!!bullets.length && (
        <div className="mt-4 space-y-2">
          {bullets.map((item, itemIndex) => (
            <div
              key={`${item}-${itemIndex}`}
              className="rounded-md bg-neutral-50 px-3 py-2 text-sm text-neutral-700 dark:bg-black dark:text-neutral-300"
            >
              {item}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
