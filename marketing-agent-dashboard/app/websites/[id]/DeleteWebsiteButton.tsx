"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

function ClipboardIcon() {
  return (
    <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">
      <path d="M5.75 1a.75.75 0 0 0-.75.75v.5h-.5A1.75 1.75 0 0 0 2.75 4v9.25c0 .966.784 1.75 1.75 1.75h7a1.75 1.75 0 0 0 1.75-1.75V4a1.75 1.75 0 0 0-1.75-1.75h-.5v-.5a.75.75 0 0 0-.75-.75Zm0 1.5h4.5v1a.75.75 0 0 1-.75.75h-3a.75.75 0 0 1-.75-.75Zm-2 1.5c0-.138.112-.25.25-.25h.5v.25c0 .966.784 1.75 1.75 1.75h3a1.75 1.75 0 0 0 1.75-1.75V3.75h.5c.138 0 .25.112.25.25v9.25a.25.25 0 0 1-.25.25h-7a.25.25 0 0 1-.25-.25Z" />
    </svg>
  );
}

function CheckIcon() {
  return (
    <svg viewBox="0 0 16 16" width="14" height="14" fill="currentColor" aria-hidden="true">
      <path d="M13.78 4.22a.75.75 0 0 1 0 1.06l-6.5 6.5a.75.75 0 0 1-1.06 0l-3.25-3.25a.75.75 0 1 1 1.06-1.06L6.5 9.94l5.97-5.97a.75.75 0 0 1 1.06 0Z" />
    </svg>
  );
}

export default function DeleteWebsiteButton({
  websiteId,
  url,
}: {
  websiteId: number;
  url: string;
}) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [confirmText, setConfirmText] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const canDelete = confirmText === url;

  function closeModal() {
    setOpen(false);
    setConfirmText("");
    setError(null);
    setCopied(false);
  }

  async function copyUrl() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard access can be denied by the browser; typing it manually still works.
    }
  }

  async function handleDelete() {
    if (!canDelete) return;
    setPending(true);
    setError(null);
    try {
      const res = await fetch(`/api/websites/${websiteId}`, { method: "DELETE" });
      if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.detail ?? "Failed to delete website");
      }
      router.push("/websites");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setPending(false);
    }
  }

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="rounded-md border border-red-300 px-3 py-1.5 text-xs font-medium text-red-600 hover:bg-red-50"
      >
        Delete Website
      </button>

      {open && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-md rounded-lg border border-neutral-200 bg-white p-6 shadow-lg">
            <h2 className="text-sm font-semibold text-red-600">Delete this website?</h2>
            <p className="mt-2 text-sm text-neutral-600">
              This will permanently delete <span className="font-medium text-neutral-900">{url}</span>{" "}
              and all of its audit history. This action cannot be undone.
            </p>

            <p className="mt-4 text-sm text-neutral-600">Please type the following to confirm:</p>

            <div className="mt-2 flex items-center gap-1.5 rounded-md border border-neutral-200 bg-neutral-50 px-3 py-2">
              <code className="flex-1 truncate font-mono text-xs text-neutral-800">{url}</code>
              <button
                type="button"
                onClick={copyUrl}
                aria-label="Copy"
                title="Copy"
                className={`shrink-0 rounded p-1 ${
                  copied
                    ? "text-emerald-600"
                    : "text-neutral-500 hover:bg-neutral-200 hover:text-neutral-900"
                }`}
              >
                {copied ? <CheckIcon /> : <ClipboardIcon />}
              </button>
            </div>

            <input
              type="text"
              autoFocus
              value={confirmText}
              onChange={(e) => setConfirmText(e.target.value)}
              className="mt-2 w-full rounded-md border border-neutral-300 px-3 py-1.5 font-mono text-xs"
            />

            {error && <p className="mt-2 text-xs text-red-500">{error}</p>}

            <div className="mt-5 flex justify-end gap-2">
              <button
                onClick={closeModal}
                disabled={pending}
                className="rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                onClick={handleDelete}
                disabled={!canDelete || pending}
                className="rounded-md bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {pending ? "Deleting…" : "I understand, delete this website"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
