"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import { useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import AgentIntroCard from "@/components/AgentIntroCard";
import AuditProgressAnimation from "@/components/AuditProgressAnimation";
import IntegrationCredentialsForm from "@/components/IntegrationCredentialsForm";

const INSTAGRAM_AUDIT_CHECKS = [
  "Profile basics and account reach",
  "Last full month posts and engagement",
  "Comment quality and risky language",
  "Last full month direct messages that need replies",
  "Suggested replies for public and private responses",
  "Moderation actions for comments that should be hidden",
];

interface InstagramPost {
  id?: string;
  caption?: string;
  permalink?: string;
  media_type?: string;
  media_url?: string;
  thumbnail_url?: string;
  preview_url?: string;
  children?: Array<{
    id?: string;
    media_type?: string;
    media_url?: string;
    thumbnail_url?: string;
  }>;
  timestamp?: string;
  like_count?: number;
  comments_count?: number;
  caption_length?: number;
  needs_caption_work?: boolean;
  in_audit_period?: boolean;
}

interface InstagramComment {
  id?: string;
  post_id?: string;
  post_permalink?: string;
  username?: string;
  text?: string;
  timestamp?: string;
  like_count?: number;
  hidden?: boolean;
  flagged?: boolean;
  reason?: string | null;
  suggested_reply?: string;
}

interface InstagramMessage {
  conversation_id?: string;
  message_id?: string;
  from?: { id?: string; name?: string };
  text?: string;
  needs_reply?: boolean;
  suggested_reply?: string;
}

interface InstagramReport {
  score?: number;
  account?: {
    username?: string;
    name?: string;
    biography?: string;
    followers_count?: number;
    follows_count?: number;
    media_count?: number;
  } | null;
  summary?: {
    posts_checked?: number;
    comments_checked?: number;
    messages_checked?: number;
    flagged_comments?: number;
    messages_needing_reply?: number;
    total_likes?: number;
    total_post_comments?: number;
    average_likes_per_post?: number;
    average_comments_per_post?: number;
  };
  audit_period?: {
    label?: string;
    start_date?: string;
    end_date?: string;
  };
  priority_actions?: string[];
  issues?: Array<{ type: string; severity: string; detail: string }>;
}

interface InstagramAuditItem {
  id: number;
  website_id?: number;
  instagram_account_id: string | null;
  status: string;
  score: number | null;
  report_json?: InstagramReport | null;
  posts_json?: InstagramPost[] | null;
  comments_json?: InstagramComment[] | null;
  messages_json?: InstagramMessage[] | null;
  flagged_comments_json?: InstagramComment[] | null;
  started_at: string;
  completed_at: string | null;
}

const DATE_FORMATTER = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "short",
  timeStyle: "medium",
  timeZone: "Asia/Kolkata",
});

function formatDate(value: string) {
  return DATE_FORMATTER.format(new Date(value));
}

function scoreColor(score: number | null | undefined) {
  if (score === null || score === undefined) return "text-neutral-400";
  if (score >= 80) return "text-emerald-600";
  if (score >= 50) return "text-amber-600";
  return "text-red-600";
}

export default function InstagramAuditWorkspace({
  websiteId,
  siteUrl,
  clientName,
  cmsType,
  connectionStatus,
  initialAudits,
}: {
  websiteId: number;
  siteUrl: string;
  clientName: string;
  cmsType: string;
  connectionStatus: string;
  initialAudits: InstagramAuditItem[];
}) {
  const [audits, setAudits] = useState<InstagramAuditItem[]>(initialAudits);
  const [selectedId, setSelectedId] = useState<number | null>(initialAudits[0]?.id ?? null);
  const [accountId, setAccountId] = useState(initialAudits[0]?.instagram_account_id ?? "");
  const [starting, setStarting] = useState(false);
  const [actionStatus, setActionStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const selected = audits.find((audit) => audit.id === selectedId) ?? null;

  useEffect(() => {
    const inFlight = initialAudits.find(
      (audit) => audit.status === "pending" || audit.status === "running"
    );
    if (inFlight) pollAudit(inFlight.id);
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function pollAudit(id: number) {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      const res = await fetchAgentApi(`/api/instagram-audits/${id}`);
      if (!res.ok) return;
      const data = (await res.json()) as InstagramAuditItem;
      setAudits((prev) => {
        const exists = prev.some((audit) => audit.id === data.id);
        return exists ? prev.map((audit) => (audit.id === data.id ? data : audit)) : [data, ...prev];
      });
      if (data.status === "complete" || data.status === "failed") {
        if (pollRef.current) clearInterval(pollRef.current);
      }
    }, 2000);
  }

  async function startAudit() {
    setStarting(true);
    setError(null);
    setActionStatus(null);
    try {
      const res = await fetchAgentApi(`/api/websites/${websiteId}/instagram-audit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ instagram_account_id: accountId }),
      });
      const data = (await res.json()) as InstagramAuditItem | { detail?: string };
      if (!res.ok) {
        throw new Error("detail" in data && data.detail ? data.detail : "Failed to start Instagram audit");
      }
      const audit = data as InstagramAuditItem;
      setAudits((prev) => [audit, ...prev]);
      setSelectedId(audit.id);
      pollAudit(audit.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setStarting(false);
    }
  }

  async function sendReply(message: InstagramMessage) {
    const recipientId = message.from?.id;
    const reply = message.suggested_reply;
    if (!recipientId || !reply) return;
    setActionStatus("Sending reply...");
    const res = await fetchAgentApi("/api/instagram-audits/reply", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ recipient_id: recipientId, message: reply }),
    });
    setActionStatus(res.ok ? "Reply sent." : "Reply failed. Check Instagram permissions.");
  }

  async function hideComment(comment: InstagramComment) {
    if (!comment.id) return;
    setActionStatus("Flagging comment...");
    const res = await fetchAgentApi("/api/instagram-audits/flag-comment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ comment_id: comment.id, hide: true }),
    });
    setActionStatus(res.ok ? "Comment hidden on Instagram." : "Could not hide comment. Check permissions.");
  }

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-[340px_1fr]">
      <div className="flex flex-col gap-4">
        <AgentIntroCard
          siteUrl={siteUrl}
          clientName={clientName}
          cmsType={cmsType}
          connectionStatus={connectionStatus}
          agentTitle="Instagram Account Audit"
          agentDescription="Checks last full month posts, captions, messages, and comment safety for the selected Instagram professional account."
          checks={INSTAGRAM_AUDIT_CHECKS}
        />

        <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-5 dark:border-neutral-800 dark:bg-[#181818]">
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">Instagram connection</h2>
          <IntegrationCredentialsForm provider="instagram" />
        </div>

        <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-5 dark:border-neutral-800 dark:bg-[#181818]">
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">
            Start Instagram Audit
          </h2>
          <label className="mt-4 flex flex-col gap-1 text-xs font-medium text-neutral-500 dark:text-neutral-400">
            Instagram account ID
            <input
              value={accountId}
              onChange={(event) => setAccountId(event.target.value)}
              placeholder="Numeric ID, usually starts with 178"
              className="rounded-md border border-neutral-300 bg-white px-3 py-2 text-sm text-neutral-900 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
            />
          </label>
          <button
            onClick={startAudit}
            disabled={starting}
            className="mt-4 w-full rounded-md bg-neutral-900 px-3 py-2 text-sm font-medium text-white hover:bg-neutral-700 disabled:opacity-50 dark:bg-neutral-100 dark:text-neutral-950 dark:hover:bg-neutral-300"
          >
            {starting ? "Starting..." : "Start Instagram Audit"}
          </button>
          {error && <p className="mt-2 text-xs text-red-500">{error}</p>}
          {actionStatus && <p className="mt-2 text-xs text-neutral-500">{actionStatus}</p>}
        </div>

        <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-5 dark:border-neutral-800 dark:bg-[#181818]">
          <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">History</h2>
          <div className="mt-3 flex flex-col gap-1">
            {audits.map((audit) => (
              <button
                key={audit.id}
                onClick={() => setSelectedId(audit.id)}
                className={`rounded-md px-3 py-2 text-left text-xs ${
                  audit.id === selectedId
                    ? "bg-neutral-900 text-white dark:bg-neutral-100 dark:text-neutral-950"
                    : "text-neutral-700 hover:bg-neutral-100 dark:text-neutral-300 dark:hover:bg-neutral-900"
                }`}
              >
                <div className="font-medium">
                  {audit.status}
                  {audit.score !== null ? ` · ${audit.score}` : ""}
                </div>
                <div className={audit.id === selectedId ? "text-neutral-300 dark:text-neutral-600" : "text-neutral-400"}>
                  {formatDate(audit.started_at)}
                </div>
              </button>
            ))}
            {audits.length === 0 && (
              <p className="px-3 py-4 text-center text-xs text-neutral-400">No Instagram audits yet.</p>
            )}
          </div>
        </div>
      </div>

      <div>
        {!selected ? (
          <EmptyState />
        ) : selected.status === "pending" || selected.status === "running" ? (
          <AuditProgressAnimation status={selected.status} />
        ) : selected.status === "failed" ? (
          <AuditProgressAnimation status="failed" />
        ) : (
          <InstagramReportView audit={selected} onReply={sendReply} onHideComment={hideComment} />
        )}
      </div>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="rounded-lg border border-dashed border-neutral-300 p-8 text-sm text-neutral-400 dark:border-neutral-800">
      Start an Instagram audit to review posts, DMs, and comment safety.
    </div>
  );
}

function InstagramReportView({
  audit,
  onReply,
  onHideComment,
}: {
  audit: InstagramAuditItem;
  onReply: (message: InstagramMessage) => void;
  onHideComment: (comment: InstagramComment) => void;
}) {
  const report = audit.report_json;
  const posts = audit.posts_json ?? [];
  const comments = audit.comments_json ?? [];
  const messages = (audit.messages_json ?? []).filter((message) => message.needs_reply);
  const flaggedComments = audit.flagged_comments_json ?? [];
  const setupIssues = report?.issues?.filter((issue) =>
    ["instagram_account_missing", "instagram_account_invalid", "instagram_api_unavailable"].includes(issue.type)
  ) ?? [];

  return (
    <div className="flex flex-col gap-6">
      {setupIssues.length > 0 && (
        <div className="rounded-lg border border-red-200 bg-red-50 p-5 text-sm text-red-700 dark:border-red-900/60 dark:bg-red-950/20 dark:text-red-300">
          <h2 className="font-semibold">Instagram is not connected yet</h2>
          <div className="mt-2 flex flex-col gap-1">
            {setupIssues.map((issue, index) => (
              <p key={`${issue.type}-${index}`}>{issue.detail}</p>
            ))}
          </div>
        </div>
      )}

      <div className="rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-lg font-semibold text-neutral-900 dark:text-neutral-100">
              {report?.account?.name || report?.account?.username || "Instagram Account"}
            </h1>
            <p className="mt-1 text-sm text-neutral-500">
              {report?.account?.username ? `@${report.account.username}` : audit.instagram_account_id}
              {report?.audit_period?.label ? ` · ${report.audit_period.label}` : ""}
            </p>
          </div>
          {report?.account && (
            <div className="grid grid-cols-3 gap-2 text-center text-xs">
              <MiniMetric label="Followers" value={report.account.followers_count ?? 0} />
              <MiniMetric label="Following" value={report.account.follows_count ?? 0} />
              <MiniMetric label="Media" value={report.account.media_count ?? 0} />
            </div>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-6">
          <div>
            <div className={`text-4xl font-semibold ${scoreColor(audit.score)}`}>
              {audit.score ?? "—"}
            </div>
            <div className="mt-1 text-xs text-neutral-500">Score / 100</div>
          </div>
          <div className="grid flex-1 grid-cols-2 gap-3 text-xs md:grid-cols-5">
            <Metric label="Posts" value={report?.summary?.posts_checked ?? 0} />
            <Metric label="Post comments" value={report?.summary?.total_post_comments ?? 0} />
            <Metric label="Sampled comments" value={report?.summary?.comments_checked ?? 0} />
            <Metric label="Likes" value={report?.summary?.total_likes ?? 0} />
            <Metric label="Flagged" value={report?.summary?.flagged_comments ?? 0} />
            <Metric label="DM replies" value={report?.summary?.messages_needing_reply ?? 0} />
          </div>
        </div>
        <div className="mt-4 text-sm text-neutral-500">
          Started {formatDate(audit.started_at)}
          {audit.completed_at ? ` · Completed ${formatDate(audit.completed_at)}` : ""}
        </div>
      </div>

      {report?.priority_actions && (
        <Section title="Priority Actions">
          {report.priority_actions.map((action, index) => (
            <div key={`${action}-${index}`} className="rounded-md bg-white px-3 py-2 text-sm text-neutral-700 dark:bg-black dark:text-neutral-300">
              {action}
            </div>
          ))}
        </Section>
      )}

      <Section title="Messages To Reply">
        {messages.length === 0 ? (
          <p className="text-sm text-neutral-400">No urgent DMs found in the sampled conversations.</p>
        ) : (
          messages.map((message, index) => (
            <div key={`${message.message_id}-${index}`} className="rounded-md bg-white p-3 dark:bg-black">
              <p className="text-sm text-neutral-700 dark:text-neutral-300">{message.text}</p>
              <p className="mt-2 text-xs text-neutral-500">{message.suggested_reply}</p>
              <button
                onClick={() => onReply(message)}
                className="mt-3 rounded-md border border-neutral-300 px-3 py-1.5 text-xs font-medium text-neutral-700 hover:bg-neutral-100 dark:border-neutral-700 dark:text-neutral-200 dark:hover:bg-neutral-900"
              >
                Reply With Suggestion
              </button>
            </div>
          ))
        )}
      </Section>

      <Section title="Flagged Comments">
        {flaggedComments.length === 0 ? (
          <p className="text-sm text-neutral-400">No harmful comments were flagged in the sample.</p>
        ) : (
          flaggedComments.map((comment, index) => (
            <div key={`${comment.id}-${index}`} className="rounded-md bg-white p-3 dark:bg-black">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-medium text-neutral-900 dark:text-neutral-100">
                    @{comment.username ?? "unknown"}
                  </p>
                  <p className="mt-1 text-sm text-neutral-700 dark:text-neutral-300">{comment.text}</p>
                  <p className="mt-2 text-xs text-red-500">{comment.reason}</p>
                </div>
                <button
                  onClick={() => onHideComment(comment)}
                  className="rounded-md bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-500"
                >
                  Hide Comment
                </button>
              </div>
            </div>
          ))
        )}
      </Section>

      <Section title="Instagram Posts">
        {posts.length === 0 ? (
          <p className="text-sm text-neutral-400">No posts were available for review.</p>
        ) : (
          posts.map((post, index) => {
            const postComments = comments.filter((comment) => comment.post_id === post.id);
            return (
              <div
                key={`${post.id}-${index}`}
                className="rounded-md bg-white p-3 text-sm text-neutral-700 dark:bg-black dark:text-neutral-300"
              >
                <div className="grid gap-4 md:grid-cols-[220px_1fr]">
                  <PostMedia post={post} />
                  <div>
                    <div className="font-medium text-neutral-900 dark:text-neutral-100">
                      {post.media_type ?? "Post"} · {post.like_count ?? 0} likes · {post.comments_count ?? 0} comments
                    </div>
                    <p className="mt-2 line-clamp-4">{post.caption || "No caption"}</p>
                    <p className="mt-2 text-xs text-neutral-500">
                      {post.timestamp ? formatDate(post.timestamp) : "No timestamp"} · {post.caption_length ?? 0} caption chars
                    </p>
                    {post.permalink && (
                      <a
                        href={post.permalink}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-2 inline-flex text-xs font-medium text-emerald-600 hover:underline"
                      >
                        Open on Instagram
                      </a>
                    )}
                    {post.in_audit_period === false && (
                      <p className="mt-2 text-xs text-neutral-500">Outside current audit period.</p>
                    )}
                    {post.needs_caption_work && (
                      <p className="mt-2 text-xs text-amber-600">Caption needs more context or a clearer CTA.</p>
                    )}
                  </div>
                </div>

                <div className="mt-4 border-t border-neutral-200 pt-3 dark:border-neutral-800">
                  <h3 className="text-xs font-semibold uppercase text-neutral-500">Comments</h3>
                  {postComments.length === 0 ? (
                    <p className="mt-2 text-xs text-neutral-400">No comments found in the sample.</p>
                  ) : (
                    <div className="mt-2 flex flex-col gap-2">
                      {postComments.map((comment, commentIndex) => (
                        <div
                          key={`${comment.id}-${commentIndex}`}
                          className="rounded-md border border-neutral-200 bg-neutral-50 px-3 py-2 dark:border-neutral-800 dark:bg-[#181818]"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <p className="text-xs font-medium text-neutral-900 dark:text-neutral-100">
                              @{comment.username ?? "unknown"}
                            </p>
                            <p className="text-xs text-neutral-500">
                              {comment.timestamp ? formatDate(comment.timestamp) : ""}
                              {comment.like_count ? ` · ${comment.like_count} likes` : ""}
                            </p>
                          </div>
                          <p className="mt-1 text-sm text-neutral-700 dark:text-neutral-300">{comment.text}</p>
                          {comment.flagged && (
                            <p className="mt-1 text-xs text-red-500">{comment.reason}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
      </Section>

      {report?.issues && report.issues.length > 0 && (
        <Section title="Setup Issues">
          {report.issues.map((issue, index) => (
            <div key={`${issue.type}-${index}`} className="rounded-md bg-white px-3 py-2 text-sm text-neutral-700 dark:bg-black dark:text-neutral-300">
              <span className="font-medium">{issue.severity}</span> · {issue.detail}
            </div>
          ))}
        </Section>
      )}
    </div>
  );
}

function PostMedia({ post }: { post: InstagramPost }) {
  const childPreview = post.children?.find((child) => child.thumbnail_url || child.media_url);
  const previewUrl =
    post.preview_url ||
    post.thumbnail_url ||
    post.media_url ||
    childPreview?.thumbnail_url ||
    childPreview?.media_url;
  const videoUrl = post.media_type === "VIDEO" || post.media_type === "REELS" ? post.media_url : null;

  if (!previewUrl && !videoUrl) {
    return (
      <div className="flex aspect-square flex-col items-center justify-center gap-2 rounded-md border border-neutral-200 bg-neutral-100 p-4 text-center text-xs text-neutral-400 dark:border-neutral-800 dark:bg-[#181818]">
        <span>Preview unavailable</span>
        {post.permalink && (
          <a
            href={post.permalink}
            target="_blank"
            rel="noreferrer"
            className="font-medium text-emerald-600 hover:underline"
          >
            Open on Instagram
          </a>
        )}
      </div>
    );
  }

  if (videoUrl) {
    return (
      <video
        src={videoUrl}
        poster={post.thumbnail_url || post.preview_url || childPreview?.thumbnail_url}
        controls
        playsInline
        preload="metadata"
        className="aspect-square w-full rounded-md bg-black object-cover"
      />
    );
  }

  return (
    <img
      src={previewUrl}
      alt={post.caption || "Instagram post media"}
      className="aspect-square w-full rounded-md bg-neutral-100 object-cover dark:bg-[#181818]"
    />
  );
}

function Metric({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-md border border-neutral-200 bg-white p-3 dark:border-neutral-800 dark:bg-black">
      <div className="text-lg font-semibold text-neutral-900 dark:text-neutral-100">{value}</div>
      <div className="text-neutral-500">{label}</div>
    </div>
  );
}

function MiniMetric({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="min-w-20 rounded-md border border-neutral-200 bg-white px-3 py-2 dark:border-neutral-800 dark:bg-black">
      <div className="font-semibold text-neutral-900 dark:text-neutral-100">{value}</div>
      <div className="text-neutral-500">{label}</div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-neutral-200 bg-neutral-50 p-5 dark:border-neutral-800 dark:bg-[#181818]">
      <h2 className="text-sm font-semibold text-neutral-900 dark:text-neutral-100">{title}</h2>
      <div className="mt-3 flex flex-col gap-2">{children}</div>
    </section>
  );
}
