"use client";

import { useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { SUBSCRIPTION_EXPIRED_MESSAGE } from "@/lib/subscriptionExpiry";

export default function SubscriptionExpiredDialog() {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const router = useRouter();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (dialog && !dialog.open) dialog.showModal();
  }, []);

  return (
    <dialog
      ref={dialogRef}
      role="alertdialog"
      aria-labelledby="subscription-expired-title"
      aria-describedby="subscription-expired-description"
      onClose={() => router.replace("/websites", { scroll: false })}
      className="w-11/12 max-w-sm rounded-xl border border-neutral-700 bg-neutral-900 p-6 text-neutral-100 shadow-xl backdrop:bg-black/70"
    >
      <h2 id="subscription-expired-title" className="text-lg font-semibold">
        {SUBSCRIPTION_EXPIRED_MESSAGE}
      </h2>
      <p id="subscription-expired-description" className="mt-2 text-sm text-neutral-300">
        Contact your administrator to restore access to your agents.
      </p>
      <form method="dialog" className="mt-6 flex justify-end">
        <button
          type="submit"
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500"
        >
          Close
        </button>
      </form>
    </dialog>
  );
}
