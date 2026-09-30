import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { apiGet } from "@/lib/backend";
import AgentAccessManager, { AgentCatalogItem, ManagedUser } from "./AgentAccessManager";
import type { SubscriptionPlan } from "../../plans/PlanManager";

export const dynamic = "force-dynamic";

export default async function ManageTenantPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const [user, catalog, plans] = await Promise.all([
    apiGet<ManagedUser>(`/admin/users/${id}`),
    apiGet<AgentCatalogItem[]>("/admin/agents"),
    apiGet<SubscriptionPlan[]>("/admin/plans"),
  ]);

  return (
    <div>
      <Link href="/admin/users" className="inline-flex items-center gap-2 text-sm text-neutral-400 hover:text-white">
        <ArrowLeft size={16} aria-hidden="true" /> Users
      </Link>
      <div className="mt-6 border-b border-neutral-800 pb-6">
        <h1 className="text-lg font-semibold text-white">{user.full_name}</h1>
        <p className="mt-1 text-sm text-neutral-400">{user.email}</p>
      </div>
      <AgentAccessManager initialUser={user} catalog={catalog} plans={plans} />
    </div>
  );
}
