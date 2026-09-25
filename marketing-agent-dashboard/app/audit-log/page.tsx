import { apiGet } from "@/lib/backend";
import type { AuditLogResponse } from "@/lib/apiTypes";

export const dynamic = "force-dynamic";

export default async function AuditLogPage({
  searchParams,
}: {
  searchParams: Promise<{ agent_name?: string }>;
}) {
  const resolvedSearchParams = await searchParams;
  const agentFilter = resolvedSearchParams.agent_name?.trim() || undefined;

  const query = agentFilter ? `?agent_name=${encodeURIComponent(agentFilter)}` : "";
  const { entries, agent_names: agentNames } = await apiGet<AuditLogResponse>(`/audit-log${query}`);

  return (
    <div>
      <h1 className="text-lg font-semibold text-neutral-900">Audit Log</h1>
      <p className="mt-1 text-sm text-neutral-500">Most recent 100 entries</p>

      <form className="mt-6 flex items-center gap-3" method="GET">
        <select
          name="agent_name"
          defaultValue={agentFilter ?? ""}
          className="rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
        >
          <option value="">All agents</option>
          {agentNames.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
        <button
          type="submit"
          className="rounded-md bg-neutral-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-700"
        >
          Filter
        </button>
        {agentFilter && (
          <a href="/audit-log" className="text-xs text-neutral-500 hover:underline">
            Clear
          </a>
        )}
      </form>

      <div className="mt-6 overflow-x-auto rounded-lg border border-neutral-200">
        <table className="min-w-full divide-y divide-neutral-200 text-sm">
          <thead className="bg-neutral-50">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Agent</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Client</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Status</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Approved By</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Created</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 bg-white">
            {entries.map((entry) => (
              <tr key={entry.id}>
                <td className="px-4 py-3 font-medium text-neutral-900">{entry.agent_name}</td>
                <td className="px-4 py-3 text-neutral-600">{entry.client?.name ?? "—"}</td>
                <td className="px-4 py-3">
                  <span className="rounded-full bg-neutral-100 px-2 py-0.5 text-xs text-neutral-700">
                    {entry.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-neutral-600">{entry.approved_by ?? "—"}</td>
                <td className="px-4 py-3 whitespace-nowrap text-neutral-500">
                  {new Date(entry.created_at).toLocaleString()}
                </td>
              </tr>
            ))}
            {entries.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-neutral-400">
                  No audit log entries.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
