const STATUS_STYLES: Record<string, string> = {
  connected: "bg-emerald-100 text-emerald-700 dark:bg-emerald-900/40 dark:text-emerald-400",
  failed: "bg-red-100 text-red-700 dark:bg-red-900/40 dark:text-red-400",
  disconnected: "bg-neutral-100 text-neutral-600 dark:bg-neutral-900 dark:text-neutral-400",
};

export default function AgentIntroCard({
  siteUrl,
  clientName,
  cmsType,
  connectionStatus,
  agentTitle,
  agentDescription,
  checks,
}: {
  siteUrl: string;
  clientName: string;
  cmsType: string;
  connectionStatus: string;
  agentTitle: string;
  agentDescription: string;
  checks: string[];
}) {
  return (
    <div className="rounded-lg border border-neutral-200 p-5 dark:border-neutral-800">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">{siteUrl}</div>
          <p className="mt-0.5 text-xs text-neutral-500">
            {clientName} · {cmsType}
          </p>
        </div>
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
            STATUS_STYLES[connectionStatus] ?? STATUS_STYLES.disconnected
          }`}
        >
          {connectionStatus}
        </span>
      </div>

      <div className="mt-4 border-t border-neutral-100 pt-4 dark:border-neutral-900">
        <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">{agentTitle}</h2>
        <p className="mt-1 text-xs text-neutral-500">{agentDescription}</p>
        <ul className="mt-3 grid grid-cols-1 gap-1.5 sm:grid-cols-2">
          {checks.map((check) => (
            <li
              key={check}
              className="flex items-start gap-1.5 text-xs text-neutral-600 dark:text-neutral-400"
            >
              <span className="mt-0.5 text-emerald-500">✓</span>
              {check}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
