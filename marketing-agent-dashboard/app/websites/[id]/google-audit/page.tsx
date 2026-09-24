import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import GoogleAuditWorkspace from "./GoogleAuditWorkspace";

export const dynamic = "force-dynamic";

export default async function WebsiteGoogleAuditPage({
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
    include: { client: true },
  });
  if (!website) {
    notFound();
  }

  const audits = await prisma.googleAudit.findMany({
    where: { website_id: websiteId },
    orderBy: { started_at: "desc" },
  });
  const indexingAudits = audits.filter(
    (audit) =>
      !(
        typeof audit.indexing_json === "object" &&
        audit.indexing_json !== null &&
        !Array.isArray(audit.indexing_json) &&
        "kind" in audit.indexing_json &&
        audit.indexing_json.kind === "brand_competitor_analysis"
      )
  );

  return (
    <div>
      <p className="text-sm text-neutral-500">
        <Link href={`/websites/${websiteId}`} className="hover:underline">
          ← Back to {website.url}
        </Link>
      </p>
      <div className="mt-4">
        <GoogleAuditWorkspace
          websiteId={websiteId}
          siteUrl={website.url}
          clientName={website.client.name}
          cmsType={website.cms_type}
          connectionStatus={website.connection_status}
          initialAudits={JSON.parse(JSON.stringify(indexingAudits))}
        />
      </div>
    </div>
  );
}
