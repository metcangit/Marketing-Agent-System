"use client";

import { useState } from "react";

interface CompetitorGap {
  domain: string;
  frequency: number;
  confirmed: boolean;
}

export default function CompetitorList({
  auditRunId,
  initialGaps,
}: {
  auditRunId: number;
  initialGaps: CompetitorGap[];
}) {
  const [gaps, setGaps] = useState(initialGaps);
  const [pendingDomain, setPendingDomain] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function setConfirmed(domain: string, confirmed: boolean) {
    setPendingDomain(domain);
    setError(null);
    try {
      const res = await fetch(`/api/audit-runs/${auditRunId}/competitors`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ domain, confirmed }),
      });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.error ?? "Request failed");
      }
      setGaps((prev) =>
        prev.map((gap) => (gap.domain === domain ? { ...gap, confirmed } : gap))
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setPendingDomain(null);
    }
  }

  return (
    <div className="mt-3 overflow-x-auto rounded-lg border border-neutral-200">
      <table className="min-w-full divide-y divide-neutral-200 text-sm">
        <thead className="bg-neutral-50">
          <tr>
            <th className="px-4 py-3 text-left font-medium text-neutral-500">Domain</th>
            <th className="px-4 py-3 text-left font-medium text-neutral-500">Frequency</th>
            <th className="px-4 py-3 text-left font-medium text-neutral-500">Status</th>
            <th className="px-4 py-3 text-right font-medium text-neutral-500">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-100 bg-white">
          {gaps.map((gap) => (
            <tr key={gap.domain}>
              <td className="px-4 py-3 font-medium text-neutral-900">{gap.domain}</td>
              <td className="px-4 py-3 text-neutral-600">{gap.frequency}</td>
              <td className="px-4 py-3">
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                    gap.confirmed
                      ? "bg-emerald-100 text-emerald-700"
                      : "bg-neutral-100 text-neutral-600"
                  }`}
                >
                  {gap.confirmed ? "Confirmed" : "Needs review"}
                </span>
              </td>
              <td className="px-4 py-3 text-right">
                <div className="flex items-center justify-end gap-2">
                  <button
                    onClick={() => setConfirmed(gap.domain, true)}
                    disabled={pendingDomain !== null || gap.confirmed}
                    className="rounded-md bg-neutral-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-700 disabled:opacity-50"
                  >
                    Confirm
                  </button>
                  <button
                    onClick={() => setConfirmed(gap.domain, false)}
                    disabled={pendingDomain !== null || !gap.confirmed}
                    className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 disabled:opacity-50"
                  >
                    Reject
                  </button>
                </div>
              </td>
            </tr>
          ))}
          {gaps.length === 0 && (
            <tr>
              <td colSpan={4} className="px-4 py-8 text-center text-neutral-400">
                No suggested competitors.
              </td>
            </tr>
          )}
        </tbody>
      </table>
      {error && <p className="px-4 py-2 text-xs text-red-500">{error}</p>}
    </div>
  );
}
