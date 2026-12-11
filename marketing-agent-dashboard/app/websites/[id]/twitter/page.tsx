import Link from "next/link";
import { notFound, unstable_rethrow } from "next/navigation";
import { apiGet, apiGetOrNull } from "@/lib/backend";
import type { WebsiteDetail } from "@/lib/apiTypes";
import TwitterWorkspace from "./TwitterWorkspace";

export const dynamic = "force-dynamic";

export default async function WebsiteTwitterPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ embed?: string | string[] }>;
}) {
  const { id } = await params;
  const websiteId = Number(id);
  if (!Number.isInteger(websiteId)) {
    notFound();
  }

  const embedded = (await searchParams).embed === "1";
  const loginUrl = embedded
    ? `/login?${new URLSearchParams({ next: `/websites/${websiteId}/twitter?embed=1` })}`
    : "/login";
  const website = await apiGetOrNull<WebsiteDetail>(`/websites/${websiteId}`, loginUrl);
  if (!website) {
    notFound();
  }

  let activities: unknown[] = [];
  try {
    activities = await apiGet<unknown[]>(`/websites/${websiteId}/twitter-activities`, loginUrl);
  } catch (error) {
    unstable_rethrow(error);
  }

  return (
    <div>
      {!embedded && <p className="text-sm text-neutral-500 dark:text-neutral-400">
        <Link href={`/websites/${websiteId}`} className="hover:underline">
          ← Back to {website.url}
        </Link>
      </p>}
      <div className={embedded ? undefined : "mt-4"}>
        <TwitterWorkspace
          websiteId={websiteId}
          embedded={embedded}
          initialActivities={JSON.parse(JSON.stringify(activities))}
        />
      </div>
    </div>
  );
}
