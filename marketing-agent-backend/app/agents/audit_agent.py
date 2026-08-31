import asyncio
from collections import Counter
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.agents.base import BaseAgent
from app.config import settings

MAX_PAGES = 20
THIN_CONTENT_WORD_THRESHOLD = 300
REQUEST_TIMEOUT = 10.0
LINK_CHECK_CONCURRENCY = 10

PAGESPEED_ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
GOOGLE_SEARCH_ENDPOINT = "https://www.googleapis.com/customsearch/v1"
MAX_KEYWORDS = 5
RESULTS_PER_KEYWORD = 10  # buffer so dropping the client's own domain still leaves a full page
TOP_DOMAINS_PER_KEYWORD = 5
MAX_COMPETITOR_DOMAINS = 5

# Penalty applied per issue when scoring, by severity. "info" issues (e.g. a
# PageSpeed/plugin report) just carry data and shouldn't move the score.
SEVERITY_WEIGHTS = {"critical": 10, "warning": 4, "info": 0}


class AuditAgent(BaseAgent):
    name = "audit_agent"
    trigger_type = "cron"

    async def run(self, payload: dict) -> dict:
        url = payload["url"]
        cms_type = payload.get("cms_type")

        crawl_result = await self._crawl_site(url)
        issues: list[dict] = list(crawl_result["issues"])

        core_web_vitals, psi_score = await self._fetch_pagespeed(url)
        issues.append(
            {
                "type": "core_web_vitals_report",
                "severity": "info",
                "detail": (
                    "PageSpeed Insights results."
                    if core_web_vitals
                    else "PageSpeed Insights unavailable."
                ),
                "data": core_web_vitals,
            }
        )

        if cms_type == "wordpress":
            wp_username = payload.get("wp_username")
            wp_app_password = payload.get("wp_app_password")
            if wp_username and wp_app_password:
                plugins = await self._fetch_wp_plugins(url, wp_username, wp_app_password)
                issues.append(
                    {
                        "type": "wordpress_plugins_report",
                        "severity": "info",
                        "detail": (
                            "Installed WordPress plugins."
                            if plugins is not None
                            else "Could not read plugins via the WordPress REST API."
                        ),
                        "data": plugins,
                    }
                )
            else:
                issues.append(
                    {
                        "type": "wordpress_credentials_missing",
                        "severity": "info",
                        "detail": "No WordPress application password on file; skipped plugin audit.",
                    }
                )

        target_keywords = payload.get("target_keywords") or []
        competitor_gaps, competitor_issues = await self._find_competitors(target_keywords, url)
        issues.extend(competitor_issues)

        score = self._score(issues, psi_score)

        return {
            "score": score,
            "issues": issues,
            "competitor_gaps": competitor_gaps,
            "requires_approval": False,
        }

    async def _crawl_site(self, start_url: str) -> dict:
        base_netloc = urlparse(start_url).netloc

        visited: set[str] = set()
        to_visit: list[str] = [start_url]
        pages: list[dict] = []
        links_seen: set[tuple[str, str]] = set()  # (source_page_url, link)

        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
            while to_visit and len(visited) < MAX_PAGES:
                page_url = to_visit.pop(0)
                if page_url in visited:
                    continue
                visited.add(page_url)

                try:
                    response = await client.get(page_url)
                    response.raise_for_status()
                except httpx.HTTPError:
                    continue

                if "text/html" not in response.headers.get("content-type", ""):
                    continue

                soup = BeautifulSoup(response.text, "html.parser")
                title_tag = soup.find("title")
                title = title_tag.get_text(strip=True) if title_tag else None
                meta_description = soup.find("meta", attrs={"name": "description"})
                has_meta_description = bool(
                    meta_description and meta_description.get("content", "").strip()
                )
                word_count = len(soup.get_text(separator=" ", strip=True).split())

                pages.append(
                    {
                        "url": page_url,
                        "title": title,
                        "has_meta_description": has_meta_description,
                        "word_count": word_count,
                    }
                )

                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                        continue
                    absolute = urljoin(page_url, href)
                    links_seen.add((page_url, absolute))
                    if (
                        urlparse(absolute).netloc == base_netloc
                        and absolute not in visited
                        and absolute not in to_visit
                    ):
                        to_visit.append(absolute)

        issues: list[dict] = []

        for page in pages:
            if not page["title"]:
                issues.append(
                    {
                        "type": "missing_title",
                        "severity": "critical",
                        "detail": f"Missing <title>: {page['url']}",
                    }
                )
            if not page["has_meta_description"]:
                issues.append(
                    {
                        "type": "missing_meta_description",
                        "severity": "warning",
                        "detail": f"Missing meta description: {page['url']}",
                    }
                )
            if page["word_count"] < THIN_CONTENT_WORD_THRESHOLD:
                issues.append(
                    {
                        "type": "thin_content",
                        "severity": "warning",
                        "detail": f"Only {page['word_count']} words: {page['url']}",
                    }
                )

        title_groups: dict[str, list[str]] = {}
        for page in pages:
            if page["title"]:
                title_groups.setdefault(page["title"], []).append(page["url"])
        for title, urls in title_groups.items():
            if len(urls) > 1:
                issues.append(
                    {
                        "type": "duplicate_title",
                        "severity": "warning",
                        "detail": f"Title '{title}' reused on {len(urls)} pages",
                        "data": urls,
                    }
                )

        broken = await self._check_broken_links([link for _, link in links_seen])
        link_sources: dict[str, list[str]] = {}
        for source, link in links_seen:
            link_sources.setdefault(link, []).append(source)
        for link, status in broken.items():
            issues.append(
                {
                    "type": "broken_link",
                    "severity": "warning",
                    "detail": f"Broken link ({status or 'request failed'}): {link}",
                    "data": {"referenced_on": link_sources.get(link, [])},
                }
            )

        return {"pages": pages, "issues": issues}

    async def _check_broken_links(self, links: list[str]) -> dict[str, int]:
        unique_links = list(dict.fromkeys(links))
        semaphore = asyncio.Semaphore(LINK_CHECK_CONCURRENCY)
        broken: dict[str, int] = {}

        async def check(client: httpx.AsyncClient, link: str) -> None:
            async with semaphore:
                try:
                    response = await client.head(link)
                    if response.status_code >= 400:
                        response = await client.get(link)
                except httpx.HTTPError:
                    broken[link] = 0
                    return
                if response.status_code >= 400:
                    broken[link] = response.status_code

        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
            await asyncio.gather(*(check(client, link) for link in unique_links))

        return broken

    async def _fetch_pagespeed(self, url: str) -> tuple[dict | None, float | None]:
        params = {"url": url, "category": "PERFORMANCE", "strategy": "mobile"}
        if settings.pagespeed_api_key:
            params["key"] = settings.pagespeed_api_key

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(PAGESPEED_ENDPOINT, params=params)
                response.raise_for_status()
                data = response.json()
        except (httpx.HTTPError, ValueError):
            return None, None

        lighthouse = data.get("lighthouseResult", {})
        audits = lighthouse.get("audits", {})
        performance = lighthouse.get("categories", {}).get("performance", {}).get("score")
        psi_score = performance * 100 if performance is not None else None

        core_web_vitals = {
            "largest_contentful_paint": audits.get("largest-contentful-paint", {}).get(
                "displayValue"
            ),
            "cumulative_layout_shift": audits.get("cumulative-layout-shift", {}).get(
                "displayValue"
            ),
            "total_blocking_time": audits.get("total-blocking-time", {}).get("displayValue"),
            "performance_score": psi_score,
        }

        return core_web_vitals, psi_score

    async def _fetch_wp_plugins(
        self, site_url: str, username: str, app_password: str
    ) -> list[dict] | None:
        endpoint = urljoin(site_url.rstrip("/") + "/", "wp-json/wp/v2/plugins")
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                response = await client.get(endpoint, auth=(username, app_password))
                response.raise_for_status()
                plugins = response.json()
        except (httpx.HTTPError, ValueError):
            return None

        if not isinstance(plugins, list):
            return None

        # WP core's /wp/v2/plugins schema doesn't expose a last-updated
        # timestamp per plugin, only what's installed right now.
        return [
            {
                "plugin": p.get("plugin"),
                "name": p.get("name"),
                "version": p.get("version"),
                "status": p.get("status"),
            }
            for p in plugins
            if isinstance(p, dict)
        ]

    async def _find_competitors(
        self, keywords: list[str], own_url: str
    ) -> tuple[list[dict], list[dict]]:
        issues: list[dict] = []

        if not settings.google_search_api_key or not settings.google_search_engine_id:
            issues.append(
                {
                    "type": "competitor_search_unavailable",
                    "severity": "info",
                    "detail": "Google Custom Search API not configured; skipped competitor discovery.",
                }
            )
            return [], issues

        if not keywords:
            issues.append(
                {
                    "type": "competitor_keywords_missing",
                    "severity": "info",
                    "detail": "No target keywords provided; skipped competitor discovery.",
                }
            )
            return [], issues

        own_domain = self._normalize_domain(own_url)
        domain_counts: Counter[str] = Counter()

        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            for keyword in keywords[:MAX_KEYWORDS]:
                try:
                    response = await client.get(
                        GOOGLE_SEARCH_ENDPOINT,
                        params={
                            "key": settings.google_search_api_key,
                            "cx": settings.google_search_engine_id,
                            "q": keyword,
                            "num": RESULTS_PER_KEYWORD,
                        },
                    )
                    response.raise_for_status()
                    data = response.json()
                except (httpx.HTTPError, ValueError):
                    issues.append(
                        {
                            "type": "competitor_search_failed",
                            "severity": "info",
                            "detail": f"Google search failed for keyword '{keyword}'.",
                        }
                    )
                    continue

                seen_for_keyword: set[str] = set()
                for item in data.get("items", []):
                    link = item.get("link")
                    if not link:
                        continue
                    domain = self._normalize_domain(link)
                    if not domain or domain == own_domain or domain in seen_for_keyword:
                        continue
                    seen_for_keyword.add(domain)
                    domain_counts[domain] += 1
                    if len(seen_for_keyword) >= TOP_DOMAINS_PER_KEYWORD:
                        break

        competitor_gaps = [
            {"domain": domain, "frequency": frequency, "confirmed": False}
            for domain, frequency in domain_counts.most_common(MAX_COMPETITOR_DOMAINS)
        ]

        return competitor_gaps, issues

    @staticmethod
    def _normalize_domain(url: str) -> str:
        netloc = urlparse(url if "//" in url else f"//{url}").netloc.lower()
        return netloc[4:] if netloc.startswith("www.") else netloc

    def _score(self, issues: list[dict], psi_score: float | None) -> int:
        penalty = sum(SEVERITY_WEIGHTS.get(issue["severity"], 0) for issue in issues)
        crawl_score = max(0, 100 - penalty)

        blended = crawl_score if psi_score is None else 0.6 * crawl_score + 0.4 * psi_score
        return round(max(0, min(100, blended)))
