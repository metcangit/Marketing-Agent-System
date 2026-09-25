import Link from "next/link";
import { notFound } from "next/navigation";
import { apiGet, apiGetOrNull } from "@/lib/backend";
import type { WebsiteDetail } from "@/lib/apiTypes";
import RedditWorkspace from "./RedditWorkspace";

export const dynamic = "force-dynamic";

export default async function WebsiteRedditPage({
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

  const posts = await apiGet<unknown[]>(`/websites/${websiteId}/reddit-posts`);

  return (
    <div>
      <p className="text-sm text-neutral-500">
        <Link href={`/websites/${websiteId}`} className="hover:underline">
          ← Back to {website.url}
        </Link>
      </p>
      <div className="mt-4">
        <RedditWorkspace
          websiteId={websiteId}
          initialPosts={JSON.parse(JSON.stringify(posts))}
        />
      </div>
    </div>
  );
}
