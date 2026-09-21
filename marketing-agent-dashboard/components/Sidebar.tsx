import { Suspense } from "react";
import { prisma } from "@/lib/prisma";
import SidebarNav from "./SidebarNav";

export default async function Sidebar() {
  const websites = await prisma.website.findMany({
    orderBy: { created_at: "desc" },
    select: {
      id: true,
      url: true,
      client: { select: { name: true } },
      audit_runs: {
        orderBy: { started_at: "desc" },
        take: 1,
        select: { id: true },
      },
    },
  });

  const mappedWebsites = websites.map((website) => ({
    id: website.id,
    url: website.url,
    clientName: website.client.name,
    latestAuditId: website.audit_runs[0]?.id ?? null,
  }));

  // SidebarNav uses useSearchParams() (for the ?view= query-param nav state),
  // and this sidebar renders in the root layout - on every page, including
  // Next's auto-generated /_not-found. Without a Suspense boundary here,
  // `next build` fails prerendering that page.
  return (
    <Suspense fallback={<aside className="h-screen w-64 shrink-0 border-r border-[#292c31] bg-[#111316]" />}>
      <SidebarNav websites={mappedWebsites} />
    </Suspense>
  );
}
