"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

export default function ResetPasswordForm({ token }: { token: string }) {
  const router = useRouter();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    const form = new FormData(event.currentTarget);
    const password = String(form.get("password") ?? "");
    const confirmation = String(form.get("confirmation") ?? "");
    if (password !== confirmation) {
      setError("Passwords do not match.");
      setLoading(false);
      return;
    }
    const response = await fetch("/api/auth/reset-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token, password }),
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      setError(payload?.detail ?? "Unable to reset password.");
      setLoading(false);
      return;
    }
    setMessage(payload.message);
    setTimeout(() => router.replace("/login"), 1200);
  }

  if (!token) {
    return <p className="text-sm text-red-400">This reset link is invalid.</p>;
  }

  return (
    <form onSubmit={submit} className="mt-6">
      <label className="block text-xs font-medium text-neutral-300">
        New password
        <input name="password" type="password" minLength={10} required autoComplete="new-password" className="mt-2 w-full rounded-md border border-neutral-700 bg-[#0d0f12] px-3 py-2 text-sm" />
      </label>
      <label className="mt-4 block text-xs font-medium text-neutral-300">
        Confirm password
        <input name="confirmation" type="password" minLength={10} required autoComplete="new-password" className="mt-2 w-full rounded-md border border-neutral-700 bg-[#0d0f12] px-3 py-2 text-sm" />
      </label>
      {error ? <p className="mt-4 text-sm text-red-400">{error}</p> : null}
      {message ? <p className="mt-4 text-sm text-emerald-400">{message}</p> : null}
      <button disabled={loading || Boolean(message)} className="mt-5 w-full rounded-md bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50">
        {loading ? "Updating..." : "Update password"}
      </button>
      <Link href="/login" className="mt-5 block text-center text-xs text-neutral-400 hover:text-white">Back to sign in</Link>
    </form>
  );
}
