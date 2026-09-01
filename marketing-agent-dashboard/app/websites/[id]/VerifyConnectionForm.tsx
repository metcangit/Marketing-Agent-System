"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

export default function VerifyConnectionForm({ websiteId }: { websiteId: number }) {
  const router = useRouter();
  const [token, setToken] = useState("");
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState<{ status: string; detail: string | null } | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setPending(true);
    setResult(null);
    try {
      const res = await fetch("/api/websites/verify-connection", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ website_id: websiteId, access_token: token }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail ?? "Verification request failed");
      }
      setResult({ status: data.connection_status, detail: data.detail });
      router.refresh();
    } catch (err) {
      setResult({
        status: "failed",
        detail: err instanceof Error ? err.message : "Something went wrong",
      });
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-3">
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium text-neutral-700">Access token from the plugin</span>
        <input
          type="text"
          required
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="Paste the token from Settings → Marketing Agent"
          className="rounded-md border border-neutral-300 px-3 py-1.5 font-mono text-xs"
        />
      </label>
      <button
        type="submit"
        disabled={pending}
        className="w-fit rounded-md bg-neutral-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-700 disabled:opacity-50"
      >
        {pending ? "Verifying…" : "Verify Connection"}
      </button>
      {result && (
        <p className={`text-xs ${result.status === "connected" ? "text-emerald-600" : "text-red-500"}`}>
          {result.status === "connected" ? "Connected!" : result.detail ?? "Verification failed."}
        </p>
      )}
    </form>
  );
}
