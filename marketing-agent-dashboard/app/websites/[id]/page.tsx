import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import StartAuditButton from "../StartAuditButton";
import VerifyConnectionForm from "./VerifyConnectionForm";
import DeleteWebsiteButton from "./DeleteWebsiteButton";

export const dynamic = "force-dynamic";

const STATUS_STYLES: Record<string, string> = {
  connected: "bg-emerald-100 text-emerald-700",
  failed: "bg-red-100 text-red-700",
  disconnected: "bg-neutral-100 text-neutral-600",
};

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
    },
  });

  if (!website) {
    notFound();
  }

  return (
    <div>
      <p className="text-sm text-neutral-500">
        <Link href="/websites" className="hover:underline">
          ← Back to websites
        </Link>
      </p>

      <div className="mt-2 flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-neutral-900">{website.url}</h1>
          <p className="mt-1 text-sm text-neutral-500">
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
          <DeleteWebsiteButton websiteId={website.id} url={website.url} />
        </div>
      </div>

      {website.cms_type === "wordpress" && (
        <div className="mt-6 rounded-lg border border-neutral-200 p-6">
          <h2 className="text-sm font-semibold text-neutral-900">Connect via plugin</h2>
          <ol className="mt-2 list-inside list-decimal space-y-1 text-sm text-neutral-600">
            <li>
              <a href="/plugin.zip" className="text-neutral-900 underline">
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
      )}

      <div className="mt-6 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-neutral-900">Audit history</h2>
        <div className="flex items-center gap-2">
          <Link
            href={`/websites/${website.id}/blog`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100"
          >
            Write a Blog
          </Link>
          <Link
            href={`/websites/${website.id}/reddit`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100"
          >
            Reddit Opportunities
          </Link>
          <Link
            href={`/websites/${website.id}/google-audit`}
            className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100"
          >
            Google Search Audit
          </Link>
          <StartAuditButton websiteId={website.id} />
        </div>
      </div>

      <div className="mt-3 overflow-x-auto rounded-lg border border-neutral-200">
        <table className="min-w-full divide-y divide-neutral-200 text-sm">
          <thead className="bg-neutral-50">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Status</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Score</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Started</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Completed</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 bg-white">
            {website.audit_runs.map((run) => (
              <tr key={run.id}>
                <td className="px-4 py-3">
                  <Link
                    href={`/websites/${website.id}/audits/${run.id}`}
                    className="font-medium text-neutral-900 hover:underline"
                  >
                    {run.status}
                  </Link>
                </td>
                <td className="px-4 py-3 text-neutral-600">{run.score ?? "—"}</td>
                <td className="px-4 py-3 text-neutral-500">{run.started_at.toLocaleString()}</td>
                <td className="px-4 py-3 text-neutral-500">
                  {run.completed_at ? run.completed_at.toLocaleString() : "—"}
                </td>
              </tr>
            ))}
            {website.audit_runs.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-neutral-400">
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
