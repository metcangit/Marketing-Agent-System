import { apiGet } from "@/lib/backend";
import PlanManager, { AgentCatalogItem, SubscriptionPlan } from "./PlanManager";

export const dynamic = "force-dynamic";

export default async function PlansPage() {
  const [plans, agents] = await Promise.all([
    apiGet<SubscriptionPlan[]>("/admin/plans"),
    apiGet<AgentCatalogItem[]>("/admin/agents"),
  ]);
  return (
    <div>
      <h1 className="text-lg font-semibold text-white">Subscription plans</h1>
      <p className="mt-1 text-sm text-neutral-400">Pricing, duration, and included agents.</p>
      <PlanManager initialPlans={plans} agents={agents} />
    </div>
  );
}
