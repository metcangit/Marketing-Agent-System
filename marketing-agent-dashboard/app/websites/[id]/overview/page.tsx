import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";

export const dynamic = "force-dynamic";

interface Issue {
  type: string;
  severity: "high" | "medium" | "low";
  detail: string;
  page: string | null;
}

interface PageRecommendation {
  url: string;
  word_count: number;
  images_missing_alt: number;
  suggestions: string[];
}

interface SectionReport {
  status?: string;
  findings?: string[];
}

interface AuditReport {
  summary?: {
    brand?: string | null;
    overall_status?: string;
    average_words_per_page?: number;
    average_mobile_speed?: number | null;
  };
  priority_actions?: string[];
  text_content?: SectionReport;
  images?: SectionReport;
  speed?: SectionReport;
  page_recommendations?: PageRecommendation[];
}

interface AuditIssuesJson {
  items?: Issue[];
  report?: AuditReport;
}

interface ContentAnalysis {
  brand_name?: string;
  title?: string;
  meta_description?: string;
  services?: string[];
  topics?: string[];
}

interface CompetitorComparison {
  domain: string;
  you_are_ahead_on: string[];
  they_are_ahead_on: string[];
}

interface Comparison {
  your_unique_strengths?: string[];
  competitor_focus_areas?: string[];
  per_competitor?: CompetitorComparison[];
}

interface BrandIndexingJson {
  content_analysis?: ContentAnalysis;
  comparison?: Comparison;
}

interface Competitor {
  domain: string;
  score: number;
  visibility: { queries_seen: number; best_rank: number; appearances: number };
}

const SECTION_LABELS: Record<string, string> = {
  text_content: "Content depth & metadata",
  images: "Image optimization",
  speed: "Mobile speed",
};

function scoreTone(score: number | null | undefined) {
  if (score === null || score === undefined) return "text-neutral-400 dark:text-neutral-600";
  if (score >= 80) return "text-emerald-600 dark:text-emerald-400";
  if (score >= 50) return "text-amber-600 dark:text-amber-400";
  return "text-red-600 dark:text-red-400";
}

function formatScore(score: number | null | undefined) {
  return score === null || score === undefined ? "—" : Math.round(score).toString();
}

function getHostname(url: string) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export default async function WebsiteOverviewPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const websiteId = Number(id);
  if (!Number.isInteger(websiteId)) {
    notFound();
  }

  const website = await prisma.website.findUnique({
    where: { id: websiteId },
    include: {
      client: true,
      audit_runs: { orderBy: { started_at: "desc" }, take: 1 },
      google_audits: { orderBy: { started_at: "desc" } },
    },
  });

  if (!website) {
    notFound();
  }

  const auditRun = website.audit_runs[0] ?? null;
  const auditJson = (auditRun?.issues_json as unknown as AuditIssuesJson | null) ?? null;
  const report = auditJson?.report ?? null;
  const highIssues = (auditJson?.items ?? []).filter((issue) => issue.severity === "high");

  const brandAudit =
    website.google_audits.find(
      (audit) => (audit.indexing_json as { kind?: string } | null)?.kind === "brand_competitor_analysis"
    ) ?? null;
  const brandJson = (brandAudit?.indexing_json as unknown as BrandIndexingJson | null) ?? null;
  const content = brandJson?.content_analysis ?? null;
  const comparison = brandJson?.comparison ?? null;
  const competitors = ((brandAudit?.pages_json as Competitor[] | null) ?? []).slice(0, 6);

  const scores = [auditRun?.score, brandAudit?.score].filter(
    (value): value is number => typeof value === "number"
  );
  const overallScore =
    scores.length > 0 ? Math.round(scores.reduce((sum, value) => sum + value, 0) / scores.length) : null;

  const strengths: string[] = [];
  if (comparison?.your_unique_strengths?.length) {
    strengths.push(
      `Owns topics competitors aren't focused on: ${comparison.your_unique_strengths.slice(0, 6).join(", ")}.`
    );
  }
  if (report) {
    for (const key of ["text_content", "images", "speed"] as const) {
      const section = report[key];
      if (section?.status === "good" && section.findings?.[0]) {
        strengths.push(`${SECTION_LABELS[key]}: ${section.findings[0]}`);
      }
    }
    if (report.summary?.overall_status === "healthy") {
      strengths.push("Overall full-site audit health is good — no urgent issues found.");
    }
  }

  const weaknesses: string[] = [...(report?.priority_actions ?? [])];
  if (report) {
    for (const key of ["text_content", "images", "speed"] as const) {
      const section = report[key];
      if (section?.status === "needs-work" && section.findings) {
        weaknesses.push(`${SECTION_LABELS[key]} needs work — ${section.findings.join(" ")}`);
      }
    }
  }

  const weakPages = (report?.page_recommendations ?? []).slice(0, 5);
  const hasBrandAudit = !!brandAudit;
  const hasFullAudit = !!auditRun;
  const websiteLabel = getHostname(website.url);

  return (
    <div className="scroll-smooth">
      <p className="text-sm text-neutral-500 dark:text-neutral-400">
        <Link href={`/websites/${website.id}`} className="hover:underline">
          ← Back to {websiteLabel}
        </Link>
      </p>

      <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-neutral-900 dark:text-neutral-100">
            Overview Dashboard
          </h1>
          <p className="mt-1 text-sm text-neutral-500 dark:text-neutral-400">
            {website.url} · {website.client.name}
          </p>
        </div>
        <div className="text-right">
          <div className={`text-3xl font-bold ${scoreTone(overallScore)}`}>{formatScore(overallScore)}</div>
          <div className="text-xs text-neutral-500 dark:text-neutral-400">Overall score</div>
        </div>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-[180px_1fr]">
        <nav className="hidden lg:block">
          <div className="sticky top-8 flex flex-col gap-1 text-sm">
            <a href="#summary" className="rounded-md px-3 py-1.5 text-neutral-600 hover:bg-neutral-100 dark:text-neutral-400 dark:hover:bg-neutral-900">
              Summary
            </a>
            <a href="#strengths" className="rounded-md px-3 py-1.5 text-neutral-600 hover:bg-neutral-100 dark:text-neutral-400 dark:hover:bg-neutral-900">
              Strengths
            </a>
            <a href="#improve" className="rounded-md px-3 py-1.5 text-neutral-600 hover:bg-neutral-100 dark:text-neutral-400 dark:hover:bg-neutral-900">
              Needs improvement
            </a>
            <a href="#competitors" className="rounded-md px-3 py-1.5 text-neutral-600 hover:bg-neutral-100 dark:text-neutral-400 dark:hover:bg-neutral-900">
              Competitors
            </a>
          </div>
        </nav>

        <div className="flex flex-col gap-8">
          <section id="summary" className="scroll-mt-8 rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
            <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
              What this website does
            </h2>
            {!hasBrandAudit ? (
              <p className="mt-3 text-sm text-neutral-500">
                Run a{" "}
                <Link href={`/websites/${website.id}/brand-audit`} className="underline">
                  Content &amp; Brand Audit
                </Link>{" "}
                to generate this summary.
              </p>
            ) : (
              <>
                <p className="mt-3 text-sm text-neutral-700 dark:text-neutral-300">
                  {content?.meta_description || content?.title || "No description found on the homepage."}
                </p>
                {!!content?.services?.length && (
                  <div className="mt-4">
                    <div className="text-xs font-medium text-neutral-500">Main services / products</div>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {content.services.map((service) => (
                        <span
                          key={service}
                          className="rounded-md bg-white px-2 py-1 text-xs text-neutral-700 dark:bg-black dark:text-neutral-300"
                        >
                          {service}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </section>

          <section id="strengths" className="scroll-mt-8 rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
            <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">Strong points</h2>
            {strengths.length === 0 ? (
              <p className="mt-3 text-sm text-neutral-500">
                Not enough audit data yet to call out strengths. Run an AI Audit and a Brand Audit first.
              </p>
            ) : (
              <ul className="mt-3 flex flex-col gap-2">
                {strengths.map((item, index) => (
                  <li
                    key={index}
                    className="flex items-start gap-2 rounded-md bg-white px-3 py-2 text-sm text-neutral-700 dark:bg-black dark:text-neutral-300"
                  >
                    <span className="mt-0.5 text-emerald-500">✓</span>
                    {item}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section id="improve" className="scroll-mt-8 rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
            <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
              Weak points &amp; what to improve
            </h2>
            {!hasFullAudit ? (
              <p className="mt-3 text-sm text-neutral-500">
                Run an{" "}
                <Link href={`/websites/${website.id}/ai-audit`} className="underline">
                  AI Audit
                </Link>{" "}
                to see what needs work.
              </p>
            ) : (
              <>
                {weaknesses.length === 0 ? (
                  <p className="mt-3 text-sm text-neutral-500">No priority issues found in the latest audit.</p>
                ) : (
                  <ul className="mt-3 flex flex-col gap-2">
                    {weaknesses.map((item, index) => (
                      <li
                        key={index}
                        className="flex items-start gap-2 rounded-md bg-white px-3 py-2 text-sm text-neutral-700 dark:bg-black dark:text-neutral-300"
                      >
                        <span className="mt-0.5 text-amber-500">!</span>
                        {item}
                      </li>
                    ))}
                  </ul>
                )}

                {highIssues.length > 0 && (
                  <div className="mt-4">
                    <div className="text-xs font-medium text-neutral-500">High-priority issues</div>
                    <ul className="mt-2 flex flex-col gap-1.5">
                      {highIssues.slice(0, 8).map((issue, index) => (
                        <li key={index} className="text-xs text-neutral-600 dark:text-neutral-400">
                          {issue.detail}
                          {issue.page ? (
                            <>
                              {" — "}
                              <a href={issue.page} target="_blank" rel="noreferrer" className="underline">
                                {issue.page}
                              </a>
                            </>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {weakPages.length > 0 && (
                  <div className="mt-4">
                    <div className="text-xs font-medium text-neutral-500">Where to focus — weakest pages</div>
                    <div className="mt-2 flex flex-col gap-2">
                      {weakPages.map((page) => (
                        <div key={page.url} className="rounded-md bg-white p-3 text-xs dark:bg-black">
                          <a href={page.url} target="_blank" rel="noreferrer" className="font-medium text-neutral-800 underline dark:text-neutral-200">
                            {page.url}
                          </a>
                          <div className="mt-1 text-neutral-500">
                            {page.word_count} words · {page.images_missing_alt} image(s) missing alt text
                          </div>
                          {page.suggestions.length > 0 && (
                            <ul className="mt-1 list-inside list-disc text-neutral-500">
                              {page.suggestions.slice(0, 3).map((suggestion, index) => (
                                <li key={index}>{suggestion}</li>
                              ))}
                            </ul>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </section>

          <section id="competitors" className="scroll-mt-8 rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
            <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
              What competitors are doing
            </h2>
            {!hasBrandAudit ? (
              <p className="mt-3 text-sm text-neutral-500">
                Run a{" "}
                <Link href={`/websites/${website.id}/brand-audit`} className="underline">
                  Content &amp; Brand Audit
                </Link>{" "}
                to discover and compare competitors.
              </p>
            ) : (
              <>
                {!!comparison?.competitor_focus_areas?.length && (
                  <p className="mt-3 text-sm text-neutral-700 dark:text-neutral-300">
                    Across the competitors found, they're currently focused on:{" "}
                    <span className="font-medium">{comparison.competitor_focus_areas.join(", ")}</span>.
                  </p>
                )}

                {competitors.length === 0 ? (
                  <p className="mt-3 text-sm text-neutral-500">No competitors were found by the last search.</p>
                ) : (
                  <div className="mt-4 flex flex-col gap-3">
                    {competitors.map((competitor) => {
                      const detail = comparison?.per_competitor?.find((item) => item.domain === competitor.domain);
                      return (
                        <div key={competitor.domain} className="rounded-md bg-white p-4 dark:bg-black">
                          <div className="flex items-start justify-between gap-3">
                            <div>
                              <h3 className="font-medium text-neutral-900 dark:text-neutral-100">
                                {competitor.domain}
                              </h3>
                              <p className="mt-1 text-xs text-neutral-500">
                                Best rank #{competitor.visibility.best_rank} · seen in{" "}
                                {competitor.visibility.queries_seen} searches
                              </p>
                            </div>
                            <div className={`text-xl font-semibold ${scoreTone(competitor.score)}`}>
                              {competitor.score}
                            </div>
                          </div>
                          <div className="mt-3 grid gap-3 sm:grid-cols-2">
                            <div>
                              <div className="text-xs font-medium text-amber-600 dark:text-amber-400">
                                Their strong points
                              </div>
                              <p className="mt-1 text-xs text-neutral-600 dark:text-neutral-400">
                                {detail?.they_are_ahead_on?.length
                                  ? detail.they_are_ahead_on.join(", ")
                                  : "No distinct advantage found."}
                              </p>
                            </div>
                            <div>
                              <div className="text-xs font-medium text-emerald-600 dark:text-emerald-400">
                                Their weak points (you're ahead)
                              </div>
                              <p className="mt-1 text-xs text-neutral-600 dark:text-neutral-400">
                                {detail?.you_are_ahead_on?.length
                                  ? detail.you_are_ahead_on.join(", ")
                                  : "No distinct gap found."}
                              </p>
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}

                <Link
                  href={`/websites/${website.id}/brand-audit`}
                  className="mt-4 inline-block text-xs font-medium text-neutral-700 hover:underline dark:text-neutral-300"
                >
                  View full brand & competitor audit →
                </Link>
              </>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
