"""Reddit search via the official OAuth API (client-credentials grant) - not
scraping. Reddit actively blocks/rate-limits headless-browser access to its
web UI; the API is the correct, ToS-compliant way to do this and we already
have working credentials wired up.
"""
import httpx

from app.config import settings

TOKEN_ENDPOINT = "https://www.reddit.com/api/v1/access_token"
SEARCH_ENDPOINT = "https://oauth.reddit.com/search"
REQUEST_TIMEOUT = 10.0


class RedditClientError(Exception):
    """Raised when Reddit isn't configured, or a request to it fails."""


def is_configured() -> bool:
    return bool(settings.reddit_client_id and settings.reddit_client_secret)


async def _get_access_token(client: httpx.AsyncClient) -> str:
    response = await client.post(
        TOKEN_ENDPOINT,
        data={"grant_type": "client_credentials"},
        auth=(settings.reddit_client_id, settings.reddit_client_secret),
        headers={"User-Agent": settings.reddit_user_agent},
    )
    response.raise_for_status()
    return response.json()["access_token"]


async def search_posts_multi(queries: list[str], limit_per_query: int = 10) -> list[dict]:
    """Searches Reddit for each query using one shared OAuth token. Returns the
    combined, de-duplicated (by Reddit post id) list of normalized posts.
    Raises RedditClientError on missing config or a failed request - never
    returns an empty list to mean "the request failed", only "genuinely no
    results", so callers can tell the two apart.
    """
    if not is_configured():
        raise RedditClientError("Reddit API credentials are not configured.")

    seen_ids: set[str] = set()
    results: list[dict] = []

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        try:
            access_token = await _get_access_token(client)
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise RedditClientError(f"Reddit authentication failed: {exc}") from exc

        for query in queries:
            try:
                response = await client.get(
                    SEARCH_ENDPOINT,
                    params={"q": query, "sort": "relevance", "limit": limit_per_query},
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "User-Agent": settings.reddit_user_agent,
                    },
                )
                response.raise_for_status()
                data = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise RedditClientError(f"Reddit search failed for '{query}': {exc}") from exc

            for child in data.get("data", {}).get("children", []):
                post = child.get("data", {})
                reddit_id = post.get("id")
                if not reddit_id or reddit_id in seen_ids:
                    continue
                seen_ids.add(reddit_id)
                results.append(
                    {
                        "reddit_id": reddit_id,
                        "title": post.get("title"),
                        "url": f"https://www.reddit.com{post.get('permalink', '')}",
                        "subreddit": post.get("subreddit_name_prefixed"),
                        "score": post.get("score") or 0,
                        "num_comments": post.get("num_comments") or 0,
                        "created_utc": post.get("created_utc"),
                        "matched_query": query,
                    }
                )

    return results
