"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import { useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";

interface Seo {
  meta_title: string;
  meta_description: string;
  focus_keyword: string;
  secondary_keywords: string[];
}

interface StyleProfile {
  tone: string;
  style_notes: string;
  internal_linking_notes: string;
  avg_word_count: number;
  heading_pattern: string;
  slug_format: string;
  sample_count: number;
  sample_urls: string[];
}

interface AiTokens {
  input_tokens: number;
  output_tokens: number;
  total_tokens: number;
  calls: number;
}

interface Draft {
  id: number;
  website_id: number;
  topic: string;
  title: string;
  content_html: string;
  outline: string[] | null;
  seo_json: Seo | null;
  style_profile_json: StyleProfile | null;
  categories: string[] | null;
  tags: string[] | null;
  image_url: string | null;
  image_prompt: string | null;
  ai_tokens_json: AiTokens | null;
  status: string;
  wordpress_post_id: number | null;
  wordpress_post_url: string | null;
  created_at: string;
  updated_at: string;
}

type BlogView = "new" | "generated";

const DATE_FORMATTER = new Intl.DateTimeFormat("en-GB", {
  dateStyle: "short",
  timeStyle: "medium",
  timeZone: "Asia/Kolkata",
});

const NUMBER_FORMATTER = new Intl.NumberFormat("en-US");

const STATUS_STYLES: Record<string, string> = {
  preview: "border-neutral-700 bg-neutral-950 text-neutral-300",
  approved: "border-emerald-900 bg-emerald-950 text-emerald-300",
  rejected: "border-red-900 bg-red-950 text-red-300",
  published: "border-blue-900 bg-blue-950 text-blue-300",
};

function formatDate(value: string) {
  return DATE_FORMATTER.format(new Date(value));
}

function formatNumber(value: number) {
  return NUMBER_FORMATTER.format(value);
}

function getWebsiteLabel(url: string) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

function formatStatus(value: string) {
  return value ? value.charAt(0).toUpperCase() + value.slice(1) : "Unknown";
}

function generatedImageSrc(imageUrl: string) {
  const filename = imageUrl.split("/").filter(Boolean).pop();
  return filename ? `/api/generated-images/${encodeURIComponent(filename)}` : imageUrl;
}

export default function BlogWorkspace({
  websiteId,
  websiteUrl,
  cmsType,
  connectionStatus,
  initialDrafts,
}: {
  websiteId: number;
  websiteUrl: string;
  cmsType: string;
  connectionStatus: string;
  initialDrafts: Draft[];
}) {
  const canAutoPublish = cmsType === "wordpress";
  const searchParams = useSearchParams();
  const view: BlogView = searchParams.get("view") === "generated" ? "generated" : "new";
  const [drafts, setDrafts] = useState<Draft[]>(initialDrafts);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const [topic, setTopic] = useState("");
  const [keywords, setKeywords] = useState("");
  const [tone, setTone] = useState("professional");
  const [wordCount, setWordCount] = useState(900);
  const [audience, setAudience] = useState("");
  const [generateImage, setGenerateImage] = useState(true);

  const [generating, setGenerating] = useState(false);
  const [actionPending, setActionPending] = useState<string | null>(null);
  const [status, setStatus] = useState(
    "Ready. Generate first; publish unlocks after the preview is ready."
  );
  const [error, setError] = useState<string | null>(null);

  const selected = drafts.find((d) => d.id === selectedId) ?? null;
  const websiteLabel = getWebsiteLabel(websiteUrl);
  const canPublish =
    canAutoPublish && !!selected && selected.status !== "published" && selected.status !== "rejected";
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    if (!selected) return;
    try {
      await navigator.clipboard.writeText(selected.content_html);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setError("Could not copy to clipboard.");
    }
  }

  useEffect(() => {
    if (view === "new") {
      setSelectedId(null);
    }
  }, [view]);

  async function readJson(res: Response) {
    const text = await res.text();
    if (!text) return {};
    try {
      return JSON.parse(text);
    } catch {
      return { detail: text };
    }
  }

  async function refreshDrafts() {
    window.location.reload();
  }

  async function handleGenerate() {
    if (!topic.trim()) {
      setError("Enter a blog idea first.");
      return;
    }
    setGenerating(true);
    setError(null);
    setStatus("Generating blog draft. This can take a bit...");
    try {
      const res = await fetchAgentApi(`/api/websites/${websiteId}/generate-blog`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic: topic.trim(),
          target_keywords: keywords
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
          tone,
          word_count: wordCount,
          audience,
          generate_image: generateImage,
        }),
      });
      const data = await readJson(res);
      if (!res.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : "Failed to generate blog");
      }
      setDrafts((prev) => [data as Draft, ...prev]);
      setSelectedId(data.id);
      setStatus("Draft ready. Review it, then approve or publish.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setStatus("Generation failed.");
    } finally {
      setGenerating(false);
    }
  }

  async function handleAction(action: "approve" | "reject" | "publish") {
    if (!selected) return;
    setActionPending(action);
    setError(null);
    try {
      const res = await fetchAgentApi(`/api/blog-drafts/${selected.id}/${action}`, { method: "POST" });
      const data = await readJson(res);
      if (!res.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : `Failed to ${action}`);
      }

      if (action === "publish") {
        setDrafts((prev) =>
          prev.map((d) =>
            d.id === selected.id
              ? {
                  ...d,
                  status: data.status,
                  wordpress_post_id: data.wordpress_post_id ?? null,
                  wordpress_post_url: data.wordpress_post_url ?? null,
                }
              : d
          )
        );
        setStatus(
          data.status === "published" && data.detail
            ? `Published, but image failed: ${data.detail}`
            : data.status === "published"
              ? `Published. ${data.wordpress_post_url ?? ""}`
              : data.detail || "Publish did not complete."
        );
      } else {
        setDrafts((prev) =>
          prev.map((d) => (d.id === selected.id ? { ...d, status: data.status } : d))
        );
        setStatus(`Draft ${data.status}.`);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setActionPending(null);
    }
  }

  return (
    <div className="-m-8 min-h-screen bg-white text-neutral-950 dark:bg-[#121212] dark:text-neutral-100">
      <header className="flex items-center justify-between border-b border-neutral-200 px-10 py-5 dark:border-neutral-800">
        <div>
          <p className="text-sm font-medium text-neutral-500 dark:text-neutral-500">Dashboard</p>
          <h1 className="mt-1 text-xl font-semibold">
            {view === "generated" ? "Generated Blogs" : "Generate New Blog"}
          </h1>
        </div>
        <div className="flex items-center gap-3">
          <div className="rounded-md border border-emerald-900 bg-emerald-950/60 px-4 py-2 text-sm font-medium text-emerald-300">
            {formatStatus(connectionStatus)} · {websiteLabel}
          </div>
          <button
            type="button"
            className="rounded-md border border-neutral-300 bg-white px-4 py-2 text-sm font-medium text-neutral-700 dark:border-neutral-800 dark:bg-neutral-950 dark:text-neutral-200"
          >
            Logout
          </button>
        </div>
      </header>

      <main className="grid grid-cols-1 gap-6 px-10 py-8 lg:grid-cols-[420px_1fr]">
        {view === "generated" ? (
          <GeneratedBlogsPanel
            drafts={drafts}
            selectedId={selectedId}
            websiteLabel={websiteLabel}
            onSelect={setSelectedId}
            onRefresh={refreshDrafts}
          />
        ) : (
          <NewBlogPanel
            topic={topic}
            keywords={keywords}
            tone={tone}
            wordCount={wordCount}
            audience={audience}
            generateImage={generateImage}
            generating={generating}
            actionPending={actionPending}
            error={error}
            status={status}
            canPublish={canPublish}
            canAutoPublish={canAutoPublish}
            hasSelected={!!selected}
            copied={copied}
            onTopicChange={setTopic}
            onKeywordsChange={setKeywords}
            onToneChange={setTone}
            onWordCountChange={setWordCount}
            onAudienceChange={setAudience}
            onGenerateImageChange={setGenerateImage}
            onGenerate={handleGenerate}
            onAction={handleAction}
            onCopy={handleCopy}
          />
        )}

        <PreviewPanel
          selected={selected}
          emptyText={
            view === "generated"
              ? `Select a generated blog from ${websiteLabel} to preview it here.`
              : "Generated blog and image will appear here."
          }
          title={view === "generated" ? "AI generated blog preview" : "Generated preview"}
        />
      </main>
    </div>
  );
}

function GeneratedBlogsPanel({
  drafts,
  selectedId,
  websiteLabel,
  onSelect,
  onRefresh,
}: {
  drafts: Draft[];
  selectedId: number | null;
  websiteLabel: string;
  onSelect: (id: number) => void;
  onRefresh: () => void;
}) {
  return (
    <section id="generated-blogs" className="rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
      <h2 className="text-xl font-semibold">Generated blogs</h2>
      <p className="mt-1 text-sm text-neutral-500 dark:text-neutral-500">Saved drafts and previews for {websiteLabel}.</p>

      <button
        type="button"
        onClick={onRefresh}
        className="mt-7 w-full rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm font-medium text-neutral-900 hover:bg-neutral-100 dark:border-neutral-800 dark:bg-black dark:text-neutral-100 dark:hover:bg-neutral-950"
      >
        Refresh
      </button>

      <div className="mt-5 flex max-h-[58vh] flex-col gap-3 overflow-y-auto pr-1">
        {drafts.map((draft) => {
          const isSelected = draft.id === selectedId;
          return (
            <button
              key={draft.id}
              type="button"
              onClick={() => onSelect(draft.id)}
              className={`rounded-md border px-4 py-4 text-left transition-colors ${
                isSelected
                  ? "border-neutral-500 bg-neutral-200 dark:bg-neutral-900"
                  : "border-neutral-200 bg-white hover:border-neutral-400 dark:border-neutral-900 dark:bg-black dark:hover:border-neutral-700"
              }`}
            >
              <div className="line-clamp-2 text-sm font-medium leading-6 text-neutral-950 dark:text-neutral-100">
                {draft.title}
              </div>
              <div className="mt-2 text-sm text-neutral-500 dark:text-neutral-500">
                {draft.status} · {formatDate(draft.created_at)}
              </div>
            </button>
          );
        })}
        {drafts.length === 0 && (
          <div className="rounded-md border border-neutral-200 bg-white px-4 py-8 text-center text-sm text-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-500">
            No generated blogs yet.
          </div>
        )}
      </div>

      <div className="mt-5 rounded-md border border-neutral-200 bg-white px-4 py-4 font-mono text-sm text-neutral-500 dark:border-neutral-800 dark:bg-[#1f1f1f] dark:text-neutral-500">
        Select a blog from {websiteLabel} to preview it.
      </div>
    </section>
  );
}

function NewBlogPanel({
  topic,
  keywords,
  tone,
  wordCount,
  audience,
  generateImage,
  generating,
  actionPending,
  error,
  status,
  canPublish,
  canAutoPublish,
  hasSelected,
  copied,
  onTopicChange,
  onKeywordsChange,
  onToneChange,
  onWordCountChange,
  onAudienceChange,
  onGenerateImageChange,
  onGenerate,
  onAction,
  onCopy,
}: {
  topic: string;
  keywords: string;
  tone: string;
  wordCount: number;
  audience: string;
  generateImage: boolean;
  generating: boolean;
  actionPending: string | null;
  error: string | null;
  status: string;
  canPublish: boolean;
  canAutoPublish: boolean;
  hasSelected: boolean;
  copied: boolean;
  onTopicChange: (value: string) => void;
  onKeywordsChange: (value: string) => void;
  onToneChange: (value: string) => void;
  onWordCountChange: (value: number) => void;
  onAudienceChange: (value: string) => void;
  onGenerateImageChange: (value: boolean) => void;
  onGenerate: () => void;
  onAction: (action: "approve" | "reject" | "publish") => void;
  onCopy: () => void;
}) {
  return (
    <section id="new-blog" className="rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
      <h2 className="text-xl font-semibold">New blog</h2>
      <p className="mt-1 text-sm text-neutral-500 dark:text-neutral-500">Create, review, approve, and publish a blog draft.</p>

      <div className="mt-7 flex flex-col gap-5">
        <label className="flex flex-col gap-2 text-sm text-neutral-700 dark:text-neutral-200">
          Blog idea
          <textarea
            value={topic}
            onChange={(e) => onTopicChange(e.target.value)}
            rows={4}
            className="rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm text-neutral-950 outline-none focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
          />
        </label>

        <label className="flex flex-col gap-2 text-sm text-neutral-700 dark:text-neutral-200">
          Optional SEO keywords
          <input
            type="text"
            value={keywords}
            onChange={(e) => onKeywordsChange(e.target.value)}
            placeholder="Leave blank and the agent will generate keywords"
            className="rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm text-neutral-950 outline-none placeholder:text-neutral-400 focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100 dark:placeholder:text-neutral-600"
          />
        </label>

        <div className="grid grid-cols-2 gap-4">
          <label className="flex flex-col gap-2 text-sm text-neutral-700 dark:text-neutral-200">
            Tone
            <input
              type="text"
              value={tone}
              onChange={(e) => onToneChange(e.target.value)}
              className="rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm text-neutral-950 outline-none focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
            />
          </label>
          <label className="flex flex-col gap-2 text-sm text-neutral-700 dark:text-neutral-200">
            Words
            <input
              type="number"
              value={wordCount}
              onChange={(e) => onWordCountChange(Number(e.target.value))}
              className="rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm text-neutral-950 outline-none focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
            />
          </label>
        </div>

        <label className="flex flex-col gap-2 text-sm text-neutral-700 dark:text-neutral-200">
          Audience / instructions
          <textarea
            value={audience}
            onChange={(e) => onAudienceChange(e.target.value)}
            rows={5}
            className="rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm text-neutral-950 outline-none focus:border-neutral-500 dark:border-neutral-800 dark:bg-black dark:text-neutral-100"
          />
        </label>

        <label className="flex items-center gap-3 text-sm text-neutral-700 dark:text-neutral-300">
          <input
            type="checkbox"
            checked={generateImage}
            onChange={(e) => onGenerateImageChange(e.target.checked)}
            className="h-4 w-4 rounded border-neutral-400 dark:border-neutral-700 dark:bg-black"
          />
          Generate featured image
        </label>

        <button
          type="button"
          onClick={onGenerate}
          disabled={generating}
          className="rounded-md bg-neutral-900 px-4 py-3 text-sm font-semibold text-white hover:bg-neutral-700 disabled:opacity-50 dark:bg-neutral-100 dark:text-neutral-950 dark:hover:bg-white"
        >
          {generating ? "Generating..." : "Generate blog"}
        </button>

        {canAutoPublish ? (
          <button
            type="button"
            onClick={() => onAction("publish")}
            disabled={!canPublish || actionPending !== null}
            className="rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm font-medium text-neutral-700 hover:bg-neutral-100 disabled:opacity-50 dark:border-neutral-800 dark:bg-black dark:text-neutral-500 dark:hover:text-neutral-200"
          >
            {actionPending === "publish" ? "Publishing..." : "Publish draft"}
          </button>
        ) : (
          <div>
            <button
              type="button"
              onClick={onCopy}
              disabled={!hasSelected}
              className="w-full rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm font-medium text-neutral-700 hover:bg-neutral-100 disabled:opacity-50 dark:border-neutral-800 dark:bg-black dark:text-neutral-500 dark:hover:text-neutral-200"
            >
              {copied ? "Copied!" : "Copy blog HTML"}
            </button>
            <p className="mt-2 text-xs text-neutral-500 dark:text-neutral-500">
              This is a simple website with no CMS connection, so drafts aren&apos;t auto-published — copy the
              HTML above and paste it into wherever you publish content.
            </p>
          </div>
        )}

        <div className="grid grid-cols-2 gap-3">
          <button
            type="button"
            onClick={() => onAction("approve")}
            disabled={!hasSelected || actionPending !== null}
            className="rounded-md bg-neutral-900 px-4 py-3 text-sm font-medium text-white hover:bg-neutral-700 disabled:opacity-50 dark:bg-neutral-500 dark:text-neutral-950 dark:hover:bg-neutral-400"
          >
            Approve
          </button>
          <button
            type="button"
            onClick={() => onAction("reject")}
            disabled={!hasSelected || actionPending !== null}
            className="rounded-md border border-neutral-300 bg-white px-4 py-3 text-sm font-medium text-neutral-700 hover:bg-neutral-100 disabled:opacity-50 dark:border-neutral-800 dark:bg-black dark:text-neutral-500 dark:hover:text-neutral-200"
          >
            Reject
          </button>
        </div>

        {error && <p className="text-sm text-red-400">{error}</p>}
        <div className="rounded-md border border-neutral-200 bg-white px-4 py-4 font-mono text-sm text-neutral-500 dark:border-neutral-800 dark:bg-[#1f1f1f]">
          {status}
        </div>
      </div>
    </section>
  );
}

function PreviewPanel({
  selected,
  emptyText,
  title,
}: {
  selected: Draft | null;
  emptyText: string;
  title: string;
}) {
  return (
    <section className="rounded-lg border border-neutral-200 bg-neutral-50 p-6 dark:border-neutral-800 dark:bg-[#181818]">
      <h2 className="text-xl font-semibold">{title}</h2>
      <p className="mt-1 text-sm text-neutral-500 dark:text-neutral-500">
        Review saved content, SEO metadata, and featured image.
      </p>

      {!selected ? (
        <div className="mt-8 min-h-[58vh] rounded-md border border-dashed border-neutral-300 px-7 py-8 text-sm text-neutral-500 dark:border-neutral-800 dark:text-neutral-500">
          {emptyText}
        </div>
      ) : (
        <div className="mt-8">
          {selected.image_url && (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={generatedImageSrc(selected.image_url)}
              alt={selected.title}
              className="mb-6 max-h-[420px] w-full rounded-md object-cover"
            />
          )}

          <div className="flex items-start justify-between gap-4">
            <h3 className="text-2xl font-semibold leading-tight text-neutral-950 dark:text-neutral-50">{selected.title}</h3>
            <span
              className={`shrink-0 rounded-full border px-3 py-1 text-xs font-medium ${
                STATUS_STYLES[selected.status] ?? STATUS_STYLES.preview
              }`}
            >
              {selected.status}
            </span>
          </div>

          {selected.wordpress_post_url && (
            <a
              href={selected.wordpress_post_url}
              target="_blank"
              rel="noreferrer"
              className="mt-3 inline-block text-sm text-emerald-300 hover:underline"
            >
              View published post
            </a>
          )}

          <div className="mt-6 grid grid-cols-2 gap-4 text-sm">
            <Metadata label="Categories" value={(selected.categories ?? []).join(", ") || "None"} />
            <Metadata label="Tags" value={(selected.tags ?? []).join(", ") || "None"} />
            <Metadata label="Focus keyword" value={selected.seo_json?.focus_keyword || "None"} />
            <Metadata label="Meta title" value={selected.seo_json?.meta_title || "None"} />
            <div className="col-span-2">
              <Metadata
                label="Meta description"
                value={selected.seo_json?.meta_description || "None"}
              />
            </div>
            {selected.ai_tokens_json && (
              <div className="col-span-2">
                <Metadata
                  label="AI tokens"
                  value={`${formatNumber(selected.ai_tokens_json.total_tokens)} total (${formatNumber(
                    selected.ai_tokens_json.input_tokens
                  )} input, ${formatNumber(selected.ai_tokens_json.output_tokens)} output, ${
                    selected.ai_tokens_json.calls
                  } calls)`}
                />
              </div>
            )}
            {selected.style_profile_json && (
              <div className="col-span-2">
                <Metadata
                  label="Style match"
                  value={`Learned from ${selected.style_profile_json.sample_count} post(s), tone: ${
                    selected.style_profile_json.tone || "n/a"
                  }`}
                />
              </div>
            )}
          </div>

          <article
            className="mt-8 border-t border-neutral-200 pt-6 text-sm leading-7 text-neutral-800 dark:border-neutral-800 dark:text-neutral-200 [&_h1]:mt-5 [&_h1]:text-2xl [&_h1]:font-semibold [&_h2]:mt-5 [&_h2]:text-xl [&_h2]:font-semibold [&_h3]:mt-4 [&_h3]:font-semibold [&_p]:mt-3 [&_ul]:mt-3 [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:mt-3 [&_ol]:list-decimal [&_ol]:pl-5"
            dangerouslySetInnerHTML={{ __html: selected.content_html }}
          />
        </div>
      )}
    </section>
  );
}

function Metadata({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="font-medium text-neutral-500 dark:text-neutral-500">{label}</div>
      <div className="mt-1 text-neutral-800 dark:text-neutral-200">{value}</div>
    </div>
  );
}
