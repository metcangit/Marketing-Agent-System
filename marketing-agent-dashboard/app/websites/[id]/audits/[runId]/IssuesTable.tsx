"use client";

import { useMemo, useState } from "react";

interface Issue {
  type: string;
  severity: "high" | "medium" | "low";
  detail: string;
  page?: string | null;
  data?: unknown;
}

const SEVERITY_RANK: Record<string, number> = {
  high: 3,
  medium: 2,
  low: 1,
};

const SEVERITY_STYLES: Record<string, string> = {
  high: "bg-red-100 text-red-700",
  medium: "bg-amber-100 text-amber-700",
  low: "bg-neutral-100 text-neutral-600",
};

export default function IssuesTable({ issues }: { issues: Issue[] }) {
  const [sortDir, setSortDir] = useState<"desc" | "asc">("desc");

  const sorted = useMemo(() => {
    const copy = [...issues];
    copy.sort((a, b) => {
      const diff = (SEVERITY_RANK[b.severity] ?? 0) - (SEVERITY_RANK[a.severity] ?? 0);
      return sortDir === "desc" ? diff : -diff;
    });
    return copy;
  }, [issues, sortDir]);

  return (
    <div className="mt-3 overflow-x-auto rounded-lg border border-neutral-200">
      <table className="min-w-full divide-y divide-neutral-200 text-sm">
        <thead className="bg-neutral-50">
          <tr>
            <th className="px-4 py-3 text-left font-medium text-neutral-500">Type</th>
            <th className="px-4 py-3 text-left font-medium text-neutral-500">
              <button
                onClick={() => setSortDir(sortDir === "desc" ? "asc" : "desc")}
                className="flex items-center gap-1 hover:text-neutral-900"
              >
                Severity {sortDir === "desc" ? "↓" : "↑"}
              </button>
            </th>
            <th className="px-4 py-3 text-left font-medium text-neutral-500">Detail</th>
            <th className="px-4 py-3 text-left font-medium text-neutral-500">Page</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-neutral-100 bg-white">
          {sorted.map((issue, i) => (
            <tr key={i}>
              <td className="px-4 py-3 font-medium text-neutral-900">{issue.type}</td>
              <td className="px-4 py-3">
                <span
                  className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                    SEVERITY_STYLES[issue.severity] ?? SEVERITY_STYLES.low
                  }`}
                >
                  {issue.severity}
                </span>
              </td>
              <td className="px-4 py-3 text-neutral-600">{issue.detail}</td>
              <td className="max-w-xs truncate px-4 py-3 text-neutral-400">
                {issue.page ?? "—"}
              </td>
            </tr>
          ))}
          {sorted.length === 0 && (
            <tr>
              <td colSpan={4} className="px-4 py-8 text-center text-neutral-400">
                No issues found.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}
