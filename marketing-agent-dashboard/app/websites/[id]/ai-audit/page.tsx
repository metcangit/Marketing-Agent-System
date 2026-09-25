import Link from "next/link";
import { notFound } from "next/navigation";
import { apiGetOrNull } from "@/lib/backend";
import type { WebsiteDetail } from "@/lib/apiTypes";
import AiAuditWorkspace from "./AiAuditWorkspace";

export const dynamic = "force-dynamic";

export default async function WebsiteAiAuditPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const websiteId = Number(id);
  if (!Number.isInteger(websiteId)) {
    notFound();
  }

  const website = await apiGetOrNull<WebsiteDetail>(`/websites/${websiteId}`);

  if (!website) {
    notFound();
  }

  return (
    <div>
      <p className="text-sm text-neutral-500">
        <Link href={`/websites/${websiteId}`} className="hover:underline">
          ← Back to {website.url}
        </Link>
      </p>
      <div className="mt-4">
        <AiAuditWorkspace
          websiteId={websiteId}
          siteUrl={website.url}
          clientName={website.client.name}
          cmsType={website.cms_type}
          connectionStatus={website.connection_status}
          audits={JSON.parse(JSON.stringify(website.audit_runs))}
        />
      </div>
    </div>
  );
}
