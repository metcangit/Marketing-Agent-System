import { Suspense } from "react";
import { apiGet } from "@/lib/backend";
import type { WebsiteDetail } from "@/lib/apiTypes";
import SidebarNav from "./SidebarNav";
import LogoutButton from "./LogoutButton";
import Link from "next/link";

interface CurrentUser {
  email: string;
  full_name: string;
  role: string;
}

export default async function Sidebar() {
  const user = await apiGet<CurrentUser>("/auth/me");
  if (["admin", "super_admin"].includes(user.role)) {
    return (
      <aside className="flex h-screen w-64 shrink-0 flex-col border-r border-[#292c31] bg-[#111316] p-5">
        <Link href="/admin/users" className="text-sm font-semibold text-white">{user.role === "super_admin" ? "Marketing Agent Super Admin" : "Marketing Agent Admin"}</Link>
        <nav className="mt-8">
          <Link href="/admin/users" className="block rounded-md bg-blue-600/15 px-3 py-2 text-sm text-blue-300">Users</Link>
          {user.role === "super_admin" ? <Link href="/admin/plans" className="mt-1 block rounded-md px-3 py-2 text-sm text-neutral-400 hover:bg-white/5 hover:text-white">Plans</Link> : null}
        </nav>
        <div className="flex-1" />
        <p className="mb-3 truncate text-xs text-neutral-500">{user.email}</p>
        <LogoutButton />
      </aside>
    );
  }
  const [websites, agentKeys] = await Promise.all([
    apiGet<WebsiteDetail[]>("/websites"),
    apiGet<string[]>("/auth/agents"),
  ]);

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
      <SidebarNav websites={mappedWebsites} userEmail={user.email} agentKeys={agentKeys} />
    </Suspense>
  );
}
