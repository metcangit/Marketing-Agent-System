import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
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

  const auditRun = await prisma.auditRun.findUnique({
    where: { id: auditRunId },
    include: { website: { include: { client: true } } },
  });

  if (!auditRun || auditRun.website_id !== websiteId) {
    notFound();
  }

  return (
    <AuditRunWorkspace
      websiteId={websiteId}
      siteUrl={auditRun.website.url}
      clientName={auditRun.website.client.name}
      cmsType={auditRun.website.cms_type}
      connectionStatus={auditRun.website.connection_status}
      initialAuditRun={JSON.parse(JSON.stringify(auditRun))}
    />
  );
}
