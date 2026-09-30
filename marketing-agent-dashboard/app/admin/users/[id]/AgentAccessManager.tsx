"use client";

import { useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import type { SubscriptionPlan } from "../../plans/PlanManager";

export interface AgentCatalogItem {
  key: string;
  name: string;
}

interface AgentUsage {
  total: number;
  last_30_days: number;
  last_used_at: string | null;
}

interface AgentAssignment {
  key: string;
  is_active: boolean;
  usage: AgentUsage;
}

interface SubscriptionHistory {
  id: number;
  plan_id: number | null;
  plan_name: string;
  price: string;
  currency: string;
  duration_days: number;
  agent_keys: string[];
  status: string;
  change_type: string;
  starts_at: string;
  expires_at: string;
  ended_at: string | null;
}

export interface ManagedUser {
  id: number;
  email: string;
  full_name: string;
  role: string;
  tenant_schema: string | null;
  is_active: boolean;
  agents: AgentAssignment[];
  current_subscription: SubscriptionHistory | null;
  subscription_history: SubscriptionHistory[];
}

export default function AgentAccessManager({ initialUser, catalog, plans }: { initialUser: ManagedUser; catalog: AgentCatalogItem[]; plans: SubscriptionPlan[] }) {
  const [user, setUser] = useState(initialUser);
  const [selectedPlanId, setSelectedPlanId] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  async function update(path: string, method: string, body?: object) {
    setBusy(`${method}:${path}`);
    setError("");
    const response = await fetch(path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) setError(payload?.detail ?? "Could not update tenant access.");
    else setUser(payload);
    setBusy("");
  }

  const assignmentByKey = new Map(user.agents.map((agent) => [agent.key, agent]));

  return (
    <div>
      <div className="flex items-center justify-between border-b border-neutral-800 py-5">
        <div>
          <h2 className="text-sm font-medium text-white">Tenant account</h2>
          <p className="mt-1 font-mono text-xs text-neutral-500">{user.tenant_schema}</p>
        </div>
        <label className="flex items-center gap-3 text-sm text-neutral-300">
          <span>{user.is_active ? "Active" : "Inactive"}</span>
          <input
            type="checkbox"
            checked={user.is_active}
            disabled={Boolean(busy)}
            onChange={() => update(`/api/admin/users/${user.id}/status`, "PATCH", { is_active: !user.is_active })}
            className="h-4 w-4 accent-blue-600"
          />
        </label>
      </div>

      {error ? <p className="mt-4 text-sm text-red-400">{error}</p> : null}
      <section className="border-b border-neutral-800 py-6">
        <div className="flex flex-wrap items-end justify-between gap-5">
          <div>
            <h2 className="text-sm font-medium text-white">Subscription</h2>
            {user.current_subscription ? (
              <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-neutral-400">
                <span className="font-medium text-neutral-200">{user.current_subscription.plan_name}</span>
                <span>{user.current_subscription.currency} {Number(user.current_subscription.price).toFixed(2)}</span>
                <span>{user.current_subscription.duration_days} days</span>
                <span className={user.current_subscription.status === "active" ? "text-emerald-400" : "text-red-400"}>{user.current_subscription.status}</span>
                <span>Ends {new Date(user.current_subscription.expires_at).toLocaleString()}</span>
              </div>
            ) : <p className="mt-1 text-sm text-neutral-500">No plan assigned</p>}
          </div>
          <div className="flex items-center gap-3">
            <select value={selectedPlanId} onChange={(event) => setSelectedPlanId(event.target.value)} className="rounded-md border border-neutral-700 bg-[#111316] px-3 py-2 text-sm text-white">
              <option value="">Choose plan</option>
              {plans.filter((plan) => plan.is_active).map((plan) => <option key={plan.id} value={plan.id}>{plan.name} · {plan.currency} {Number(plan.price).toFixed(2)} · {plan.duration_days} days</option>)}
            </select>
            <button type="button" disabled={!selectedPlanId || Boolean(busy)} onClick={() => update(`/api/admin/users/${user.id}/subscription`, "POST", { plan_id: Number(selectedPlanId) })} className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-40">{user.current_subscription ? "Change plan" : "Assign plan"}</button>
          </div>
        </div>
        {user.subscription_history.length ? <div className="mt-6 overflow-x-auto"><h3 className="mb-3 text-xs font-medium uppercase text-neutral-500">Plan history</h3><table className="min-w-full text-sm"><thead className="text-left text-xs text-neutral-600"><tr><th className="py-2 pr-4">Plan</th><th className="px-4 py-2">Change</th><th className="px-4 py-2">Price</th><th className="px-4 py-2">Started</th><th className="px-4 py-2">Ended / expires</th><th className="px-4 py-2">Status</th></tr></thead><tbody className="divide-y divide-neutral-800">{user.subscription_history.map((entry) => <tr key={entry.id}><td className="py-3 pr-4 text-white">{entry.plan_name}</td><td className="px-4 py-3 capitalize text-neutral-400">{entry.change_type}</td><td className="px-4 py-3 text-neutral-300">{entry.currency} {Number(entry.price).toFixed(2)}</td><td className="px-4 py-3 text-neutral-400">{new Date(entry.starts_at).toLocaleString()}</td><td className="px-4 py-3 text-neutral-400">{new Date(entry.ended_at ?? entry.expires_at).toLocaleString()}</td><td className="px-4 py-3 capitalize text-neutral-300">{entry.status}</td></tr>)}</tbody></table></div> : null}
      </section>
      <div className="mt-8 overflow-x-auto border border-neutral-800">
        <table className="min-w-full divide-y divide-neutral-800 text-sm">
          <thead className="bg-[#111316] text-left text-xs text-neutral-500">
            <tr><th className="px-4 py-3">Agent</th><th className="px-4 py-3">Assigned</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Last 30 days</th><th className="px-4 py-3">Lifetime</th><th className="px-4 py-3">Last used</th><th className="w-28 px-4 py-3"><span className="sr-only">Actions</span></th></tr>
          </thead>
          <tbody className="divide-y divide-neutral-800">
            {catalog.map((agent) => {
              const assignment = assignmentByKey.get(agent.key);
              const endpoint = `/api/admin/users/${user.id}/agents/${agent.key}`;
              return (
                <tr key={agent.key}>
                  <td className="px-4 py-3 font-medium text-white">{agent.name}</td>
                  <td className="px-4 py-3 text-neutral-300">{assignment ? "Yes" : "No"}</td>
                  <td className="px-4 py-3">
                    {assignment ? <label className="inline-flex items-center gap-2 text-neutral-300"><input type="checkbox" checked={assignment.is_active} disabled={Boolean(busy)} onChange={() => update(endpoint, "PATCH", { is_active: !assignment.is_active })} className="h-4 w-4 accent-blue-600" /><span>{assignment.is_active ? "Active" : "Inactive"}</span></label> : <span className="text-neutral-600">Not assigned</span>}
                  </td>
                  <td className="px-4 py-3 tabular-nums text-neutral-300">{assignment?.usage.last_30_days ?? 0}</td>
                  <td className="px-4 py-3 tabular-nums text-neutral-300">{assignment?.usage.total ?? 0}</td>
                  <td className="px-4 py-3 text-neutral-400">{assignment?.usage.last_used_at ? new Date(assignment.usage.last_used_at).toLocaleString() : "Never"}</td>
                  <td className="px-4 py-3 text-right">
                    {assignment ? <button type="button" title={`Remove ${agent.name}`} disabled={Boolean(busy)} onClick={() => update(endpoint, "DELETE")} className="inline-flex h-8 w-8 items-center justify-center rounded-md text-neutral-500 hover:bg-red-500/10 hover:text-red-400 disabled:opacity-40"><Trash2 size={16} aria-hidden="true" /></button> : <button type="button" title={`Assign ${agent.name}`} disabled={Boolean(busy)} onClick={() => update(endpoint, "PUT")} className="inline-flex h-8 items-center gap-2 rounded-md bg-blue-600 px-3 text-xs font-medium text-white hover:bg-blue-500 disabled:opacity-40"><Plus size={14} aria-hidden="true" /> Assign</button>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
