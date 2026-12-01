"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import { useEffect, useRef, useState } from "react";
import AgentIntroCard from "@/components/AgentIntroCard";
import AuditProgressAnimation from "@/components/AuditProgressAnimation";

const GOOGLE_AUDIT_CHECKS = [
  "Indexing status & site: search visibility",
  "Sitemap discovery & validity",
  "robots.txt rules",
  "Canonical tags per page",
  "noindex directives",
  "Title & meta description length",
];

interface Issue {
  type: string;
  severity: "high" | "medium" | "low";
  detail: string;
  page: string | null;
}

interface RobotsInfo {
  found: boolean;
  url?: string;
  disallow_all?: boolean;
  sitemap_urls?: string[];
}

interface SitemapInfo {
  found: boolean;
  url: string | null;
  is_sitemap_index: boolean;
  url_count: number;
}

interface IndexingInfo {
  configured: boolean;
  estimated_indexed_pages: number | null;
  sample_urls: string[];
  note: string;
}

interface PageReport {
  url: string;
  title: string | null;
  title_length: number;
  meta_description: string | null;
  meta_description_length: number;
  canonical_url: string | null;
  is_self_canonical: boolean;
  has_noindex: boolean;
}

interface GoogleAuditItem {
  id: number;
  website_id?: number;
  status: string;
  score: number | null;
  issues_json?: Issue[] | null;
  robots_json?: RobotsInfo | null;
  sitemap_json?: SitemapInfo | null;
  indexing_json?: IndexingInfo | null;
  pages_json?: PageReport[] | null;
  started_at: string;
  completed_at: string | null;
}

const SEVERITY_STYLES: Record<string, string> = {
  high: "bg-red-100 text-red-700",
  medium: "bg-amber-100 text-amber-700",
  low: "bg-neutral-100 text-neutral-600",
};

const SEVERITY_ORDER: Record<string, number> = { high: 3, medium: 2, low: 1 };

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

export default function GoogleAuditWorkspace({
  websiteId,
  siteUrl,
  clientName,
  cmsType,
  connectionStatus,
  initialAudits,
}: {
  websiteId: number;
  siteUrl: string;
  clientName: string;
  cmsType: string;
  connectionStatus: string;
  initialAudits: GoogleAuditItem[];
}) {
  const [audits, setAudits] = useState<GoogleAuditItem[]>(initialAudits);
  const [selectedId, setSelectedId] = useState<number | null>(initialAudits[0]?.id ?? null);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const selected = audits.find((a) => a.id === selectedId) ?? null;

  useEffect(() => {
    // Resume polling on load if the most recent audit is still in flight.
    const inFlight = initialAudits.find((a) => a.status === "pending" || a.status === "running");
    if (inFlight) {
      pollAudit(inFlight.id);
    }
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function pollAudit(id: number) {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      const res = await fetchAgentApi(`/api/google-audits/${id}`);
      if (!res.ok) return;
      const data = (await res.json()) as GoogleAuditItem;
      setAudits((prev) => {
        const exists = prev.some((a) => a.id === data.id);
        return exists ? prev.map((a) => (a.id === data.id ? data : a)) : [data, ...prev];
      });
      if (data.status === "complete" || data.status === "failed") {
        if (pollRef.current) clearInterval(pollRef.current);
      }
    }, 2000);
  }

  async function handleStart() {
    setStarting(true);
    setError(null);
    try {
      const res = await fetchAgentApi(`/api/websites/${websiteId}/google-audit`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : "Failed to start audit");
      }
      setAudits((prev) => [data, ...prev]);
      setSelectedId(data.id);
      pollAudit(data.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setStarting(false);
    }
  }

  const sortedIssues = [...(selected?.issues_json ?? [])].sort(
    (a, b) => (SEVERITY_ORDER[b.severity] ?? 0) - (SEVERITY_ORDER[a.severity] ?? 0)
  );

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[280px_1fr]">
      <div className="flex flex-col gap-4">
        <AgentIntroCard
          siteUrl={siteUrl}
          clientName={clientName}
          cmsType={cmsType}
          connectionStatus={connectionStatus}
          agentTitle="Google Search & Indexing Audit"
          agentDescription="Checks how well Google can find, crawl, and index this site - then gives a prioritized list of fixes."
          checks={GOOGLE_AUDIT_CHECKS}
        />

        <div className="rounded-lg border border-neutral-200 p-5">
          <button
            onClick={handleStart}
            disabled={starting}
            className="w-full rounded-md bg-neutral-900 px-3 py-2 text-sm font-medium text-white hover:bg-neutral-700 disabled:opacity-50"
          >
            {starting ? "Starting…" : "Start Google Audit"}
          </button>
          {error && <p className="mt-2 text-xs text-red-500">{error}</p>}
        </div>

        <div className="rounded-lg border border-neutral-200 p-5">
          <h2 className="text-sm font-semibold text-neutral-900">History</h2>
          <div className="mt-3 flex flex-col gap-1">
            {audits.map((a) => (
              <button
                key={a.id}
                onClick={() => setSelectedId(a.id)}
                className={`rounded-md px-3 py-2 text-left text-xs ${
                  a.id === selectedId
                    ? "bg-neutral-900 text-white"
                    : "text-neutral-700 hover:bg-neutral-100"
                }`}
              >
                <div className="font-medium">
                  {a.status}
                  {a.score !== null ? ` · ${a.score}` : ""}
                </div>
                <div className={a.id === selectedId ? "text-neutral-300" : "text-neutral-400"}>
                  {formatDate(a.started_at)}
                </div>
              </button>
            ))}
            {audits.length === 0 && (
              <p className="px-3 py-4 text-center text-xs text-neutral-400">No audits yet.</p>
            )}
          </div>
        </div>
      </div>

      <div>
        {!selected ? (
          <div className="rounded-lg border border-neutral-200 p-8 text-center text-sm text-neutral-400">
            Start a Google audit to see results here.
          </div>
        ) : selected.status === "pending" || selected.status === "running" ? (
          <AuditProgressAnimation status={selected.status} />
        ) : selected.status === "failed" ? (
          <AuditProgressAnimation status="failed" />
        ) : (
          <div className="flex flex-col gap-6">
            <div className="rounded-lg border border-neutral-200 p-6">
              <div className="flex flex-wrap items-center gap-6">
                <div>
                  <div className={`text-4xl font-semibold ${scoreColor(selected.score)}`}>
                    {selected.score ?? "—"}
                  </div>
                  <div className="mt-1 text-xs text-neutral-500">Score / 100</div>
                </div>
                <div className="grid flex-1 grid-cols-1 gap-3 text-xs sm:grid-cols-3">
                  <SummaryCard
                    label="Sitemap"
                    value={
                      selected.sitemap_json?.found
                        ? `Found (${selected.sitemap_json.url_count} URLs)`
                        : "Not found"
                    }
                  />
                  <SummaryCard
                    label="robots.txt"
                    value={
                      selected.robots_json?.found
                        ? selected.robots_json.disallow_all
                          ? "Blocks all crawling"
                          : "Found"
                        : "Not found"
                    }
                  />
                  <SummaryCard
                    label="Indexed pages (est.)"
                    value={
                      selected.indexing_json?.configured
                        ? selected.indexing_json.estimated_indexed_pages ?? "—"
                        : "Not configured"
                    }
                  />
                </div>
              </div>
            </div>

            <div>
              <h2 className="text-sm font-semibold text-neutral-900">Prioritized Issues</h2>
              <div className="mt-3 overflow-x-auto rounded-lg border border-neutral-200">
                <table className="min-w-full divide-y divide-neutral-200 text-sm">
                  <thead className="bg-neutral-50">
                    <tr>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">Severity</th>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">Issue</th>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">
                        Recommendation
                      </th>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">Page</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-100 bg-white">
                    {sortedIssues.map((issue, i) => (
                      <tr key={i}>
                        <td className="px-4 py-3">
                          <span
                            className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                              SEVERITY_STYLES[issue.severity] ?? SEVERITY_STYLES.low
                            }`}
                          >
                            {issue.severity}
                          </span>
                        </td>
                        <td className="px-4 py-3 font-medium text-neutral-900">{issue.type}</td>
                        <td className="px-4 py-3 text-neutral-600">{issue.detail}</td>
                        <td className="max-w-xs truncate px-4 py-3 text-neutral-400">
                          {issue.page ?? "—"}
                        </td>
                      </tr>
                    ))}
                    {sortedIssues.length === 0 && (
                      <tr>
                        <td colSpan={4} className="px-4 py-8 text-center text-neutral-400">
                          No issues found.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            <div>
              <h2 className="text-sm font-semibold text-neutral-900">Pages Checked</h2>
              <div className="mt-3 overflow-x-auto rounded-lg border border-neutral-200">
                <table className="min-w-full divide-y divide-neutral-200 text-sm">
                  <thead className="bg-neutral-50">
                    <tr>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">Page</th>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">Title</th>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">
                        Meta Description
                      </th>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">Canonical</th>
                      <th className="px-4 py-3 text-left font-medium text-neutral-500">Noindex</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-neutral-100 bg-white">
                    {(selected.pages_json ?? []).map((page, index) => (
                      <tr key={`${page.url || "page"}-${index}`}>
                        <td className="max-w-xs truncate px-4 py-3 font-medium text-neutral-900">
                          {page.url}
                        </td>
                        <td className="px-4 py-3 text-neutral-600">
                          {page.title_length ? `${page.title_length} chars` : "missing"}
                        </td>
                        <td className="px-4 py-3 text-neutral-600">
                          {page.meta_description_length
                            ? `${page.meta_description_length} chars`
                            : "missing"}
                        </td>
                        <td className="px-4 py-3 text-neutral-600">
                          {page.canonical_url
                            ? page.is_self_canonical
                              ? "Self"
                              : "Other URL"
                            : "Missing"}
                        </td>
                        <td className="px-4 py-3">
                          {page.has_noindex ? (
                            <span className="rounded-full bg-red-100 px-2 py-0.5 text-xs text-red-700">
                              noindex
                            </span>
                          ) : (
                            <span className="text-neutral-400">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                    {(!selected.pages_json || selected.pages_json.length === 0) && (
                      <tr>
                        <td colSpan={5} className="px-4 py-8 text-center text-neutral-400">
                          No pages checked.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function SummaryCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-md border border-neutral-200 bg-neutral-50 p-3">
      <div className="text-neutral-500">{label}</div>
      <div className="mt-1 font-medium text-neutral-900">{value}</div>
    </div>
  );
}
