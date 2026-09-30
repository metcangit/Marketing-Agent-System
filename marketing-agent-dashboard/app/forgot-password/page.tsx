"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Mail } from "lucide-react";

export default function ForgotPasswordPage() {
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    const form = new FormData(event.currentTarget);
    const response = await fetch("/api/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: form.get("email") }),
    });
    const payload = await response.json().catch(() => null);
    setMessage(payload?.message ?? payload?.detail ?? "Unable to request a reset link.");
    setLoading(false);
  }

  return (
    <div className="mx-auto flex min-h-[80vh] max-w-sm items-center">
      <div className="w-full rounded-lg border border-neutral-800 bg-[#14171b] p-6">
        <Mail size={20} className="text-blue-400" aria-hidden="true" />
        <h1 className="mt-4 text-lg font-semibold text-white">Reset password</h1>
        <p className="mt-1 text-sm text-neutral-400">Enter the email address for your account.</p>
        <form onSubmit={submit} className="mt-6">
          <label className="block text-xs font-medium text-neutral-300">
            Email
            <input name="email" type="email" required autoComplete="email" className="mt-2 w-full rounded-md border border-neutral-700 bg-[#0d0f12] px-3 py-2 text-sm" />
          </label>
          <button disabled={loading} className="mt-5 w-full rounded-md bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50">
            {loading ? "Sending..." : "Send reset link"}
          </button>
        </form>
        {message ? <p className="mt-4 text-sm text-neutral-300">{message}</p> : null}
        <Link href="/login" className="mt-6 inline-flex items-center gap-2 text-xs text-neutral-400 hover:text-white">
          <ArrowLeft size={14} aria-hidden="true" /> Back to sign in
        </Link>
      </div>
    </div>
  );
}
