"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import { useEffect, useMemo, useRef, useState } from "react";
import {
  AtSign,
  Database,
  ExternalLink,
  LayoutDashboard,
  Mail,
  MessageSquareText,
  Play,
  RefreshCw,
  Settings,
  Square,
  X,
} from "lucide-react";
import IntegrationCredentialsForm from "@/components/IntegrationCredentialsForm";

type ActivityType = "dm" | "comment" | "mention";
type View = "overview" | ActivityType | "settings";

interface TwitterActivityItem {
  id: number;
  event_id: string;
  activity_type: ActivityType;
  author_id: string | null;
  author_username: string | null;
  text: string;
  status: string;
  intent: string | null;
  intent_confidence: number | null;
  awb_number: string | null;
  courier: string | null;
  tracking_status: string | null;
  tracking_json: Record<string, unknown> | unknown[] | null;
  tracking_error: string | null;
  analyzed_at: string | null;
  occurred_at: string | null;
  stored_at: string;
}

interface TwitterAgentStatus {
  running: boolean;
  website_id: number | null;
  username: string | null;
  started_at: string | null;
  last_polled_at: string | null;
  last_error: string | null;
  items_stored: number;
  poll_interval_seconds: number;
  mode: string;
}

interface ShipmentEvent {
  at: string;
  location: string;
  description: string;
}

interface ShipmentDetails {
  data_source?: string;
  awb_number: string;
  courier: string;
  status: string;
  service: string;
  origin: string;
  destination: string;
  booked_at: string;
  estimated_delivery: string;
  delivered_at: string | null;
  recipient: string;
  events: ShipmentEvent[];
}

function isShipmentDetails(value: unknown): value is ShipmentDetails {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const details = value as Record<string, unknown>;
  return typeof details.awb_number === "string" && typeof details.status === "string"
    && Array.isArray(details.events);
}

function formatDate(value: string | null | undefined) {
  if (!value) return "Not available";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

const navigation = [
  { id: "overview" as const, label: "Overview", icon: LayoutDashboard },
  { id: "dm" as const, label: "DMs", icon: Mail },
  { id: "comment" as const, label: "Comments", icon: MessageSquareText },
  { id: "mention" as const, label: "Mentions", icon: AtSign },
  { id: "settings" as const, label: "Settings", icon: Settings },
];

function formatAge(value: string | null) {
  if (!value) return "Recently stored";
  const seconds = Math.max(0, Math.floor((Date.now() - new Date(value).getTime()) / 1000));
  if (seconds < 60) return "Just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

function initials(activity: TwitterActivityItem) {
  const value = activity.author_username || activity.author_id || "X";
  return value.slice(0, 2).toUpperCase();
}

function activityTitle(activity: TwitterActivityItem) {
  const author = activity.author_username
    ? `@${activity.author_username}`
    : activity.author_id
      ? `X user ${activity.author_id.slice(-6)}`
      : "An X user";
  if (activity.activity_type === "dm") return `${author} sent a DM`;
  if (activity.activity_type === "comment") return `${author} replied to your post`;
  return `${author} mentioned you`;
}

function formatIntent(value: string | null) {
  if (!value) return null;
  return value.replaceAll("_", " ").replace(/^\w/, (letter) => letter.toUpperCase());
}

async function readJson(response: Response) {
  const text = await response.text();
  if (!text) return {};
  try {
    return JSON.parse(text);
  } catch {
    return { detail: text };
  }
}

export default function TwitterWorkspace({
  websiteId,
  initialActivities,
  embedded,
}: {
  websiteId: number;
  initialActivities: TwitterActivityItem[];
  embedded: boolean;
}) {
  const [view, setView] = useState<View>("overview");
  const [activities, setActivities] = useState(initialActivities);
  const [agentStatus, setAgentStatus] = useState<TwitterAgentStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [refreshingTracking, setRefreshingTracking] = useState(false);
  const [trackingRefreshError, setTrackingRefreshError] = useState<string | null>(null);
  const pollingErrorShown = useRef(false);

  useEffect(() => {
    if (!error) return;
    const timeout = window.setTimeout(() => setError(null), 3000);
    return () => window.clearTimeout(timeout);
  }, [error]);

  useEffect(() => {
    if (!trackingRefreshError) return;
    const timeout = window.setTimeout(() => setTrackingRefreshError(null), 3000);
    return () => window.clearTimeout(timeout);
  }, [trackingRefreshError]);

  useEffect(() => {
    let active = true;

    async function refresh() {
      try {
        const [statusResponse, activitiesResponse] = await Promise.all([
          fetchAgentApi(`/api/websites/${websiteId}/twitter-agent`, { cache: "no-store" }),
          fetchAgentApi(`/api/websites/${websiteId}/twitter-activities`, { cache: "no-store" }),
        ]);
        const [statusData, activitiesData] = await Promise.all([
          readJson(statusResponse),
          readJson(activitiesResponse),
        ]);
        if (!statusResponse.ok) {
          throw new Error(
            typeof statusData.detail === "string" ? statusData.detail : "Could not load monitor status"
          );
        }
        if (!activitiesResponse.ok) {
          throw new Error(
            typeof activitiesData.detail === "string" ? activitiesData.detail : "Could not load activity"
          );
        }
        if (active) {
          setAgentStatus(statusData as TwitterAgentStatus);
          setActivities(activitiesData as TwitterActivityItem[]);
          setError(null);
          pollingErrorShown.current = false;
        }
      } catch (refreshError) {
        if (active) {
          if (!pollingErrorShown.current) {
            setError(refreshError instanceof Error ? refreshError.message : "Could not refresh X activity");
            pollingErrorShown.current = true;
          }
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    void refresh();
    const interval = window.setInterval(refresh, 5000);
    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, [websiteId]);

  async function toggleMonitor() {
    const action = agentStatus?.running ? "stop" : "start";
    setLoading(true);
    setError(null);
    try {
      const response = await fetchAgentApi(`/api/websites/${websiteId}/twitter-agent?action=${action}`, {
        method: "POST",
      });
      const data = await readJson(response);
      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string" ? data.detail : `Could not ${action} the X monitor`
        );
      }
      setAgentStatus(data as TwitterAgentStatus);
    } catch (toggleError) {
      setError(toggleError instanceof Error ? toggleError.message : "Could not update the X monitor");
    } finally {
      setLoading(false);
    }
  }

  async function refreshTracking(activityId: number) {
    setRefreshingTracking(true);
    setTrackingRefreshError(null);
    try {
      const response = await fetchAgentApi(
        `/api/websites/${websiteId}/twitter-activities/${activityId}/refresh-tracking`,
        { method: "POST" }
      );
      const data = await readJson(response);
      if (!response.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : "Tracking lookup failed");
      }
      setActivities((current) => current.map((item) => item.id === activityId ? data as TwitterActivityItem : item));
    } catch (refreshError) {
      setTrackingRefreshError(refreshError instanceof Error ? refreshError.message : "Tracking lookup failed");
    } finally {
      setRefreshingTracking(false);
    }
  }

  const counts = useMemo(
    () => ({
      dm: activities.filter((activity) => activity.activity_type === "dm").length,
      comment: activities.filter((activity) => activity.activity_type === "comment").length,
      mention: activities.filter((activity) => activity.activity_type === "mention").length,
    }),
    [activities]
  );
  const visibleActivities =
    view === "overview" || view === "settings"
      ? activities
      : activities.filter((activity) => activity.activity_type === view);
  const selectedActivity = activities.find((activity) => activity.id === selectedId) ?? null;
  const shipment = selectedActivity && isShipmentDetails(selectedActivity.tracking_json)
    ? selectedActivity.tracking_json
    : null;
  const title = navigation.find((item) => item.id === view)?.label || "Overview";

  return (
    <div className={`grid min-h-[680px] gap-6 ${embedded ? "" : "lg:grid-cols-[220px_minmax(0,1fr)]"}`}>
      <aside className="rounded-lg border border-neutral-200 bg-white p-4 dark:border-neutral-800 dark:bg-neutral-950">
        <div className="flex h-full flex-col">
          <div className="px-3 py-3 text-lg font-semibold text-neutral-950 dark:text-neutral-100">
            X Agent
          </div>
          <nav className={`mt-3 flex gap-2 overflow-x-auto ${embedded ? "" : "lg:flex-col lg:overflow-visible"}`}>
            {navigation.map((item) => {
              const Icon = item.icon;
              const selected = view === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setView(item.id)}
                  className={`flex min-h-11 shrink-0 items-center gap-3 rounded-md px-3 text-sm font-medium transition-colors ${embedded ? "" : "lg:w-full"} ${
                    selected
                      ? "bg-sky-50 text-sky-700 dark:bg-sky-950 dark:text-sky-300"
                      : "text-neutral-600 hover:bg-neutral-100 dark:text-neutral-400 dark:hover:bg-neutral-900"
                  }`}
                >
                  <Icon size={18} aria-hidden="true" />
                  {item.label}
                </button>
              );
            })}
          </nav>
          {!embedded && <div className="mt-auto hidden px-3 pb-2 pt-8 text-xs leading-5 text-neutral-400 lg:block">
            Read-only mode
            <br />
            No automatic replies
          </div>}
        </div>
      </aside>

      <main className="min-w-0">
        <header className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold text-neutral-950 dark:text-neutral-100">{title}</h1>
            <p className="mt-1 text-sm text-neutral-500">
              {agentStatus?.username ? `Connected as @${agentStatus.username}` : "X activity monitor"}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <div
              className={`flex h-10 items-center gap-2 rounded-md px-3 text-sm font-medium ${
                agentStatus?.running
                  ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300"
                  : "bg-neutral-100 text-neutral-600 dark:bg-neutral-900 dark:text-neutral-400"
              }`}
            >
              <span
                className={`h-2 w-2 rounded-full ${agentStatus?.running ? "bg-emerald-500" : "bg-neutral-400"}`}
              />
              {agentStatus?.running ? "Monitor active" : "Monitor stopped"}
            </div>
            <button
              type="button"
              title={agentStatus?.running ? "Stop monitor" : "Start monitor"}
              aria-label={agentStatus?.running ? "Stop monitor" : "Start monitor"}
              onClick={toggleMonitor}
              disabled={loading}
              className="grid h-10 w-10 place-items-center rounded-md border border-neutral-200 bg-white text-neutral-700 hover:bg-neutral-50 disabled:opacity-50 dark:border-neutral-800 dark:bg-neutral-950 dark:text-neutral-300 dark:hover:bg-neutral-900"
            >
              {agentStatus?.running ? <Square size={16} /> : <Play size={17} />}
            </button>
          </div>
        </header>

        {error && (
          <div className="mt-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950 dark:text-red-300">
            {error}
          </div>
        )}

        {view === "settings" ? (
          <section className="mt-6 border-t border-neutral-200 py-6 dark:border-neutral-800">
            <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">Monitor behavior</h2>
            <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-neutral-500">Mode</dt>
                <dd className="mt-1 font-medium text-neutral-900 dark:text-neutral-100">Read and store only</dd>
              </div>
              <div>
                <dt className="text-neutral-500">Polling interval</dt>
                <dd className="mt-1 font-medium text-neutral-900 dark:text-neutral-100">
                  Every {agentStatus?.poll_interval_seconds || 65} seconds
                </dd>
              </div>
              <div>
                <dt className="text-neutral-500">Last sync</dt>
                <dd className="mt-1 font-medium text-neutral-900 dark:text-neutral-100">
                  {agentStatus?.last_polled_at ? formatAge(agentStatus.last_polled_at) : "Not synced yet"}
                </dd>
              </div>
              <div>
                <dt className="text-neutral-500">Automatic replies</dt>
                <dd className="mt-1 font-medium text-neutral-900 dark:text-neutral-100">Disabled</dd>
              </div>
            </dl>
            <IntegrationCredentialsForm provider="twitter" />
          </section>
        ) : (
          <>
            <section className="mt-6 grid grid-cols-2 gap-3 xl:grid-cols-4">
              {[
                { label: "DMs stored", value: counts.dm },
                { label: "Comments", value: counts.comment },
                { label: "Mentions found", value: counts.mention },
                { label: "Total stored", value: activities.length },
              ].map((stat) => (
                <div
                  key={stat.label}
                  className="rounded-lg border border-neutral-200 bg-white p-5 dark:border-neutral-800 dark:bg-neutral-950"
                >
                  <div className="text-sm text-neutral-500 dark:text-neutral-400">{stat.label}</div>
                  <div className="mt-2 text-3xl font-semibold text-neutral-950 dark:text-neutral-100">
                    {stat.value}
                  </div>
                </div>
              ))}
            </section>

            <section className="mt-5 rounded-lg border border-neutral-200 bg-white dark:border-neutral-800 dark:bg-neutral-950">
              <div className="flex items-center justify-between border-b border-neutral-200 px-5 py-4 dark:border-neutral-800">
                <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
                  {view === "overview" ? "Recent X activity" : title}
                </h2>
                <span className="flex items-center gap-1.5 text-xs text-neutral-400">
                  <Database size={14} /> Stored only
                </span>
              </div>
              <div className="divide-y divide-neutral-100 dark:divide-neutral-900">
                {visibleActivities.map((activity) => (
                  <article key={activity.id} className="flex items-start gap-3 px-5 py-4">
                    <div className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-sky-100 text-xs font-semibold text-sky-700 dark:bg-sky-950 dark:text-sky-300">
                      {initials(activity)}
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
                        <button
                          type="button"
                          onClick={() => setSelectedId(activity.id)}
                          className="truncate text-left text-sm font-medium text-neutral-900 hover:text-blue-300 dark:text-neutral-100"
                        >
                          {activityTitle(activity)}
                        </button>
                        <span className="w-fit rounded-full bg-neutral-100 px-2 py-1 text-[11px] font-medium text-neutral-600 dark:bg-neutral-900 dark:text-neutral-400">
                          Stored
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-sm text-neutral-600 dark:text-neutral-400">
                        {activity.text}
                      </p>
                      {(activity.intent || activity.awb_number) && (
                        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
                          {activity.intent && (
                            <span className="rounded-md bg-blue-500/10 px-2 py-1 font-medium text-blue-300">
                              Intent: {formatIntent(activity.intent)}
                              {activity.intent_confidence !== null &&
                                ` (${Math.round(activity.intent_confidence * 100)}%)`}
                            </span>
                          )}
                          {activity.awb_number && (
                            <span className="rounded-md bg-neutral-800 px-2 py-1 font-medium text-neutral-300">
                              AWB: {activity.awb_number}
                            </span>
                          )}
                          {activity.courier && (
                            <span className="rounded-md bg-neutral-800 px-2 py-1 font-medium capitalize text-neutral-300">
                              {activity.courier}
                            </span>
                          )}
                          {activity.tracking_status && (
                            <span className="rounded-md bg-emerald-500/10 px-2 py-1 font-medium text-emerald-300">
                              {activity.tracking_json && !Array.isArray(activity.tracking_json)
                                && activity.tracking_json.data_source === "sample" ? "Sample: " : ""}
                              {activity.tracking_status}
                            </span>
                          )}
                        </div>
                      )}
                      {activity.tracking_error && (
                        <p className="mt-2 text-xs text-amber-400">{activity.tracking_error}</p>
                      )}
                      <p className="mt-1 text-xs text-neutral-400">
                        {formatAge(activity.occurred_at || activity.stored_at)}
                      </p>
                      <button
                        type="button"
                        onClick={() => setSelectedId(activity.id)}
                        className="mt-2 inline-flex items-center gap-1 text-xs font-medium text-blue-300 hover:text-blue-200"
                      >
                        View details <ExternalLink size={13} aria-hidden="true" />
                      </button>
                    </div>
                  </article>
                ))}
                {visibleActivities.length === 0 && (
                  <div className="px-5 py-16 text-center text-sm text-neutral-400">
                    No {view === "overview" ? "X activity" : title.toLowerCase()} stored yet.
                  </div>
                )}
              </div>
            </section>
          </>
        )}
      </main>
      {selectedActivity && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4" onClick={() => setSelectedId(null)}>
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="x-activity-title"
            onClick={(event) => event.stopPropagation()}
            className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-lg border border-neutral-700 bg-[#17191d] p-5 text-neutral-100 shadow-xl sm:p-6"
          >
            <div className="flex items-start justify-between gap-4">
              <div className="min-w-0">
                <h2 id="x-activity-title" className="text-lg font-semibold">{activityTitle(selectedActivity)}</h2>
                <p className="mt-1 text-xs text-neutral-400">{formatDate(selectedActivity.occurred_at || selectedActivity.stored_at)}</p>
              </div>
              <button type="button" onClick={() => setSelectedId(null)} aria-label="Close details" title="Close details" className="grid h-9 w-9 shrink-0 place-items-center rounded-md hover:bg-neutral-800">
                <X size={18} />
              </button>
            </div>

            <div className="mt-5 border-t border-neutral-700 pt-5">
              <h3 className="text-xs font-semibold uppercase text-neutral-400">Message</h3>
              <p className="mt-2 whitespace-pre-wrap text-sm leading-6">{selectedActivity.text}</p>
            </div>

            <dl className="mt-5 grid gap-4 border-t border-neutral-700 pt-5 text-sm sm:grid-cols-2">
              <div><dt className="text-neutral-400">Intent</dt><dd className="mt-1 font-medium">{formatIntent(selectedActivity.intent) || "Not analyzed"}</dd></div>
              <div><dt className="text-neutral-400">Confidence</dt><dd className="mt-1 font-medium">{selectedActivity.intent_confidence === null ? "Not available" : `${Math.round(selectedActivity.intent_confidence * 100)}%`}</dd></div>
              <div><dt className="text-neutral-400">AWB number</dt><dd className="mt-1 font-medium">{selectedActivity.awb_number || "None found"}</dd></div>
              <div><dt className="text-neutral-400">Courier</dt><dd className="mt-1 font-medium">{selectedActivity.courier || "Not identified"}</dd></div>
            </dl>

            {selectedActivity.awb_number && (
              <button
                type="button"
                onClick={() => refreshTracking(selectedActivity.id)}
                disabled={refreshingTracking}
                className="mt-5 inline-flex items-center gap-2 rounded-md border border-neutral-600 px-3 py-2 text-sm font-medium hover:bg-neutral-800 disabled:opacity-50"
              >
                <RefreshCw size={15} aria-hidden="true" />
                {refreshingTracking ? "Checking shipment..." : "Refresh tracking"}
              </button>
            )}
            {trackingRefreshError && <p className="mt-3 text-sm text-red-300">{trackingRefreshError}</p>}

            {shipment && (
              <div className="mt-6 border-t border-neutral-700 pt-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold">Shipment {shipment.awb_number}</h3>
                  <span className="rounded-md bg-blue-500/15 px-2 py-1 text-xs font-medium text-blue-300">
                    {shipment.data_source === "sample" ? "Sample: " : ""}{shipment.status}
                  </span>
                </div>
                <dl className="mt-4 grid gap-4 text-sm sm:grid-cols-2">
                  <div><dt className="text-neutral-400">Service</dt><dd className="mt-1">{shipment.service}</dd></div>
                  <div><dt className="text-neutral-400">Recipient</dt><dd className="mt-1">{shipment.recipient}</dd></div>
                  <div><dt className="text-neutral-400">Origin</dt><dd className="mt-1">{shipment.origin}</dd></div>
                  <div><dt className="text-neutral-400">Destination</dt><dd className="mt-1">{shipment.destination}</dd></div>
                  <div><dt className="text-neutral-400">Booked</dt><dd className="mt-1">{formatDate(shipment.booked_at)}</dd></div>
                  <div><dt className="text-neutral-400">Estimated delivery</dt><dd className="mt-1">{formatDate(shipment.estimated_delivery)}</dd></div>
                  {shipment.delivered_at && <div><dt className="text-neutral-400">Delivered</dt><dd className="mt-1">{formatDate(shipment.delivered_at)}</dd></div>}
                </dl>
                <h4 className="mt-6 text-sm font-semibold">Tracking history</h4>
                <ol className="mt-3 divide-y divide-neutral-700 border-t border-neutral-700">
                  {shipment.events.map((event, index) => (
                    <li key={`${event.at}-${index}`} className="py-3">
                      <p className="text-sm font-medium">{event.description}</p>
                      <p className="mt-1 text-xs text-neutral-400">{event.location} · {formatDate(event.at)}</p>
                    </li>
                  ))}
                </ol>
                {shipment.data_source === "sample" && (
                  <p className="mt-3 text-xs text-amber-300">
                    Demo data only. This is not a live courier update.
                  </p>
                )}
              </div>
            )}
            {selectedActivity.tracking_error && <p className="mt-5 border-t border-neutral-700 pt-5 text-sm text-amber-300">{selectedActivity.tracking_error}</p>}
          </section>
        </div>
      )}
    </div>
  );
}
