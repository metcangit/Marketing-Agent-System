import Link from "next/link";
import SubscriptionExpiredDialog from "@/components/SubscriptionExpiredDialog";
import { apiGet } from "@/lib/backend";
import type { WebsiteDetail } from "@/lib/apiTypes";
import StartAuditButton from "./StartAuditButton";

export const dynamic = "force-dynamic";

const STATUS_STYLES: Record<string, string> = {
  connected: "bg-emerald-100 text-emerald-700",
  failed: "bg-red-100 text-red-700",
  disconnected: "bg-neutral-100 text-neutral-600",
};

export default async function WebsitesPage({
  searchParams,
}: {
  searchParams: Promise<{ subscription?: string | string[] }>;
}) {
  const { subscription } = await searchParams;
  const websites = await apiGet<WebsiteDetail[]>("/websites");

  return (
    <div>
      {subscription === "expired" && <SubscriptionExpiredDialog />}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-neutral-900">Websites</h1>
          <p className="mt-1 text-sm text-neutral-500">
            Connect a site, verify it, then run an audit.
          </p>
        </div>
        <Link
          href="/websites/new"
          className="rounded-md bg-neutral-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-700"
        >
          Add Website
        </Link>
      </div>

      <div className="mt-6 overflow-x-auto rounded-lg border border-neutral-200">
        <table className="min-w-full divide-y divide-neutral-200 text-sm">
          <thead className="bg-neutral-50">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">URL</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Client</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">CMS</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Connection</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Latest Audit</th>
              <th className="px-4 py-3 text-right font-medium text-neutral-500">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 bg-white">
            {websites.map((website) => {
              const latestRun = website.audit_runs[0];
              return (
                <tr key={website.id}>
                  <td className="px-4 py-3">
                    <Link
                      href={`/websites/${website.id}`}
                      className="font-medium text-neutral-900 hover:underline"
                    >
                      {website.url}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-neutral-600">{website.client.name}</td>
                  <td className="px-4 py-3 text-neutral-600">{website.cms_type}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                        STATUS_STYLES[website.connection_status] ?? STATUS_STYLES.disconnected
                      }`}
                    >
                      {website.connection_status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-neutral-600">
                    {latestRun ? (
                      <Link
                        href={`/websites/${website.id}/audits/${latestRun.id}`}
                        className="hover:underline"
                      >
                        {latestRun.status}
                        {latestRun.score !== null ? ` · ${latestRun.score}` : ""}
                      </Link>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <StartAuditButton websiteId={website.id} />
                      <Link
                        href={`/websites/${website.id}`}
                        className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100"
                      >
                        Manage
                      </Link>
                    </div>
                  </td>
                </tr>
              );
            })}
            {websites.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-neutral-400">
                  No websites yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
