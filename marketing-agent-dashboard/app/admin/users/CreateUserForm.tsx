"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

export default function CreateUserForm() {
  const router = useRouter();
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setLoading(true);
    setMessage("");
    const form = event.currentTarget;
    const data = new FormData(form);
    const response = await fetch("/api/admin/users", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        full_name: data.get("full_name"),
        email: data.get("email"),
        password: data.get("password"),
      }),
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
      setMessage(payload?.detail ?? "Could not create user");
      setLoading(false);
      return;
    }
    form.reset();
    setMessage("User and tenant schema created.");
    setLoading(false);
    router.refresh();
  }

  return (
    <form onSubmit={submit} className="grid gap-4 border-b border-neutral-800 pb-8 md:grid-cols-4 md:items-end">
      <label className="text-xs text-neutral-400">Full name<input name="full_name" required className="mt-2 w-full rounded-md border border-neutral-700 bg-[#111316] px-3 py-2 text-sm text-white" /></label>
      <label className="text-xs text-neutral-400">Email<input name="email" type="email" required className="mt-2 w-full rounded-md border border-neutral-700 bg-[#111316] px-3 py-2 text-sm text-white" /></label>
      <label className="text-xs text-neutral-400">Temporary password<input name="password" type="password" minLength={10} required className="mt-2 w-full rounded-md border border-neutral-700 bg-[#111316] px-3 py-2 text-sm text-white" /></label>
      <button disabled={loading} className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-50">{loading ? "Creating..." : "Create user"}</button>
      {message ? <p className="text-sm text-neutral-300 md:col-span-4">{message}</p> : null}
    </form>
  );
}
