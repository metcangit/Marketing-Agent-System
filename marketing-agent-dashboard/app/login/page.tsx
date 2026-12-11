"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { isTwitterEmbedTarget } from "@/lib/sessionCookies";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setError("");
    const form = new FormData(event.currentTarget);
    const next = new URLSearchParams(window.location.search).get("next");
    const loginUrl = new URL("/api/auth/login", window.location.origin);
    if (window.self !== window.top && isTwitterEmbedTarget(next)) {
      loginUrl.searchParams.set("next", next);
    }
    const response = await fetch(loginUrl, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email: form.get("email"), password: form.get("password") }),
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      setError(payload?.detail ?? "Unable to sign in");
      setLoading(false);
      return;
    }
    if (isTwitterEmbedTarget(next)) {
      router.replace(next);
    } else {
      router.replace(["admin", "super_admin"].includes(payload.user.role) ? "/admin/users" : "/websites");
    }
    router.refresh();
  }

  return (
    <div className="mx-auto flex min-h-[80vh] max-w-sm items-center">
      <form onSubmit={submit} className="w-full rounded-lg border border-neutral-800 bg-[#14171b] p-6">
        <h1 className="text-lg font-semibold text-white">Sign in</h1>
        <p className="mt-1 text-sm text-neutral-400">Marketing Agent workspace</p>
        <label className="mt-6 block text-xs font-medium text-neutral-300">
          Email
          <input name="email" type="email" required autoComplete="email" className="mt-2 w-full rounded-md border border-neutral-700 bg-[#0d0f12] px-3 py-2 text-sm" />
        </label>
        <label className="mt-4 block text-xs font-medium text-neutral-300">
          Password
          <input name="password" type="password" required autoComplete="current-password" className="mt-2 w-full rounded-md border border-neutral-700 bg-[#0d0f12] px-3 py-2 text-sm" />
        </label>
        <div className="mt-3 text-right">
          <Link href="/forgot-password" className="text-xs text-blue-400 hover:text-blue-300">
            Forgot password?
          </Link>
        </div>
        {error ? <p className="mt-4 text-sm text-red-400">{error}</p> : null}
        <button disabled={loading} className="mt-6 w-full rounded-md bg-blue-600 px-3 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50">
          {loading ? "Signing in..." : "Sign in"}
        </button>
      </form>
    </div>
  );
}
