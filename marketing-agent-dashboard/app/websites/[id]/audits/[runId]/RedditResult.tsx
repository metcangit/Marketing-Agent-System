export interface RedditPost {
  title: string | null;
  link: string;
  subreddit: string | null;
}

export interface RedditData {
  found: boolean;
  post: RedditPost | null;
  suggestion: string | null;
}

export default function RedditResult({ reddit }: { reddit: RedditData | null }) {
  if (!reddit) {
    return <p className="mt-3 text-sm text-neutral-400">No Reddit data available.</p>;
  }

  if (reddit.found && reddit.post) {
    return (
      <div className="mt-3 rounded-lg border border-neutral-200 p-4 text-sm">
        <a
          href={reddit.post.link}
          target="_blank"
          rel="noreferrer"
          className="font-medium text-neutral-900 hover:underline"
        >
          {reddit.post.title}
        </a>
        <p className="mt-1 text-neutral-500">{reddit.post.subreddit}</p>
      </div>
    );
  }

  return (
    <div className="mt-3 rounded-lg border border-dashed border-neutral-300 p-4 text-sm text-neutral-500">
      {reddit.suggestion ?? "No Reddit presence found."}
    </div>
  );
}
