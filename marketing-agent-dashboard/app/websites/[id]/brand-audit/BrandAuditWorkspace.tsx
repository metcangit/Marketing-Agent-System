"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import { useEffect, useRef, useState } from "react";
import AgentIntroCard from "@/components/AgentIntroCard";
import AuditProgressAnimation from "@/components/AuditProgressAnimation";

const BRAND_AUDIT_CHECKS = [
  "Website topics, services, products, and keyword extraction",
  "Searches for the strongest service and keyword phrases",
  "Top competing websites across repeated search results",
  "Competitor scoring by overlap, visibility, audience, and relevance",
  "Content and brand positioning gaps",
];

interface Issue {
  type: string;
  severity: "high" | "medium" | "low";
  detail: string;
  page: string | null;
}

interface SearchResult {
  query: string;
  rank: number;
  title: string;
  url: string;
  domain: string;
  source?: string;
}

interface Competitor {
  domain: string;
  score: number;
  keyword_overlap: string[];
  service_overlap: string[];
  target_audience_fit: number;
  brand_relevance: number;
  visibility: {
    queries_seen: number;
    best_rank: number;
    appearances: number;
  };
  results: SearchResult[];
}

interface ContentAnalysis {
  title?: string;
  meta_description?: string;
  headings?: string[];
  keywords?: string[];
  services?: string[];
  topics?: string[];
  word_count?: number;
}

interface CompetitorComparison {
  domain: string;
  you_are_ahead_on: string[];
  they_are_ahead_on: string[];
  shared_focus: string[];
}

interface Comparison {
  your_unique_strengths?: string[];
  competitor_focus_areas?: string[];
  per_competitor?: CompetitorComparison[];
}

interface BrandAuditData {
  kind?: string;
  source?: string;
  queries?: string[];
  content_analysis?: ContentAnalysis;
  comparison?: Comparison;
}

interface BrandAuditItem {
  id: number;
  website_id?: number;
  status: string;
  score: number | null;
  issues_json?: Issue[] | null;
  indexing_json?: BrandAuditData | null;
  pages_json?: Competitor[] | null;
  started_at: string;
  completed_at: string | null;
}

const DATE_FORMATTER = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "short",
  timeStyle: "medium",
  timeZone: "Asia/Kolkata",
});

function formatDate(value: string) {
  return DATE_FORMATTER.format(new Date(value));
}

function scoreColor(score: number | null) {
  if (score === null) return "text-neutral-400";
  if (score >= 80) return "text-emerald-600";
  if (score >= 50) return "text-amber-600";
  return "text-red-600";
}

export default function BrandAuditWorkspace({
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
  initialAudits: BrandAuditItem[];
}) {
  const [audits, setAudits] = useState<BrandAuditItem[]>(initialAudits);
  const [selectedId, setSelectedId] = useState<number | null>(initialAudits[0]?.id ?? null);
  const [keywords, setKeywords] = useState("");
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const selected = audits.find((audit) => audit.id === selectedId) ?? null;

  useEffect(() => {
    const inFlight = initialAudits.find(
      (audit) => audit.status === "pending" || audit.status === "running"
    );
    if (inFlight) pollAudit(inFlight.id);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function pollAudit(id: number) {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      const res = await fetchAgentApi(`/api/brand-competitor-audits/${id}`);
      if (!res.ok) return;
      const data = (await res.json()) as BrandAuditItem;
      setAudits((prev) => {
        const exists = prev.some((audit) => audit.id === data.id);
        return exists ? prev.map((audit) => (audit.id === data.id ? data : audit)) : [data, ...prev];
      });
      if (data.status === "complete" || data.status === "failed") {
        if (pollRef.current) clearInterval(pollRef.current);
      }
    }, 2500);
  }

  async function startAudit() {
    setStarting(true);
    setError(null);
    try {
      const targetKeywords = keywords
        .split(",")
        .map((keyword) => keyword.trim())
        .filter(Boolean);
      const res = await fetchAgentApi(`/api/websites/${websiteId}/brand-competitor-audit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ target_keywords: targetKeywords }),
      });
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

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[340px_1fr]">
      <div className="flex flex-col gap-4">
        <AgentIntroCard
          siteUrl={siteUrl}
          clientName={clientName}
          cmsType={cmsType}
          connectionStatus={connectionStatus}
          agentTitle="Content & Brand Audit"
          agentDescription="Extracts positioning from the site, searches the web, and scores recurring competitors."
          checks={BRAND_AUDIT_CHECKS}
        />

        <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-5 dark:border-neutral-800 dark:bg-[#181818]">
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
            Start Analysis
          </h2>
          <label className="mt-4 flex flex-col gap-1 text-xs font-medium text-neutral-500 dark:text-neutral-400">
            Seed keywords
            <input
              value={keywords}
              onChange={(event) => setKeywords(event.target.value)}
              placeholder="gym software, fitness CRM"
              className="rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
            />
          </label>
          <button
            type="button"
            onClick={startAudit}
            disabled={starting}
            className="mt-4 w-full rounded-md bg-neutral-900 px-3 py-2 text-sm font-medium text-white hover:bg-neutral-700 disabled:opacity-50 dark:bg-neutral-100 dark:text-neutral-950"
          >
            {starting ? "Starting..." : "Search Web & Score Competitors"}
          </button>
          {error && <p className="mt-2 text-xs text-red-500">{error}</p>}
        </div>

        <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-5 dark:border-neutral-800 dark:bg-[#181818]">
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">History</h2>
          <div className="mt-3 flex flex-col gap-1">
            {audits.map((audit) => (
              <button
                key={audit.id}
                onClick={() => setSelectedId(audit.id)}
                className={`rounded-md px-3 py-2 text-left text-xs ${
                  audit.id === selectedId
                    ? "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-950"
                    : "text-neutral-700 hover:bg-neutral-100 dark:text-neutral-300 dark:hover:bg-neutral-900"
                }`}
              >
                <div className="font-medium">
                  {audit.status}
                  {audit.score !== null ? ` · ${audit.score}` : ""}
                </div>
                <div className={audit.id === selectedId ? "text-neutral-300 dark:text-neutral-600" : "text-neutral-400"}>
                  {formatDate(audit.started_at)}
                </div>
              </button>
            ))}
            {audits.length === 0 && (
              <p className="px-3 py-4 text-center text-xs text-neutral-400">No analyses yet.</p>
            )}
          </div>
        </div>
      </div>

      <div>
        {!selected ? (
          <div className="rounded-lg border border-dashed border-neutral-300 p-8 text-sm text-neutral-400 dark:border-neutral-800">
            Start a content and brand audit to discover competing sites from web search.
          </div>
        ) : selected.status === "pending" || selected.status === "running" ? (
          <AuditProgressAnimation status={selected.status} />
        ) : selected.status === "failed" ? (
          <AuditProgressAnimation status="failed" />
        ) : (
          <BrandAuditReport audit={selected} />
        )}
      </div>
    </div>
  );
}

function BrandAuditReport({ audit }: { audit: BrandAuditItem }) {
  const content = audit.indexing_json?.content_analysis;
  const queries = audit.indexing_json?.queries ?? [];
  const competitors = audit.pages_json ?? [];
  const issues = audit.issues_json ?? [];
  const source = audit.indexing_json?.source ?? "Search";
  const comparison = audit.indexing_json?.comparison;
  const perCompetitorComparison = comparison?.per_competitor ?? [];

  return (
    <div className="flex flex-col gap-6">
      <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
        <div className="flex flex-wrap items-center gap-6">
          <div>
            <div className={`text-4xl font-semibold ${scoreColor(audit.score)}`}>
              {audit.score ?? "-"}
            </div>
            <div className="mt-1 text-xs text-neutral-500">Score / 100</div>
          </div>
          <Metric label="Competitors" value={competitors.length} />
          <Metric label="Keywords" value={content?.keywords?.length ?? 0} />
          <Metric label="Search queries" value={queries.length} />
        </div>
        <p className="mt-4 text-sm text-neutral-500">
          {source} · Completed {audit.completed_at ? formatDate(audit.completed_at) : formatDate(audit.started_at)}
        </p>
      </div>

      <Section title="Website Content Analysis">
        <div className="grid gap-3 md:grid-cols-2">
          <ContentBlock label="Main services/products" values={content?.services ?? []} />
          <ContentBlock label="Keywords" values={content?.keywords ?? []} />
          <ContentBlock label="Topics" values={content?.topics ?? []} />
          <div className="rounded-md bg-white p-3 dark:bg-black">
            <div className="text-xs font-medium text-neutral-500">Homepage title</div>
            <p className="mt-1 text-sm text-neutral-800 dark:text-neutral-200">
              {content?.title || "No title found"}
            </p>
            <div className="mt-3 text-xs font-medium text-neutral-500">Meta description</div>
            <p className="mt-1 text-sm text-neutral-600 dark:text-neutral-400">
              {content?.meta_description || "No meta description found"}
            </p>
          </div>
        </div>
      </Section>

      {comparison && (
        <Section title="Where You Stand vs. Competitors">
          <p className="mb-3 text-xs text-neutral-500">
            Based on your site's topics vs. the terms competitors rank for in search results — a directional
            read, not a full content audit.
          </p>
          <div className="grid gap-3 md:grid-cols-2">
            <ContentBlock
              label="Topics you own that competitors don't emphasize"
              values={comparison.your_unique_strengths ?? []}
            />
            <ContentBlock
              label="What competitors are focused on right now"
              values={comparison.competitor_focus_areas ?? []}
            />
          </div>

          {perCompetitorComparison.length > 0 && (
            <div className="mt-4 flex flex-col gap-3">
              {perCompetitorComparison.map((item) => (
                <div key={item.domain} className="rounded-md bg-white p-4 dark:bg-black">
                  <h3 className="font-medium text-neutral-900 dark:text-neutral-100">{item.domain}</h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-3">
                    <div>
                      <div className="text-xs font-medium text-emerald-600 dark:text-emerald-400">
                        You're ahead on
                      </div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {item.you_are_ahead_on.length === 0 ? (
                          <span className="text-xs text-neutral-400">Nothing distinct found</span>
                        ) : (
                          item.you_are_ahead_on.map((term) => (
                            <span
                              key={term}
                              className="rounded-md bg-emerald-50 px-2 py-1 text-xs text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300"
                            >
                              {term}
                            </span>
                          ))
                        )}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs font-medium text-amber-600 dark:text-amber-400">
                        They're ahead on
                      </div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {item.they_are_ahead_on.length === 0 ? (
                          <span className="text-xs text-neutral-400">Nothing distinct found</span>
                        ) : (
                          item.they_are_ahead_on.map((term) => (
                            <span
                              key={term}
                              className="rounded-md bg-amber-50 px-2 py-1 text-xs text-amber-700 dark:bg-amber-900/30 dark:text-amber-300"
                            >
                              {term}
                            </span>
                          ))
                        )}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs font-medium text-neutral-500">Shared focus</div>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {item.shared_focus.length === 0 ? (
                          <span className="text-xs text-neutral-400">None</span>
                        ) : (
                          item.shared_focus.map((term) => (
                            <span
                              key={term}
                              className="rounded-md bg-neutral-100 px-2 py-1 text-xs text-neutral-700 dark:bg-[#181818] dark:text-neutral-300"
                            >
                              {term}
                            </span>
                          ))
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Section>
      )}

      <Section title="Search Queries">
        <div className="flex flex-wrap gap-2">
          {queries.map((query) => (
            <span key={query} className="rounded-md bg-white px-3 py-2 text-xs text-neutral-700 dark:bg-black dark:text-neutral-300">
              {query}
            </span>
          ))}
          {queries.length === 0 && <p className="text-sm text-neutral-400">No search queries were generated.</p>}
        </div>
      </Section>

      <Section title="Top 5-10 Competitor Websites">
        {competitors.length === 0 ? (
          <p className="text-sm text-neutral-400">
            No competitor websites were returned by web search yet.
          </p>
        ) : (
          competitors.map((competitor) => (
            <div key={competitor.domain} className="rounded-md bg-white p-4 dark:bg-black">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h3 className="font-medium text-neutral-900 dark:text-neutral-100">
                    {competitor.domain}
                  </h3>
                  <p className="mt-1 text-xs text-neutral-500">
                    Seen in {competitor.visibility.queries_seen} searches · best rank #{competitor.visibility.best_rank} · {competitor.visibility.appearances} appearances
                  </p>
                </div>
                <div className={`text-2xl font-semibold ${scoreColor(competitor.score)}`}>
                  {competitor.score}
                </div>
              </div>
              <div className="mt-3 grid gap-2 text-xs sm:grid-cols-3">
                <ScorePill label="Keyword overlap" value={competitor.keyword_overlap.length} />
                <ScorePill label="Service overlap" value={competitor.service_overlap.length} />
                <ScorePill label="Audience fit" value={competitor.target_audience_fit} />
              </div>
              <div className="mt-3 flex flex-col gap-2">
                {competitor.results.map((result) => (
                  <a
                    key={`${result.query}-${result.rank}-${result.url}`}
                    href={result.url}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-md border border-neutral-200 px-3 py-2 text-xs text-neutral-600 hover:bg-neutral-50 dark:border-neutral-800 dark:text-neutral-400 dark:hover:bg-neutral-950"
                  >
                    #{result.rank} for "{result.query}" · {result.title || result.url}
                  </a>
                ))}
              </div>
            </div>
          ))
        )}
      </Section>

      {issues.length > 0 && (
        <Section title="Analysis Notes">
          {issues.map((issue, index) => (
            <div key={`${issue.type}-${index}`} className="rounded-md bg-white px-3 py-2 text-sm text-neutral-700 dark:bg-black dark:text-neutral-300">
              <span className="font-medium">{issue.severity}</span> · {issue.detail}
            </div>
          ))}
        </Section>
      )}
    </div>
  );
}

function ContentBlock({ label, values }: { label: string; values: string[] }) {
  return (
    <div className="rounded-md bg-white p-3 dark:bg-black">
      <div className="text-xs font-medium text-neutral-500">{label}</div>
      <div className="mt-2 flex flex-wrap gap-2">
        {values.map((value) => (
          <span key={value} className="rounded-md bg-neutral-100 px-2 py-1 text-xs text-neutral-700 dark:bg-[#181818] dark:text-neutral-300">
            {value}
          </span>
        ))}
        {values.length === 0 && <span className="text-sm text-neutral-400">None found</span>}
      </div>
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="min-w-32 rounded-md border border-neutral-200 bg-white p-3 text-xs dark:border-neutral-800 dark:bg-black">
      <div className="text-lg font-semibold text-neutral-900 dark:text-neutral-100">{value}</div>
      <div className="text-neutral-500">{label}</div>
    </div>
  );
}

function ScorePill({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-md bg-neutral-100 px-3 py-2 dark:bg-[#181818]">
      <div className="font-medium text-neutral-900 dark:text-neutral-100">{value}</div>
      <div className="text-neutral-500">{label}</div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-neutral-200 bg-neutral-50 p-5 dark:border-neutral-800 dark:bg-[#181818]">
      <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">{title}</h2>
      <div className="mt-3">{children}</div>
    </section>
  );
}
