"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import { FormEvent, useEffect, useState } from "react";
import { Save } from "lucide-react";

type Provider = "twitter" | "instagram";

const TWITTER_FIELDS = [
  ["bearer_token", "Bearer token"],
  ["api_key", "API key"],
  ["api_secret", "API secret"],
  ["access_token", "Access token"],
  ["access_token_secret", "Access token secret"],
] as const;

const INSTAGRAM_FIELDS = [
  ["account_id", "Instagram account ID"],
  ["access_token", "Access token"],
  ["app_secret", "App secret"],
] as const;

export default function IntegrationCredentialsForm({ provider }: { provider: Provider }) {
  const [status, setStatus] = useState<Record<string, unknown>>({});
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const fields = provider === "twitter" ? TWITTER_FIELDS : INSTAGRAM_FIELDS;

  useEffect(() => {
    fetchAgentApi(`/api/integrations/${provider}`)
      .then((response) => response.json())
      .then((payload) => setStatus(payload))
      .catch(() => setMessage("Could not load credentials status."));
  }, [provider]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setMessage("");
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form).entries());
    const response = await fetchAgentApi(`/api/integrations/${provider}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      setMessage(payload?.detail ?? "Could not save credentials.");
    } else {
      setStatus(payload);
      setMessage("Credentials saved.");
      form.reset();
    }
    setSaving(false);
  }

  const configured = provider === "twitter"
    ? Boolean(status.read_configured || status.write_configured)
    : Boolean(status.configured);

  return (
    <form onSubmit={save} className="mt-6 border-t border-neutral-200 pt-6 dark:border-neutral-800">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">API credentials</h3>
        <span className={`text-xs ${configured ? "text-emerald-500" : "text-neutral-500"}`}>
          {configured ? "Configured" : "Not configured"}
        </span>
      </div>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        {fields.map(([name, label]) => (
          <label key={name} className="text-xs font-medium text-neutral-500 dark:text-neutral-400">
            {label}
            <input
              key={`${name}-${String(status.account_id ?? "")}`}
              name={name}
              type={name === "account_id" ? "text" : "password"}
              inputMode={name === "account_id" ? "numeric" : undefined}
              defaultValue={name === "account_id" ? String(status.account_id ?? "") : undefined}
              autoComplete="off"
              placeholder={name === "account_id" ? "178..." : configured ? "Leave blank to keep saved value" : "Required"}
              className="mt-2 w-full rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 dark:border-neutral-700 dark:bg-black dark:text-neutral-100"
            />
          </label>
        ))}
      </div>
      <div className="mt-4 flex items-center gap-3">
        <button disabled={saving} className="inline-flex items-center gap-2 rounded-md bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50">
          <Save size={15} aria-hidden="true" />
          {saving ? "Saving..." : "Save credentials"}
        </button>
        {message ? <span className="text-xs text-neutral-500">{message}</span> : null}
      </div>
    </form>
  );
}
