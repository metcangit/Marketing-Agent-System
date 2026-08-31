import { prisma } from "@/lib/prisma";
import ApprovalActions from "./ApprovalActions";

export const dynamic = "force-dynamic";

export default async function ApprovalsPage() {
  const pending = await prisma.approvalQueue.findMany({
    where: { status: "pending" },
    include: { client: true },
    orderBy: { created_at: "asc" },
  });

  return (
    <div>
      <h1 className="text-lg font-semibold text-neutral-900">Pending Approvals</h1>
      <p className="mt-1 text-sm text-neutral-500">
        {pending.length} item{pending.length === 1 ? "" : "s"} waiting for review
      </p>

      <div className="mt-6 overflow-x-auto rounded-lg border border-neutral-200">
        <table className="min-w-full divide-y divide-neutral-200 text-sm">
          <thead className="bg-neutral-50">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Agent</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Client</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Payload</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Created</th>
              <th className="px-4 py-3 text-right font-medium text-neutral-500">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 bg-white">
            {pending.map((row) => (
              <tr key={row.id}>
                <td className="px-4 py-3 font-medium text-neutral-900">{row.agent_name}</td>
                <td className="px-4 py-3 text-neutral-600">{row.client?.name ?? "—"}</td>
                <td className="px-4 py-3">
                  <pre className="max-w-xs overflow-x-auto whitespace-pre-wrap text-xs text-neutral-600">
                    {JSON.stringify(row.payload_json, null, 2)}
                  </pre>
                </td>
                <td className="px-4 py-3 whitespace-nowrap text-neutral-500">
                  {row.created_at.toLocaleString()}
                </td>
                <td className="px-4 py-3 text-right">
                  <ApprovalActions id={row.id} />
                </td>
              </tr>
            ))}
            {pending.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-neutral-400">
                  No pending approvals.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
