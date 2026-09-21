import Link from "next/link";
import { notFound } from "next/navigation";
import { prisma } from "@/lib/prisma";
import TwitterWorkspace from "./TwitterWorkspace";

export const dynamic = "force-dynamic";

const BACKEND_API_URL = process.env.BACKEND_API_URL ?? "http://127.0.0.1:8000";

export default async function WebsiteTwitterPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const websiteId = Number(id);
  if (!Number.isInteger(websiteId)) {
    notFound();
  }

  const website = await prisma.website.findUnique({ where: { id: websiteId } });
  if (!website) {
    notFound();
  }

  let activities = [];
  try {
    const response = await fetch(`${BACKEND_API_URL}/websites/${websiteId}/twitter-activities`, {
      cache: "no-store",
    });
    if (response.ok) {
      activities = await response.json();
    }
  } catch {
    activities = [];
  }

  return (
    <div>
      <p className="text-sm text-neutral-500 dark:text-neutral-400">
        <Link href={`/websites/${websiteId}`} className="hover:underline">
          ← Back to {website.url}
        </Link>
      </p>
      <div className="mt-4">
        <TwitterWorkspace
          websiteId={websiteId}
          initialActivities={JSON.parse(JSON.stringify(activities))}
        />
      </div>
    </div>
  );
}
