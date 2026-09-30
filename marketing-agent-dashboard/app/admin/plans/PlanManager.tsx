"use client";

import { FormEvent, useState } from "react";
import { Pencil, Plus, X } from "lucide-react";

export interface AgentCatalogItem { key: string; name: string; }
export interface SubscriptionPlan {
  id: number;
  name: string;
  price: string;
  currency: string;
  duration_days: number;
  is_active: boolean;
  agent_keys: string[];
}

const EMPTY = { name: "", price: "", currency: "USD", duration_days: "30", agent_keys: [] as string[] };

export default function PlanManager({ initialPlans, agents }: { initialPlans: SubscriptionPlan[]; agents: AgentCatalogItem[] }) {
  const [plans, setPlans] = useState(initialPlans);
  const [draft, setDraft] = useState(EMPTY);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  function toggleAgent(key: string) {
    setDraft((current) => ({ ...current, agent_keys: current.agent_keys.includes(key) ? current.agent_keys.filter((item) => item !== key) : [...current.agent_keys, key] }));
  }

  function edit(plan: SubscriptionPlan) {
    setEditingId(plan.id);
    setDraft({ name: plan.name, price: plan.price, currency: plan.currency, duration_days: String(plan.duration_days), agent_keys: plan.agent_keys });
    setMessage("");
  }

  function clear() {
    setEditingId(null);
    setDraft(EMPTY);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    const response = await fetch(editingId ? `/api/admin/plans/${editingId}` : "/api/admin/plans", {
      method: editingId ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ...draft, price: Number(draft.price), duration_days: Number(draft.duration_days) }),
    });
    const payload = await response.json().catch(() => null);
    if (!response.ok) setMessage(payload?.detail ?? "Could not save plan.");
    else {
      setPlans((current) => editingId ? current.map((plan) => plan.id === payload.id ? payload : plan) : [payload, ...current]);
      clear();
      setMessage(editingId ? "Plan updated." : "Plan created.");
    }
    setBusy(false);
  }

  async function toggleStatus(plan: SubscriptionPlan) {
    setBusy(true);
    const response = await fetch(`/api/admin/plans/${plan.id}/status`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ is_active: !plan.is_active }) });
    const payload = await response.json().catch(() => null);
    if (response.ok) setPlans((current) => current.map((item) => item.id === payload.id ? payload : item));
    else setMessage(payload?.detail ?? "Could not update plan.");
    setBusy(false);
  }

  return (
    <div>
      <form onSubmit={submit} className="mt-7 border-y border-neutral-800 py-6">
        <div className="grid gap-4 md:grid-cols-4">
          <label className="text-xs text-neutral-400">Plan name<input required value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} className="mt-2 w-full rounded-md border border-neutral-700 bg-[#111316] px-3 py-2 text-sm text-white" /></label>
          <label className="text-xs text-neutral-400">Price<input required min="0" step="0.01" type="number" value={draft.price} onChange={(event) => setDraft({ ...draft, price: event.target.value })} className="mt-2 w-full rounded-md border border-neutral-700 bg-[#111316] px-3 py-2 text-sm text-white" /></label>
          <label className="text-xs text-neutral-400">Currency<input required maxLength={3} value={draft.currency} onChange={(event) => setDraft({ ...draft, currency: event.target.value.toUpperCase() })} className="mt-2 w-full rounded-md border border-neutral-700 bg-[#111316] px-3 py-2 text-sm uppercase text-white" /></label>
          <label className="text-xs text-neutral-400">Duration (days)<input required min="1" max="3650" type="number" value={draft.duration_days} onChange={(event) => setDraft({ ...draft, duration_days: event.target.value })} className="mt-2 w-full rounded-md border border-neutral-700 bg-[#111316] px-3 py-2 text-sm text-white" /></label>
        </div>
        <fieldset className="mt-5"><legend className="text-xs text-neutral-400">Included agents</legend><div className="mt-3 flex flex-wrap gap-x-5 gap-y-3">{agents.map((agent) => <label key={agent.key} className="inline-flex items-center gap-2 text-sm text-neutral-300"><input type="checkbox" checked={draft.agent_keys.includes(agent.key)} onChange={() => toggleAgent(agent.key)} className="h-4 w-4 accent-blue-600" />{agent.name}</label>)}</div></fieldset>
        <div className="mt-6 flex items-center gap-3"><button disabled={busy || draft.agent_keys.length === 0} className="inline-flex items-center gap-2 rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-500 disabled:opacity-40"><Plus size={16} aria-hidden="true" />{editingId ? "Save plan" : "Create plan"}</button>{editingId ? <button type="button" onClick={clear} className="inline-flex h-9 w-9 items-center justify-center rounded-md text-neutral-400 hover:bg-white/5 hover:text-white" title="Cancel editing"><X size={17} aria-hidden="true" /></button> : null}{message ? <p className="text-sm text-neutral-300">{message}</p> : null}</div>
      </form>

      <div className="mt-8 overflow-x-auto border border-neutral-800"><table className="min-w-full divide-y divide-neutral-800 text-sm"><thead className="bg-[#111316] text-left text-xs text-neutral-500"><tr><th className="px-4 py-3">Plan</th><th className="px-4 py-3">Price</th><th className="px-4 py-3">Duration</th><th className="px-4 py-3">Agents</th><th className="px-4 py-3">Status</th><th className="w-20 px-4 py-3"><span className="sr-only">Actions</span></th></tr></thead><tbody className="divide-y divide-neutral-800">{plans.map((plan) => <tr key={plan.id}><td className="px-4 py-3 font-medium text-white">{plan.name}</td><td className="px-4 py-3 text-neutral-300">{plan.currency} {Number(plan.price).toFixed(2)}</td><td className="px-4 py-3 text-neutral-300">{plan.duration_days} days</td><td className="max-w-md px-4 py-3 text-neutral-400">{plan.agent_keys.map((key) => agents.find((agent) => agent.key === key)?.name ?? key).join(", ")}</td><td className="px-4 py-3"><label className="inline-flex items-center gap-2 text-neutral-300"><input type="checkbox" checked={plan.is_active} disabled={busy} onChange={() => toggleStatus(plan)} className="h-4 w-4 accent-blue-600" />{plan.is_active ? "Active" : "Inactive"}</label></td><td className="px-4 py-3 text-right"><button type="button" title={`Edit ${plan.name}`} onClick={() => edit(plan)} className="inline-flex h-8 w-8 items-center justify-center rounded-md text-neutral-500 hover:bg-white/5 hover:text-white"><Pencil size={16} aria-hidden="true" /></button></td></tr>)}</tbody></table></div>
    </div>
  );
}
