"use client";

import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";

export default function LogoutButton() {
  const router = useRouter();
  async function logout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.replace("/login");
    router.refresh();
  }
  return (
    <button onClick={logout} title="Sign out" className="flex w-full items-center gap-2 text-xs text-neutral-400 hover:text-white">
      <LogOut size={15} aria-hidden="true" />
      Sign out
    </button>
  );
}
