"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import AgentIntroCard from "@/components/AgentIntroCard";

const AI_AUDIT_CHECKS = [
  "Text, headings, metadata, and thin-content issues",
  "Image usage and missing alt text",
  "Blog/content improvement opportunities",
  "Broken internal and external links",
  "Mobile speed and Core Web Vitals",
  "Search visibility, competitors, and Reddit signals when configured",
];

interface AuditSummary {
  id: number;
  status: string;
  score: number | null;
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

export default function AiAuditWorkspace({
  websiteId,
  siteUrl,
  clientName,
  cmsType,
  connectionStatus,
  audits,
}: {
  websiteId: number;
  siteUrl: string;
  clientName: string;
  cmsType: string;
  connectionStatus: string;
  audits: AuditSummary[];
}) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function startAudit() {
    setPending(true);
    setError(null);
    try {
      const res = await fetchAgentApi(`/api/websites/${websiteId}/audit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail ?? "Failed to start AI audit");
      }
      router.push(`/websites/${websiteId}/audits/${data.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setPending(false);
    }
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[360px_1fr]">
      <div className="flex flex-col gap-4">
        <AgentIntroCard
          siteUrl={siteUrl}
          clientName={clientName}
          cmsType={cmsType}
          connectionStatus={connectionStatus}
          agentTitle="AI Website Audit"
          agentDescription="Runs the audit agent across the selected site and builds a practical improvement report."
          checks={AI_AUDIT_CHECKS}
        />

        <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-5 dark:border-neutral-800 dark:bg-[#181818]">
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
            Start AI Audit
          </h2>
          <p className="mt-1 text-xs text-neutral-500">
            The agent will inspect content, images, blogs, links, speed, and search signals.
          </p>
          <button
            type="button"
            onClick={startAudit}
            disabled={pending}
            className="mt-4 w-full rounded-md bg-neutral-900 px-3 py-2 text-sm font-medium text-white hover:bg-neutral-700 disabled:opacity-50 dark:bg-neutral-100 dark:text-neutral-950 dark:hover:bg-white"
          >
            {pending ? "Starting AI Audit..." : "Start AI Audit"}
          </button>
          {error && <p className="mt-2 text-xs text-red-500 dark:text-red-400">{error}</p>}
        </div>
      </div>

      <div className="rounded-lg border border-neutral-200 p-6 dark:border-neutral-800 dark:bg-[#181818]">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-xl font-semibold text-neutral-900 dark:text-neutral-100">
              AI Audit Overview
            </h1>
            <p className="mt-1 text-sm text-neutral-500">
              Review the site details, then start a fresh audit when ready.
            </p>
          </div>
          <Link
            href={`/websites/${websiteId}`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-800 dark:text-neutral-300 dark:hover:bg-neutral-900"
          >
            Manage Site
          </Link>
        </div>

        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <Detail label="Website" value={siteUrl} />
          <Detail label="Client" value={clientName} />
          <Detail label="CMS" value={cmsType} />
          <Detail label="Connection" value={connectionStatus} />
        </div>

        <div className="mt-8">
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
            Recent AI Audits
          </h2>
          <div className="mt-3 overflow-hidden rounded-lg border border-neutral-200 dark:border-neutral-800">
            {audits.length === 0 ? (
              <div className="p-6 text-center text-sm text-neutral-400">No AI audits yet.</div>
            ) : (
              <div className="divide-y divide-neutral-200 dark:divide-neutral-800">
                {audits.map((audit) => (
                  <Link
                    key={audit.id}
                    href={`/websites/${websiteId}/audits/${audit.id}`}
                    className="grid gap-2 bg-white px-4 py-3 text-sm hover:bg-neutral-50 dark:bg-black dark:hover:bg-neutral-950 sm:grid-cols-[1fr_auto_auto]"
                  >
                    <span className="font-medium text-neutral-900 dark:text-neutral-100">
                      Audit #{audit.id}
                    </span>
                    <span className="text-neutral-500">{audit.status}</span>
                    <span className="text-neutral-500">
                      {audit.score !== null ? `${audit.score}/100` : formatDate(audit.started_at)}
                    </span>
                  </Link>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-black">
      <div className="text-xs font-medium text-neutral-500">{label}</div>
      <div className="mt-1 break-words text-sm font-medium text-neutral-900 dark:text-neutral-100">
        {value}
      </div>
    </div>
  );
}
