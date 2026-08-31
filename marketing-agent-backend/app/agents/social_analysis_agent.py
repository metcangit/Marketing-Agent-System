import httpx

from app.agents.base import BaseAgent

GRAPH_API_BASE = "https://graph.facebook.com/v21.0"
REQUEST_TIMEOUT = 15.0
MAX_COMPETITOR_PAGES = 5
COMPETITOR_POSTS_LIMIT = 10

# Available metrics vary by account type and Graph API version — these are
# long-stable choices, but verify against current Meta docs before relying on them.
IG_ACCOUNT_METRICS = "reach,profile_views,follower_count"
FB_PAGE_METRICS = "page_impressions,page_engaged_users"


class SocialAnalysisAgent(BaseAgent):
    """Daily read-only competitive/social snapshot. Every external call is
    best-effort: a missing token, a permission gap, or a platform outage
    degrades to a noted issue rather than failing the whole run.
    """

    name = "social_analysis_agent"
    trigger_type = "cron"

    async def run(self, payload: dict) -> dict:
        access_token = payload.get("access_token")
        instagram_account_id = payload.get("instagram_account_id")
        facebook_page_id = payload.get("facebook_page_id")
        competitor_page_ids = (payload.get("competitor_facebook_page_ids") or [])[
            :MAX_COMPETITOR_PAGES
        ]
        ad_countries = payload.get("ad_reached_countries") or ["US"]

        issues: list[dict] = []

        own_insights = await self._fetch_own_insights(
            access_token, instagram_account_id, facebook_page_id, issues
        )
        competitor_posts = await self._fetch_competitor_posts(
            access_token, competitor_page_ids, issues
        )
        ad_library = await self._fetch_ad_library(
            access_token, competitor_page_ids, ad_countries, issues
        )

        summary = self._build_summary(own_insights, competitor_posts, ad_library)

        return {
            "summary": summary,
            "own_insights": own_insights,
            "competitor_posts": competitor_posts,
            "ad_library": ad_library,
            "issues": issues,
            "requires_approval": False,
        }

    async def _fetch_own_insights(
        self,
        access_token: str | None,
        instagram_account_id: str | None,
        facebook_page_id: str | None,
        issues: list[dict],
    ) -> dict | None:
        if not access_token:
            issues.append(
                {
                    "type": "own_insights_unavailable",
                    "severity": "info",
                    "detail": "No access token provided; skipped own-account insights.",
                }
            )
            return None

        result: dict = {}
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            if instagram_account_id:
                try:
                    response = await client.get(
                        f"{GRAPH_API_BASE}/{instagram_account_id}/insights",
                        params={
                            "metric": IG_ACCOUNT_METRICS,
                            "period": "day",
                            "access_token": access_token,
                        },
                    )
                    response.raise_for_status()
                    result["instagram"] = response.json().get("data")
                except (httpx.HTTPError, ValueError):
                    issues.append(
                        {
                            "type": "instagram_insights_unavailable",
                            "severity": "info",
                            "detail": "Could not fetch Instagram account insights.",
                        }
                    )

            if facebook_page_id:
                try:
                    response = await client.get(
                        f"{GRAPH_API_BASE}/{facebook_page_id}/insights",
                        params={
                            "metric": FB_PAGE_METRICS,
                            "period": "day",
                            "access_token": access_token,
                        },
                    )
                    response.raise_for_status()
                    result["facebook"] = response.json().get("data")
                except (httpx.HTTPError, ValueError):
                    issues.append(
                        {
                            "type": "facebook_insights_unavailable",
                            "severity": "info",
                            "detail": "Could not fetch Facebook Page insights.",
                        }
                    )

        return result or None

    async def _fetch_competitor_posts(
        self, access_token: str | None, competitor_page_ids: list[str], issues: list[dict]
    ) -> list[dict]:
        if not access_token or not competitor_page_ids:
            return []

        results: list[dict] = []
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            for page_id in competitor_page_ids:
                try:
                    response = await client.get(
                        f"{GRAPH_API_BASE}/{page_id}/posts",
                        params={
                            "fields": "message,created_time,likes.summary(true),"
                            "comments.summary(true),shares",
                            "limit": COMPETITOR_POSTS_LIMIT,
                            "access_token": access_token,
                        },
                    )
                    response.raise_for_status()
                    posts = response.json().get("data", [])
                except (httpx.HTTPError, ValueError):
                    # Requires the page to be public and the app to have Meta's
                    # "Public Content Access" feature approved; absent that,
                    # this simply won't work for pages you don't manage.
                    issues.append(
                        {
                            "type": "competitor_posts_unavailable",
                            "severity": "info",
                            "detail": (
                                f"Could not fetch public posts for page {page_id} "
                                "(requires Public Content Access approval)."
                            ),
                        }
                    )
                    continue

                results.append(
                    {
                        "page_id": page_id,
                        "posts": [
                            {
                                "message": p.get("message"),
                                "created_time": p.get("created_time"),
                                "likes": p.get("likes", {}).get("summary", {}).get("total_count"),
                                "comments": p.get("comments", {})
                                .get("summary", {})
                                .get("total_count"),
                                "shares": p.get("shares", {}).get("count"),
                            }
                            for p in posts
                        ],
                    }
                )

        return results

    async def _fetch_ad_library(
        self,
        access_token: str | None,
        competitor_page_ids: list[str],
        ad_countries: list[str],
        issues: list[dict],
    ) -> list[dict]:
        results: list[dict] = []

        if access_token and competitor_page_ids:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                for page_id in competitor_page_ids:
                    try:
                        response = await client.get(
                            f"{GRAPH_API_BASE}/ads_archive",
                            params={
                                "search_page_ids": page_id,
                                "ad_reached_countries": ",".join(ad_countries),
                                "ad_active_status": "ALL",
                                "fields": "ad_creative_bodies,ad_delivery_start_time,"
                                "ad_delivery_stop_time,spend,impressions",
                                "access_token": access_token,
                            },
                        )
                        response.raise_for_status()
                        ads = response.json().get("data", [])
                    except (httpx.HTTPError, ValueError):
                        issues.append(
                            {
                                "type": "meta_ad_library_unavailable",
                                "severity": "info",
                                "detail": f"Could not fetch Meta Ad Library data for page {page_id}.",
                            }
                        )
                        continue

                    results.append(
                        {
                            "page_id": page_id,
                            "platform": "meta",
                            "ads": [
                                {
                                    "creative": (a.get("ad_creative_bodies") or [None])[0],
                                    "started": a.get("ad_delivery_start_time"),
                                    "stopped": a.get("ad_delivery_stop_time"),
                                    # Meta only discloses spend/impressions *ranges*
                                    # for political/issue ads — commercial ads
                                    # typically omit these fields entirely.
                                    "spend_range": a.get("spend"),
                                    "impressions_range": a.get("impressions"),
                                }
                                for a in ads
                            ],
                        }
                    )
        elif competitor_page_ids:
            issues.append(
                {
                    "type": "meta_ad_library_unavailable",
                    "severity": "info",
                    "detail": "No access token provided; skipped Meta Ad Library lookup.",
                }
            )

        # Google has no public API for competitor ad data — only the Ads
        # Transparency Center web UI, which isn't an officially supported API.
        issues.append(
            {
                "type": "google_ads_unavailable",
                "severity": "info",
                "detail": (
                    "Google does not offer a public API for competitor ad data; "
                    "only Meta's Ad Library API is queried."
                ),
            }
        )

        return results

    def _build_summary(
        self, own_insights: dict | None, competitor_posts: list[dict], ad_library: list[dict]
    ) -> str:
        lines: list[str] = []

        if own_insights:
            lines.append("Collected own-account insights for: " + ", ".join(own_insights.keys()) + ".")
        else:
            lines.append("No own-account insights available.")

        if competitor_posts:
            total_posts = sum(len(c["posts"]) for c in competitor_posts)
            lines.append(
                f"Pulled {total_posts} public post(s) across {len(competitor_posts)} "
                "competitor page(s)."
            )
        else:
            lines.append("No competitor post data available.")

        if ad_library:
            total_ads = sum(len(c["ads"]) for c in ad_library)
            lines.append(
                f"Found {total_ads} Meta ad(s) across {len(ad_library)} competitor page(s)."
            )
        else:
            lines.append("No Meta Ad Library data available.")

        lines.append("Google Ads competitor data is not available via any public API.")

        return " ".join(lines)
