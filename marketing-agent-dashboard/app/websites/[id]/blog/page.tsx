import { notFound } from "next/navigation";
import { apiGet, apiGetOrNull } from "@/lib/backend";
import type { WebsiteDetail } from "@/lib/apiTypes";
import BlogWorkspace from "./BlogWorkspace";

export const dynamic = "force-dynamic";

export default async function WebsiteBlogPage({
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

  const drafts = await apiGet<unknown[]>(`/websites/${websiteId}/blog-drafts`);

  return (
    <BlogWorkspace
      websiteId={websiteId}
      websiteUrl={website.url}
      cmsType={website.cms_type}
      connectionStatus={website.connection_status}
      initialDrafts={JSON.parse(JSON.stringify(drafts))}
    />
  );
}
