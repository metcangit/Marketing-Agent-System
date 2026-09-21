import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import StartAuditButton from "../StartAuditButton";
import VerifyConnectionForm from "./VerifyConnectionForm";
import DeleteWebsiteButton from "./DeleteWebsiteButton";

export const dynamic = "force-dynamic";

const STATUS_STYLES: Record<string, string> = {
  connected: "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-300",
  failed: "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-300",
  disconnected: "bg-neutral-100 text-neutral-600 dark:bg-neutral-800 dark:text-neutral-400",
};

type BrandCompetitor = {
  domain: string;
  score: number;
};

type InstagramAccount = {
  username?: string;
  followers_count?: number;
  media_count?: number;
};

type InstagramSummary = {
  posts_checked?: number;
  flagged_comments?: number;
  messages_needing_reply?: number;
  average_likes_per_post?: number;
};

function scoreTone(score: number | null | undefined) {
  if (score === null || score === undefined) {
    return "text-neutral-400 dark:text-neutral-600";
  }
  if (score >= 80) return "text-emerald-600 dark:text-emerald-400";
  if (score >= 50) return "text-amber-600 dark:text-amber-400";
  return "text-red-600 dark:text-red-400";
}

function formatScore(score: number | null | undefined) {
  return score === null || score === undefined ? "—" : Math.round(score).toString();
}

function timeAgo(date: Date | null | undefined) {
  if (!date) return "Never run";
  const diffMs = Date.now() - date.getTime();
  const minutes = Math.round(diffMs / 60000);
  if (minutes < 1) return "Just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days}d ago`;
  return date.toLocaleDateString();
}

function PerformanceCard({
  title,
  score,
  status,
  lastRun,
  stats,
  href,
  actionLabel,
}: {
  title: string;
  score: number | null | undefined;
  status: string | null;
  lastRun: Date | null | undefined;
  stats: { label: string; value: string }[];
  href: string;
  actionLabel: string;
}) {
  return (
    <div className="flex flex-col justify-between rounded-lg border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-950">
      <div>
        <div className="flex items-start justify-between">
          <h3 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">{title}</h3>
          {status && (
            <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-[11px] font-medium capitalize text-neutral-600 dark:bg-neutral-900 dark:text-neutral-400">
              {status}
            </span>
          )}
        </div>
        <p className={`mt-2 text-3xl font-semibold ${scoreTone(score)}`}>{formatScore(score)}</p>
        <p className="text-xs text-neutral-400 dark:text-neutral-500">{timeAgo(lastRun)}</p>

        {stats.length > 0 && (
          <dl className="mt-4 grid grid-cols-2 gap-y-2 text-xs">
            {stats.map((stat) => (
              <div key={stat.label}>
                <dt className="text-neutral-400 dark:text-neutral-500">{stat.label}</dt>
                <dd className="font-medium text-neutral-800 dark:text-neutral-200">{stat.value}</dd>
              </div>
            ))}
          </dl>
        )}
      </div>

      <Link
        href={href}
        className="mt-4 inline-block text-xs font-medium text-neutral-700 hover:underline dark:text-neutral-300"
      >
        {actionLabel} →
      </Link>
    </div>
  );
}

export default async function WebsiteDetailPage({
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
      audit_runs: { orderBy: { started_at: "desc" } },
      google_audits: { orderBy: { started_at: "desc" } },
      instagram_audits: { orderBy: { started_at: "desc" } },
    },
  });

  if (!website) {
    notFound();
  }

  const latestAuditRun = website.audit_runs[0] ?? null;
  const googleAudits = website.google_audits.filter(
    (audit) => (audit.indexing_json as { kind?: string } | null)?.kind !== "brand_competitor_analysis"
  );
  const brandAudits = website.google_audits.filter(
    (audit) => (audit.indexing_json as { kind?: string } | null)?.kind === "brand_competitor_analysis"
  );
  const latestGoogleAudit = googleAudits[0] ?? null;
  const latestBrandAudit = brandAudits[0] ?? null;
  const latestInstagramAudit = website.instagram_audits[0] ?? null;

  const instagramAccount = (latestInstagramAudit?.report_json as { account?: InstagramAccount } | null)
    ?.account;
  const instagramSummary = (latestInstagramAudit?.report_json as { summary?: InstagramSummary } | null)
    ?.summary;
  const topCompetitor = ((latestBrandAudit?.pages_json as BrandCompetitor[] | null) ?? [])[0];
  const googleIssueCount = ((latestGoogleAudit?.issues_json as unknown[] | null) ?? []).length;

  const scores = [
    latestAuditRun?.score,
    latestGoogleAudit?.score,
    latestBrandAudit?.score,
    latestInstagramAudit?.score,
  ].filter((value): value is number => typeof value === "number");
  const overallScore =
    scores.length > 0 ? Math.round(scores.reduce((sum, value) => sum + value, 0) / scores.length) : null;

  return (
    <div>
      <p className="text-sm text-neutral-500 dark:text-neutral-400">
        <Link href="/websites" className="hover:underline">
          ← Back to websites
        </Link>
      </p>

      <div className="mt-2 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-neutral-900 dark:text-neutral-100">{website.url}</h1>
          <p className="mt-1 text-sm text-neutral-500 dark:text-neutral-400">
            {website.client.name} · {website.cms_type}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span
            className={`rounded-full px-2 py-0.5 text-xs font-medium ${
              STATUS_STYLES[website.connection_status] ?? STATUS_STYLES.disconnected
            }`}
          >
            {website.connection_status}
          </span>
          <Link
            href={`/websites/${website.id}/overview`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-300 dark:hover:bg-neutral-900"
          >
            Overview Dashboard
          </Link>
          <DeleteWebsiteButton websiteId={website.id} url={website.url} />
        </div>
      </div>

      {website.cms_type === "wordpress" ? (
        <div className="mt-6 rounded-lg border border-neutral-200 p-6 dark:border-neutral-800">
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">Connect via plugin</h2>
          <ol className="mt-2 list-inside list-decimal space-y-1 text-sm text-neutral-600 dark:text-neutral-400">
            <li>
              <a href="/plugin.zip" className="text-neutral-900 underline dark:text-neutral-100">
                Download the connector plugin
              </a>{" "}
              and install it under Plugins → Add New → Upload Plugin on this site.
            </li>
            <li>Activate it, then open Settings → Marketing Agent to copy the access token.</li>
            <li>Paste the token below and verify the connection.</li>
          </ol>
          <div className="mt-4">
            <VerifyConnectionForm websiteId={website.id} />
          </div>
        </div>
      ) : (
        <div className="mt-6 rounded-lg border border-dashed border-neutral-300 p-4 text-sm text-neutral-600 dark:border-neutral-700 dark:text-neutral-400">
          Simple website — audits, blog generation, and competitor analysis all work as usual, but there's
          no CMS connection, so generated blogs stay as drafts you copy in and publish yourself instead of
          being posted automatically.
        </div>
      )}

      <div className="mt-8 flex items-end justify-between">
        <div>
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">Overall performance</h2>
          <p className="text-xs text-neutral-500 dark:text-neutral-400">
            Average across full-site, SEO, brand/competitor, and Instagram audits
          </p>
        </div>
        <p className={`text-4xl font-bold ${scoreTone(overallScore)}`}>{formatScore(overallScore)}</p>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <PerformanceCard
          title="Full-Site Audit"
          score={latestAuditRun?.score}
          status={latestAuditRun?.status ?? null}
          lastRun={latestAuditRun?.started_at ?? null}
          stats={[
            { label: "Open issues", value: `${((latestAuditRun?.issues_json as unknown[] | null) ?? []).length}` },
            {
              label: "Competitor gaps",
              value: `${((latestAuditRun?.competitor_gaps_json as unknown[] | null) ?? []).length}`,
            },
          ]}
          href={
            latestAuditRun ? `/websites/${website.id}/audits/${latestAuditRun.id}` : `/websites/${website.id}`
          }
          actionLabel={latestAuditRun ? "View latest audit" : "Run a full-site audit"}
        />

        <PerformanceCard
          title="Google Search / SEO"
          score={latestGoogleAudit?.score}
          status={latestGoogleAudit?.status ?? null}
          lastRun={latestGoogleAudit?.started_at ?? null}
          stats={[
            { label: "Issues found", value: `${googleIssueCount}` },
            { label: "Pages checked", value: `${((latestGoogleAudit?.pages_json as unknown[] | null) ?? []).length}` },
          ]}
          href={`/websites/${website.id}/google-audit`}
          actionLabel={latestGoogleAudit ? "View SEO audit" : "Run a Google audit"}
        />

        <PerformanceCard
          title="Brand & Competitors"
          score={latestBrandAudit?.score}
          status={latestBrandAudit?.status ?? null}
          lastRun={latestBrandAudit?.started_at ?? null}
          stats={[
            {
              label: "Competitors found",
              value: `${((latestBrandAudit?.pages_json as BrandCompetitor[] | null) ?? []).length}`,
            },
            { label: "Top competitor", value: topCompetitor ? topCompetitor.domain : "—" },
          ]}
          href={`/websites/${website.id}/brand-audit`}
          actionLabel={latestBrandAudit ? "View brand & competitor audit" : "Run a brand audit"}
        />

        <PerformanceCard
          title="Instagram"
          score={latestInstagramAudit?.score}
          status={latestInstagramAudit?.status ?? null}
          lastRun={latestInstagramAudit?.started_at ?? null}
          stats={[
            { label: "Followers", value: instagramAccount?.followers_count?.toLocaleString() ?? "—" },
            { label: "Posts checked", value: `${instagramSummary?.posts_checked ?? 0}` },
            { label: "Avg. likes/post", value: `${instagramSummary?.average_likes_per_post ?? 0}` },
            { label: "Flagged comments", value: `${instagramSummary?.flagged_comments ?? 0}` },
          ]}
          href={`/websites/${website.id}/instagram-audit`}
          actionLabel={latestInstagramAudit ? "View Instagram audit" : "Run an Instagram audit"}
        />
      </div>

      <div className="mt-8 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">Full-site audit history</h2>
        <div className="flex items-center gap-2">
          <Link
            href={`/websites/${website.id}/blog`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-300 dark:hover:bg-neutral-900"
          >
            Write a Blog
          </Link>
          <Link
            href={`/websites/${website.id}/reddit`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-300 dark:hover:bg-neutral-900"
          >
            Reddit Opportunities
          </Link>
          <Link
            href={`/websites/${website.id}/google-audit`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-300 dark:hover:bg-neutral-900"
          >
            Google Search Audit
          </Link>
          <Link
            href={`/websites/${website.id}/brand-audit`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-300 dark:hover:bg-neutral-900"
          >
            Content & Brand Audit
          </Link>
          <Link
            href={`/websites/${website.id}/twitter`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-300 dark:hover:bg-neutral-900"
          >
            X (Twitter) Opportunities
          </Link>
          <StartAuditButton websiteId={website.id} />
        </div>
      </div>

      <div className="mt-3 overflow-x-auto rounded-lg border border-neutral-200 dark:border-neutral-800">
        <table className="min-w-full divide-y divide-neutral-200 text-sm dark:divide-neutral-800">
          <thead className="bg-neutral-50 dark:bg-neutral-900">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-neutral-500 dark:text-neutral-400">Status</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500 dark:text-neutral-400">Score</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500 dark:text-neutral-400">Started</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500 dark:text-neutral-400">Completed</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 bg-white dark:divide-neutral-900 dark:bg-neutral-950">
            {website.audit_runs.map((run) => (
              <tr key={run.id}>
                <td className="px-4 py-3">
                  <Link
                    href={`/websites/${website.id}/audits/${run.id}`}
                    className="font-medium text-neutral-900 hover:underline dark:text-neutral-100"
                  >
                    {run.status}
                  </Link>
                </td>
                <td className="px-4 py-3 text-neutral-600 dark:text-neutral-400">{run.score ?? "—"}</td>
                <td className="px-4 py-3 text-neutral-500 dark:text-neutral-500">
                  {run.started_at.toLocaleString()}
                </td>
                <td className="px-4 py-3 text-neutral-500 dark:text-neutral-500">
                  {run.completed_at ? run.completed_at.toLocaleString() : "—"}
                </td>
              </tr>
            ))}
            {website.audit_runs.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-neutral-400 dark:text-neutral-600">
                  No audits yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
