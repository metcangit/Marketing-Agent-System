"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";

interface ClientOption {
  id: number;
  name: string;
}

export default function NewWebsiteForm({ clients }: { clients: ClientOption[] }) {
  const router = useRouter();
  const [clientMode, setClientMode] = useState(clients.length > 0 ? "existing" : "new");
  const [clientId, setClientId] = useState(clients[0]?.id.toString() ?? "");
  const [clientName, setClientName] = useState("");
  const [url, setUrl] = useState("");
  const [cmsType, setCmsType] = useState("wordpress");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canUseExistingClient = clients.length > 0;
  const payload = useMemo(() => {
    if (clientMode === "new") {
      return {
        client_name: clientName.trim(),
        url,
        cms_type: cmsType,
      };
    }

    return {
      client_id: Number(clientId),
      url,
      cms_type: cmsType,
    };
  }, [clientId, clientMode, clientName, cmsType, url]);

  async function readResponseBody(res: Response) {
    const text = await res.text();
    if (!text) {
      return null;
    }

    try {
      return JSON.parse(text);
    } catch {
      return { detail: text };
    }
  }

  function getErrorMessage(detail: unknown) {
    if (typeof detail === "string") {
      return detail;
    }

    return detail ? JSON.stringify(detail) : "Failed to create website";
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setPending(true);
    setError(null);
    try {
      const res = await fetch("/api/websites", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await readResponseBody(res);
      if (!res.ok) {
        throw new Error(getErrorMessage(data?.detail));
      }
      router.push(`/websites/${data.id}`);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setPending(false);
    }
  }

  return (
    <div className="max-w-lg rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
      <h1 className="text-lg font-semibold text-neutral-900 dark:text-neutral-100">Add Website</h1>
      <p className="mt-1 text-sm text-neutral-500 dark:text-neutral-500">
        <Link href="/websites" className="hover:underline">
          ← Back to websites
        </Link>
      </p>

      <form onSubmit={handleSubmit} className="mt-6 flex flex-col gap-4">
        {canUseExistingClient && (
          <div className="inline-flex w-fit rounded-md border border-neutral-300 bg-white p-0.5 text-xs dark:border-neutral-800 dark:bg-black">
            <button
              type="button"
              onClick={() => setClientMode("existing")}
              className={`rounded px-3 py-1.5 ${
                clientMode === "existing"
                  ? "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-950"
                  : "text-neutral-600 hover:bg-neutral-100 dark:text-neutral-400 dark:hover:bg-neutral-900 dark:hover:text-neutral-100"
              }`}
            >
              Existing Client
            </button>
            <button
              type="button"
              onClick={() => setClientMode("new")}
              className={`rounded px-3 py-1.5 ${
                clientMode === "new"
                  ? "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-950"
                  : "text-neutral-600 hover:bg-neutral-100 dark:text-neutral-400 dark:hover:bg-neutral-900 dark:hover:text-neutral-100"
              }`}
            >
              New Client
            </button>
          </div>
        )}

        {clientMode === "existing" ? (
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium text-neutral-700 dark:text-neutral-200">Client</span>
            <select
              required
              value={clientId}
              onChange={(e) => setClientId(e.target.value)}
              className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-neutral-900 outline-none focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
            >
              {clients.map((client) => (
                <option key={client.id} value={client.id}>
                  {client.name}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium text-neutral-700 dark:text-neutral-200">Client Name</span>
            <input
              type="text"
              required
              value={clientName}
              onChange={(e) => setClientName(e.target.value)}
              className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-neutral-900 outline-none focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
            />
          </label>
        )}

        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-neutral-700 dark:text-neutral-200">Site URL</span>
          <input
            type="url"
            required
            placeholder="https://example.com"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-neutral-900 outline-none placeholder:text-neutral-400 focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100 dark:placeholder:text-neutral-600"
          />
        </label>

        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium text-neutral-700 dark:text-neutral-200">Website type</span>
          <select
            value={cmsType}
            onChange={(e) => setCmsType(e.target.value)}
            className="rounded-md border border-neutral-300 bg-white px-3 py-1.5 text-neutral-900 outline-none focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
          >
            <option value="wordpress">WordPress (connect plugin, auto-publish blogs)</option>
            <option value="simple">Simple website (any URL, generate only)</option>
          </select>
          <span className="text-xs text-neutral-500 dark:text-neutral-500">
            {cmsType === "wordpress"
              ? "You'll connect the WordPress plugin after creating the site so blogs can be published automatically."
              : "For any website that isn't WordPress. We'll still run audits, generate blog drafts, and analyze competitors — you just copy generated blogs in and publish them yourself, since there's no CMS connection to publish through."}
          </span>
        </label>

        {error && <p className="text-xs text-red-500 dark:text-red-400">{error}</p>}

        <button
          type="submit"
          disabled={pending}
          className="rounded-md bg-neutral-900 px-3 py-2 text-sm font-medium text-white hover:bg-neutral-700 disabled:opacity-50 dark:bg-neutral-100 dark:text-neutral-950 dark:hover:bg-white"
        >
          {pending ? "Creating..." : "Create Website"}
        </button>
      </form>
    </div>
  );
}
