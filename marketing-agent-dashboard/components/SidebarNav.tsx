"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import {
  Activity,
  Bot,
  Camera,
  CirclePlus,
  ClipboardCheck,
  FileCheck2,
  FilePlus2,
  Files,
  Gauge,
  Globe2,
  ScrollText,
  SearchCheck,
  ShieldCheck,
} from "lucide-react";
import LogoutButton from "./LogoutButton";

interface SidebarWebsite {
  id: number;
  url: string;
  clientName: string;
  latestAuditId: number | null;
}

const SECONDARY_NAV_ITEMS = [
  { href: "/approvals", label: "Approvals", icon: ClipboardCheck },
  { href: "/audit-log", label: "Audit Log", icon: ScrollText },
];

function getWebsiteLabel(url: string) {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

export default function SidebarNav({ websites, userEmail, agentKeys }: { websites: SidebarWebsite[]; userEmail: string; agentKeys: string[] }) {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();

  const selectedIdFromPath = pathname?.match(/^\/websites\/(\d+)/)?.[1];
  const selectedWebsite =
    websites.find((website) => website.id.toString() === selectedIdFromPath) ?? websites[0] ?? null;

  const selectedWebsiteId = selectedWebsite?.id.toString() ?? "";
  const overviewHref = selectedWebsite ? `/websites/${selectedWebsite.id}/overview` : "/websites/new";
  const blogHref = selectedWebsite ? `/websites/${selectedWebsite.id}/blog` : "/websites/new";
  const auditHref = selectedWebsite
    ? selectedWebsite.latestAuditId
      ? `/websites/${selectedWebsite.id}/audits/${selectedWebsite.latestAuditId}`
      : `/websites/${selectedWebsite.id}`
    : "/websites/new";
  const aiAuditHref = selectedWebsite ? `/websites/${selectedWebsite.id}/ai-audit` : "/websites/new";
  const googleAuditHref = selectedWebsite
    ? `/websites/${selectedWebsite.id}/google-audit`
    : "/websites/new";
  const instagramAuditHref = selectedWebsite
    ? `/websites/${selectedWebsite.id}/instagram-audit`
    : "/websites/new";
  const brandAuditHref = selectedWebsite
    ? `/websites/${selectedWebsite.id}/brand-audit`
    : "/websites/new";
  const twitterHref = selectedWebsite ? `/websites/${selectedWebsite.id}/twitter` : "/websites/new";

  const workflowItems = [
    { href: overviewHref, label: "Overview", disabled: !selectedWebsite, icon: Gauge, agentKey: null },
    { href: `${blogHref}?view=new`, label: "New Blog", disabled: !selectedWebsite, icon: FilePlus2, agentKey: "blog_writer" },
    { href: `${blogHref}?view=generated`, label: "Generated Blogs", disabled: !selectedWebsite, icon: Files, agentKey: "blog_writer" },
    { href: aiAuditHref, label: "AI Audit", disabled: !selectedWebsite, icon: Bot, agentKey: "site_audit" },
    { href: googleAuditHref, label: "Google Audit", disabled: !selectedWebsite, icon: SearchCheck, agentKey: "google_audit" },
    { href: brandAuditHref, label: "Content & Brand", disabled: !selectedWebsite, icon: ShieldCheck, agentKey: "brand_competitor" },
    { href: instagramAuditHref, label: "Instagram", disabled: !selectedWebsite, icon: Camera, agentKey: "instagram" },
    { href: twitterHref, label: "X Agent", disabled: !selectedWebsite, icon: Activity, agentKey: "twitter" },
    { href: auditHref, label: "Audit Result", disabled: !selectedWebsite, icon: FileCheck2, agentKey: "site_audit" },
    { href: "/websites/new", label: "Add Website", disabled: false, icon: CirclePlus, agentKey: null },
  ].filter((item) => item.agentKey === null || agentKeys.includes(item.agentKey));

  function isActive(href: string) {
    if (href.includes("?")) {
      const [hrefPath, hrefQuery] = href.split("?");
      return pathname === hrefPath && searchParams.toString() === hrefQuery;
    }

    if (href === "/websites/new") {
      return pathname === href;
    }

    return pathname === href || pathname?.startsWith(`${href}/`);
  }

  return (
    <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col overflow-y-auto border-r border-[#292c31] bg-[#111316]">
      <div className="px-5 pb-4 pt-6">
        <Link href="/websites" className="flex items-center gap-3 text-sm font-semibold text-white">
          <span className="grid h-8 w-8 place-items-center rounded-md bg-blue-600 text-white">
            <Globe2 size={17} aria-hidden="true" />
          </span>
          Marketing Agent
        </Link>
      </div>

      <div className="px-3 pb-2">
        <label className="flex flex-col gap-1.5 px-1 text-[11px] font-medium uppercase text-neutral-500">
          Website
          <select
            value={selectedWebsiteId}
            onChange={(event) => {
              if (event.target.value) {
                router.push(`/websites/${event.target.value}`);
              }
            }}
            className="rounded-md border border-[#30343a] bg-[#17191d] px-3 py-2.5 text-sm font-medium normal-case text-neutral-100"
          >
            {websites.length === 0 ? (
              <option value="">No websites</option>
            ) : (
              websites.map((website) => (
                <option key={website.id} value={website.id}>
                  {getWebsiteLabel(website.url)}
                </option>
              ))
            )}
          </select>
        </label>
        {selectedWebsite && (
          <p className="mt-1 truncate px-1 text-xs text-neutral-400 dark:text-neutral-500">
            {selectedWebsite.clientName}
          </p>
        )}
      </div>

      <nav className="mt-3 flex flex-col gap-1 px-3">
        {workflowItems.map((item) => {
          const Icon = item.icon;
          return item.disabled ? (
            <span
              key={item.label}
              className="flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-neutral-700"
            >
              <Icon size={17} aria-hidden="true" />
              {item.label}
            </span>
          ) : (
            <Link
              key={item.label}
              href={item.href}
              className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                isActive(item.href)
                  ? "bg-blue-600/15 text-blue-300"
                  : "text-neutral-400 hover:bg-white/5 hover:text-neutral-100"
              }`}
            >
              <Icon size={17} aria-hidden="true" />
              {item.label}
            </Link>
          );
        })}
      </nav>

      <nav className="mt-4 flex flex-col gap-1 border-t border-[#292c31] px-3 pt-4">
        {SECONDARY_NAV_ITEMS.map((item) => {
          const isActive = pathname?.startsWith(item.href);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-blue-600/15 text-blue-300"
                  : "text-neutral-400 hover:bg-white/5 hover:text-neutral-100"
              }`}
            >
              <Icon size={17} aria-hidden="true" />
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="flex-1" />
      <div className="border-t border-[#292c31] px-5 py-4">
        <p className="mb-3 truncate text-xs text-neutral-500">{userEmail}</p>
        <LogoutButton />
      </div>
    </aside>
  );
}
