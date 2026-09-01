"use client";

import { useEffect, useState } from "react";

interface Stage {
  label: string;
  detail: string;
  icon: string;
}

const STAGES: Stage[] = [
  { label: "Starting Agent", detail: "Initializing…", icon: "\u{1F916}" },
  { label: "Thinking", detail: "Analyzing your site…", icon: "\u{1F9E0}" },
  { label: "Got an Idea!", detail: "Planning the checks to run…", icon: "✨" },
  { label: "Working", detail: "Crawling pages & running checks…", icon: "⚙️" },
  { label: "Reviewing", detail: "Compiling findings & scoring…", icon: "\u{1F50D}" },
];

const DONE_STAGE: Stage = { label: "Done!", detail: "Your audit is ready.", icon: "✅" };
const FAILED_STAGE: Stage = { label: "Something went wrong", detail: "The audit failed to complete.", icon: "⚠️" };

const ADVANCE_MS = 2800;
const STAGE_PROGRESS = [10, 30, 50, 75, 92];

export default function AuditProgressAnimation({
  status,
}: {
  status: "pending" | "running" | "complete" | "failed";
}) {
  const [stageIndex, setStageIndex] = useState(0);

  useEffect(() => {
    if (status === "complete" || status === "failed") return;
    const timer = setInterval(() => {
      setStageIndex((prev) => Math.min(prev + 1, STAGES.length - 1));
    }, ADVANCE_MS);
    return () => clearInterval(timer);
  }, [status]);

  const isDone = status === "complete";
  const isFailed = status === "failed";
  const stage = isFailed ? FAILED_STAGE : isDone ? DONE_STAGE : STAGES[stageIndex];
  const progress = isDone ? 100 : isFailed ? 100 : STAGE_PROGRESS[stageIndex];

  return (
    <div
      className={`rounded-lg border p-10 text-center transition-colors ${
        isFailed
          ? "border-red-200 bg-red-50 dark:border-red-900 dark:bg-red-950/30"
          : isDone
          ? "border-emerald-200 bg-emerald-50 dark:border-emerald-900 dark:bg-emerald-950/30"
          : "border-neutral-200 bg-gradient-to-br from-neutral-50 to-white dark:border-neutral-800 dark:from-neutral-950 dark:to-black"
      }`}
    >
      <div
        className={`mx-auto flex h-20 w-20 items-center justify-center rounded-full text-4xl ${
          isFailed
            ? "bg-red-100 dark:bg-red-900/40"
            : isDone
            ? "bg-emerald-100 dark:bg-emerald-900/40"
            : "bg-neutral-100 dark:bg-neutral-900"
        }`}
      >
        <span className={isDone || isFailed ? "" : "animate-bounce"}>{stage.icon}</span>
      </div>

      <h3 className="mt-4 text-base font-semibold text-neutral-900 dark:text-neutral-100">
        {stage.label}
      </h3>
      <p className="mt-1 text-sm text-neutral-500">{stage.detail}</p>

      <div className="mx-auto mt-6 h-1.5 w-full max-w-xs overflow-hidden rounded-full bg-neutral-200 dark:bg-neutral-800">
        <div
          className={`h-full rounded-full transition-all duration-700 ease-out ${
            isFailed ? "bg-red-500" : isDone ? "bg-emerald-500" : "bg-neutral-900 dark:bg-neutral-100"
          }`}
          style={{ width: `${progress}%` }}
        />
      </div>

      {!isDone && !isFailed && (
        <div className="mx-auto mt-5 flex max-w-xs items-center justify-center gap-2">
          {STAGES.map((s, i) => (
            <span
              key={s.label}
              className={`h-1.5 w-1.5 rounded-full transition-colors ${
                i <= stageIndex ? "bg-neutral-900 dark:bg-neutral-100" : "bg-neutral-200 dark:bg-neutral-800"
              }`}
            />
          ))}
        </div>
      )}
    </div>
  );
}
