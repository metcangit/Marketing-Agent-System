import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import InstagramAuditWorkspace from "./InstagramAuditWorkspace";

export const dynamic = "force-dynamic";

export default async function WebsiteInstagramAuditPage({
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

  const audits = await prisma.instagramAudit.findMany({
    where: { website_id: websiteId },
    orderBy: { started_at: "desc" },
  });

  return (
    <div>
      <p className="text-sm text-neutral-500">
        <Link href={`/websites/${websiteId}`} className="hover:underline">
          Back to {website.url}
        </Link>
      </p>
      <div className="mt-4">
        <InstagramAuditWorkspace
          websiteId={websiteId}
          siteUrl={website.url}
          clientName={website.client.name}
          cmsType={website.cms_type}
          connectionStatus={website.connection_status}
          initialAudits={JSON.parse(JSON.stringify(audits))}
        />
      </div>
    </div>
  );
}
