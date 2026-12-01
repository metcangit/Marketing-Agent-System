"use client";

import { fetchAgentApi } from "@/lib/fetchAgentApi";
import { useState } from "react";

interface RedditPostItem {
  id: number;
  reddit_id: string;
  title: string;
  url: string;
  subreddit: string | null;
  score: number;
  num_comments: number;
  created_utc: string | null;
  matched_query: string | null;
  fetched_at: string;
}

function formatAge(value: string | null) {
  if (!value) return "—";
  const diffMs = Date.now() - new Date(value).getTime();
  const days = Math.floor(diffMs / (1000 * 60 * 60 * 24));
  if (days < 1) return "today";
  if (days === 1) return "1 day ago";
  if (days < 30) return `${days} days ago`;
  const months = Math.floor(days / 30);
  return months === 1 ? "1 month ago" : `${months} months ago`;
}

export default function RedditWorkspace({
  websiteId,
  initialPosts,
}: {
  websiteId: number;
  initialPosts: RedditPostItem[];
}) {
  const [posts, setPosts] = useState<RedditPostItem[]>(initialPosts);
  const [keywords, setKeywords] = useState("");
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState(
    initialPosts.length > 0
      ? `Showing ${initialPosts.length} stored post${initialPosts.length === 1 ? "" : "s"}.`
      : "No posts found yet. Search to find Reddit threads related to this site."
  );

  async function readJson(res: Response) {
    const text = await res.text();
    if (!text) return {};
    try {
      return JSON.parse(text);
    } catch {
      return { detail: text };
    }
  }

  async function handleSearch() {
    setSearching(true);
    setError(null);
    setStatus("Searching Reddit - this can take a moment...");
    try {
      const res = await fetchAgentApi(`/api/websites/${websiteId}/reddit-search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          keywords: keywords
            .split(",")
            .map((k) => k.trim())
            .filter(Boolean),
        }),
      });
      const data = await readJson(res);
      if (!res.ok) {
        throw new Error(typeof data.detail === "string" ? data.detail : "Reddit search failed");
      }
      const found = data as RedditPostItem[];
      setPosts(found);
      setStatus(
        found.length > 0
          ? `Found ${found.length} related post${found.length === 1 ? "" : "s"}, sorted by score.`
          : "No related Reddit posts found."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setStatus("Search failed.");
    } finally {
      setSearching(false);
    }
  }

  return (
    <div>
      <div className="rounded-lg border border-neutral-200 p-5">
        <h1 className="text-base font-semibold text-neutral-900">Reddit Opportunities</h1>
        <p className="mt-1 text-xs text-neutral-500">
          Find Reddit threads related to this site (brand name, URL, and any keywords below).
          Top 10 by score are stored here - click through to comment directly on Reddit.
        </p>

        <div className="mt-4 flex items-end gap-3">
          <label className="flex flex-1 flex-col gap-1 text-sm">
            <span className="font-medium text-neutral-700">Extra keywords (optional)</span>
            <input
              type="text"
              value={keywords}
              onChange={(e) => setKeywords(e.target.value)}
              placeholder="e.g. meal planning, home workouts"
              className="rounded-md border border-neutral-300 px-3 py-1.5 text-sm"
            />
          </label>
          <button
            onClick={handleSearch}
            disabled={searching}
            className="rounded-md bg-neutral-900 px-3 py-2 text-sm font-medium text-white hover:bg-neutral-700 disabled:opacity-50"
          >
            {searching ? "Searching…" : "Find Reddit posts"}
          </button>
        </div>

        {error && <p className="mt-2 text-xs text-red-500">{error}</p>}
        <p className="mt-2 text-xs text-neutral-500">{status}</p>
      </div>

      <div className="mt-6 overflow-x-auto rounded-lg border border-neutral-200">
        <table className="min-w-full divide-y divide-neutral-200 text-sm">
          <thead className="bg-neutral-50">
            <tr>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Post</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Subreddit</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Score</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Comments</th>
              <th className="px-4 py-3 text-left font-medium text-neutral-500">Age</th>
              <th className="px-4 py-3 text-right font-medium text-neutral-500">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-neutral-100 bg-white">
            {posts.map((post) => (
              <tr key={post.id}>
                <td className="max-w-sm px-4 py-3">
                  <div className="truncate font-medium text-neutral-900">{post.title}</div>
                  {post.matched_query && (
                    <div className="truncate text-xs text-neutral-400">
                      matched: {post.matched_query}
                    </div>
                  )}
                </td>
                <td className="px-4 py-3 text-neutral-600">{post.subreddit ?? "—"}</td>
                <td className="px-4 py-3 text-neutral-600">{post.score.toLocaleString()}</td>
                <td className="px-4 py-3 text-neutral-600">{post.num_comments.toLocaleString()}</td>
                <td className="px-4 py-3 text-neutral-500">{formatAge(post.created_utc)}</td>
                <td className="px-4 py-3 text-right">
                  <a
                    href={post.url}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-md bg-neutral-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-neutral-700"
                  >
                    Comment on Reddit →
                  </a>
                </td>
              </tr>
            ))}
            {posts.length === 0 && (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center text-neutral-400">
                  No Reddit posts stored yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
