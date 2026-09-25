import { notFound } from "next/navigation";
import { apiGetOrNull } from "@/lib/backend";
import type { AuditRun, WebsiteDetail } from "@/lib/apiTypes";
import AuditRunWorkspace from "./AuditRunWorkspace";

export const dynamic = "force-dynamic";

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

  const [auditRun, website] = await Promise.all([
    apiGetOrNull<AuditRun>(`/audits/${auditRunId}`),
    apiGetOrNull<WebsiteDetail>(`/websites/${websiteId}`),
  ]);

  if (!auditRun || !website || auditRun.website_id !== websiteId) {
    notFound();
  }

  return (
    <AuditRunWorkspace
      websiteId={websiteId}
      siteUrl={website.url}
      clientName={website.client.name}
      cmsType={website.cms_type}
      connectionStatus={website.connection_status}
      initialAuditRun={JSON.parse(JSON.stringify(auditRun))}
    />
  );
}
