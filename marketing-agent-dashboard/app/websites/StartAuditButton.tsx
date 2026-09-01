import Link from "next/link";

export default function StartAuditButton({ websiteId }: { websiteId: number }) {
  return (
    <Link
      href={`/websites/${websiteId}/ai-audit`}
      className="rounded-md bg-neutral-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-700 dark:bg-neutral-100 dark:text-neutral-950 dark:hover:bg-white"
    >
      Start AI Audit
    </Link>
  );
}
