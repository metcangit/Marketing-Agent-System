"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import ThemeToggle from "./ThemeToggle";

interface SidebarWebsite {
  id: number;
  url: string;
  clientName: string;
  latestAuditId: number | null;
}

const SECONDARY_NAV_ITEMS = [
  { href: "/approvals", label: "Approvals" },
  { href: "/audit-log", label: "Audit Log" },
];

function getWebsiteLabel(url: string) {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

export default function SidebarNav({ websites }: { websites: SidebarWebsite[] }) {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();

  const selectedIdFromPath = pathname?.match(/^\/websites\/(\d+)/)?.[1];
  const selectedWebsite =
    websites.find((website) => website.id.toString() === selectedIdFromPath) ?? websites[0] ?? null;

  const selectedWebsiteId = selectedWebsite?.id.toString() ?? "";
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

  const workflowItems = [
    { href: "/websites/new", label: "Add Website", disabled: false },
    { href: `${blogHref}?view=new`, label: "New Blog", disabled: !selectedWebsite },
    { href: `${blogHref}?view=generated`, label: "Generated Blog", disabled: !selectedWebsite },
    { href: aiAuditHref, label: "Start AI Audit", disabled: !selectedWebsite },
    { href: googleAuditHref, label: "Start Google Audit", disabled: !selectedWebsite },
    { href: instagramAuditHref, label: "Start Instagram Audit", disabled: !selectedWebsite },
    { href: auditHref, label: "Audit Result", disabled: !selectedWebsite },
  ];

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
    <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col overflow-y-auto border-r border-neutral-200 bg-neutral-50 dark:border-neutral-800 dark:bg-neutral-950">
      <div className="px-5 py-5">
        <Link href="/websites" className="text-sm font-semibold tracking-tight text-neutral-900 dark:text-neutral-100">
          Marketing Agent
        </Link>
      </div>

      <div className="px-3">
        <label className="flex flex-col gap-1 text-xs font-medium text-neutral-500 dark:text-neutral-400">
          Website
          <select
            value={selectedWebsiteId}
            onChange={(event) => {
              if (event.target.value) {
                router.push(`/websites/${event.target.value}`);
              }
            }}
            className="rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm font-medium text-neutral-800 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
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

      <nav className="mt-5 flex flex-col gap-0.5 px-3">
        {workflowItems.map((item) =>
          item.disabled ? (
            <span
              key={item.label}
              className="rounded-md px-3 py-2 text-sm font-medium text-neutral-400 dark:text-neutral-600"
            >
              {item.label}
            </span>
          ) : (
            <Link
              key={item.label}
              href={item.href}
              className={`rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                isActive(item.href)
                  ? "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-950"
                  : "text-neutral-600 hover:bg-neutral-200 hover:text-neutral-900 dark:text-neutral-400 dark:hover:bg-neutral-900 dark:hover:text-neutral-100"
              }`}
            >
              {item.label}
            </Link>
          )
        )}
      </nav>

      <nav className="mt-5 flex flex-col gap-0.5 border-t border-neutral-200 px-3 pt-5 dark:border-neutral-800">
        {SECONDARY_NAV_ITEMS.map((item) => {
          const isActive = pathname?.startsWith(item.href);
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                isActive
                  ? "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-950"
                  : "text-neutral-600 hover:bg-neutral-200 hover:text-neutral-900 dark:text-neutral-400 dark:hover:bg-neutral-900 dark:hover:text-neutral-100"
              }`}
            >
              {item.label}
            </Link>
          );
        })}
      </nav>
      <div className="flex flex-1 flex-col px-3 pb-4">
        <ThemeToggle />
      </div>
    </aside>
  );
}
