import asyncio
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.agents.base import BaseAgent
from app.config import settings
from app.db import SessionLocal
from app.integrations import reddit_client
from app.integrations.wp_connector import fetch_pages
from app.models import AuditRun, Client, Website
from app.security import decrypt_secret

MAX_PAGES = 50  # a real cap, not "every page" literally - bounds runtime/cost on large sites
THIN_CONTENT_WORD_THRESHOLD = 300
REQUEST_TIMEOUT = 10.0
LINK_CHECK_CONCURRENCY = 10
OTHER_PAGESPEED_PAGES = 2  # homepage + this many more get a Core Web Vitals check

PAGESPEED_ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
GOOGLE_SEARCH_ENDPOINT = "https://www.googleapis.com/customsearch/v1"
MAX_KEYWORDS = 5
RESULTS_PER_KEYWORD = 10  # buffer so dropping the client's own domain still leaves a full page
TOP_DOMAINS_PER_KEYWORD = 5
MAX_COMPETITOR_DOMAINS = 5
MAX_GOOGLE_RANK_CHECK = 10  # how many results deep to look for the site's own domain

# high/medium/low, not the old critical/warning/info - this run replaces that vocabulary.
SEVERITY_WEIGHTS = {"high": 10, "medium": 5, "low": 2}


class AuditAgent(BaseAgent):
    """Website audit agent. Input is just {website_id, audit_run_id?, target_keywords?} -
    this agent owns its own DB access (loading the Website/Client, decrypting the
    connector token, and writing the finished result back to audit_runs) rather than
    having a caller assemble everything into the payload.
    """

    name = "audit_agent"
    trigger_type = "cron"

    async def run(self, payload: dict) -> dict:
        website_id = payload["website_id"]
        audit_run_id = payload.get("audit_run_id")
        extra_keywords = payload.get("target_keywords") or []

        db = SessionLocal()
        try:
            website = db.get(Website, website_id)
            if website is None:
                raise ValueError(f"Website {website_id} not found")
            client = db.get(Client, website.client_id)
            url = website.url
            connection_status = website.connection_status
            access_token = (
                decrypt_secret(website.access_token_encrypted)
                if website.access_token_encrypted
                else None
            )
            brand_name = client.name if client else None
        finally:
            db.close()

        keywords = ([brand_name] if brand_name else []) + list(extra_keywords)

        issues: list[dict] = []

        pages_data: list[dict] | None = None
        if connection_status == "connected" and access_token:
            pages_data, plugin_issues = await self._fetch_pages_via_plugin(url, access_token)
            issues.extend(plugin_issues)

        if pages_data is None:
            pages_data, crawl_issues = await self._crawl_pages(url)
            issues.extend(crawl_issues)

        page_reports, analysis_issues, analyzed_pages = await self._analyze_pages(pages_data, url)
        issues.extend(analysis_issues)

        page_speed = await self._fetch_pagespeed_for_pages(url, analyzed_pages, issues)

        google_rankings = await self._check_google_rankings(url, keywords, issues)
        competitor_gaps, competitor_issues = await self._find_competitors(keywords, url)
        issues.extend(competitor_issues)

        reddit = await self._check_reddit(url, brand_name, keywords, issues)
        report = self._build_ai_audit_report(
            url=url,
            brand_name=brand_name,
            analyzed_pages=analyzed_pages,
            page_reports=page_reports,
            page_speed=page_speed,
            issues=issues,
            google_rankings=google_rankings,
            competitor_gaps=competitor_gaps,
            reddit=reddit,
        )

        performance_scores = [p["performance_score"] for p in page_speed]
        score = self._score(issues, performance_scores)

        result = {
            "score": score,
            "issues": issues,
            "report": report,
            "pages": page_reports,
            "page_speed": page_speed,
            "google_rankings": google_rankings,
            "competitor_gaps": competitor_gaps,
            "reddit": reddit,
            "requires_approval": False,
        }

        if audit_run_id is not None:
            self._write_result(audit_run_id, result)

        return result

    def _write_result(self, audit_run_id: int, result: dict) -> None:
        db = SessionLocal()
        try:
            audit_run = db.get(AuditRun, audit_run_id)
            if audit_run is None:
                return
            audit_run.status = "complete"
            audit_run.score = result["score"]
            audit_run.issues_json = {
                "items": result["issues"],
                "report": result["report"],
                "pages": result["pages"],
                "page_speed": result["page_speed"],
                "google_rankings": result["google_rankings"],
            }
            audit_run.competitor_gaps_json = result["competitor_gaps"]
            audit_run.reddit_json = result["reddit"]
            audit_run.completed_at = datetime.now(timezone.utc)
            db.commit()
        finally:
            db.close()

    # ------------------------------------------------------------------
    # Page data collection: connector plugin (rich, direct) or crawl (fallback)
    # ------------------------------------------------------------------

    async def _fetch_pages_via_plugin(
        self, url: str, access_token: str
    ) -> tuple[list[dict] | None, list[dict]]:
        data, error = await fetch_pages(url, access_token)

        if data is None:
            return None, [
                {
                    "type": "plugin_fetch_failed",
                    "severity": "medium",
                    "detail": f"Could not fetch pages via the connector plugin ({error}); "
                    "falling back to crawling the site directly.",
                    "page": None,
                }
            ]

        pages = [
            {
                "url": p.get("url"),
                "title": p.get("title"),
                "meta_title": p.get("meta_title") or p.get("title"),
                "meta_description": p.get("meta_description"),
                "content_html": p.get("content") or "",
                "source": "plugin",
                # Raw post_content excludes the theme wrapper, so it typically has no
                # <h1>/rendered images - structural checks below skip plugin-sourced pages.
                "full_page": False,
            }
            for p in data
            if isinstance(p, dict) and p.get("url")
        ]
        return pages, []

    async def _crawl_pages(self, start_url: str) -> tuple[list[dict], list[dict]]:
        base_netloc = urlparse(start_url).netloc
        visited: set[str] = set()
        to_visit: list[str] = [start_url]
        pages: list[dict] = []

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
                meta_description_tag = soup.find("meta", attrs={"name": "description"})
                meta_description = (
                    (meta_description_tag.get("content") or "").strip() or None
                    if meta_description_tag
                    else None
                )

                pages.append(
                    {
                        "url": page_url,
                        "title": title,
                        "meta_title": title,  # no separate SEO title available via scraping
                        "meta_description": meta_description,
                        "content_html": response.text,
                        "source": "crawl",
                        "full_page": True,
                    }
                )

                for a in soup.find_all("a", href=True):
                    href = a["href"].strip()
                    if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                        continue
                    absolute = urljoin(page_url, href)
                    if (
                        urlparse(absolute).netloc == base_netloc
                        and absolute not in visited
                        and absolute not in to_visit
                    ):
                        to_visit.append(absolute)

        return pages, []

    # ------------------------------------------------------------------
    # Per-page analysis: works the same whether pages came from the plugin or a crawl
    # ------------------------------------------------------------------

    async def _analyze_pages(
        self, pages_data: list[dict], base_url: str
    ) -> tuple[list[dict], list[dict], list[dict]]:
        issues: list[dict] = []
        analyzed: list[dict] = []
        links_by_page: dict[str, list[str]] = {}

        for page in pages_data:
            soup = BeautifulSoup(page.get("content_html") or "", "html.parser")
            word_count = len(soup.get_text(separator=" ", strip=True).split())
            links: list[str] = []
            for a in soup.find_all("a", href=True):
                href = a["href"].strip()
                if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                    continue
                links.append(urljoin(page["url"], href))
            links_by_page[page["url"]] = links

            analyzed.append(
                {
                    **page,
                    "word_count": word_count,
                    "has_h1": soup.find("h1") is not None,
                    "image_count": len(soup.find_all("img")),
                    "images_missing_alt": sum(
                        1 for img in soup.find_all("img") if not img.get("alt", "").strip()
                    ),
                }
            )

        page_reports = {p["url"]: {"url": p["url"], "tags": [], "suggestions": []} for p in analyzed}

        def flag(page_url: str, tag: str, suggestion: str, issue_type: str, severity: str, detail: str) -> None:
            page_reports[page_url]["tags"].append(tag)
            page_reports[page_url]["suggestions"].append(suggestion)
            issues.append(
                {"type": issue_type, "severity": severity, "detail": detail, "page": page_url}
            )

        for page in analyzed:
            if not page.get("meta_title") and not page.get("title"):
                flag(
                    page["url"],
                    "missing-title",
                    "Add a title for this page.",
                    "missing_title",
                    "high",
                    f"Missing title: {page['url']}",
                )
            if not page.get("meta_description"):
                flag(
                    page["url"],
                    "missing-meta-description",
                    "Add a meta description summarizing this page's content.",
                    "missing_meta_description",
                    "medium",
                    f"Missing meta description: {page['url']}",
                )
            if page["word_count"] < THIN_CONTENT_WORD_THRESHOLD:
                flag(
                    page["url"],
                    "thin-content",
                    f"Expand this page's content - only {page['word_count']} words found; "
                    f"aim for at least {THIN_CONTENT_WORD_THRESHOLD}.",
                    "thin_content",
                    "medium",
                    f"Only {page['word_count']} words: {page['url']}",
                )
            if page["full_page"] and not page["has_h1"]:
                flag(
                    page["url"],
                    "missing-h1",
                    "Add an <h1> heading to this page.",
                    "missing_h1",
                    "low",
                    f"Missing <h1>: {page['url']}",
                )
            if page["full_page"] and page["images_missing_alt"]:
                flag(
                    page["url"],
                    "images-missing-alt",
                    f"Add alt text to {page['images_missing_alt']} image(s) for "
                    "accessibility and SEO.",
                    "images_missing_alt",
                    "low",
                    f"{page['images_missing_alt']} image(s) missing alt text: {page['url']}",
                )
            if page["full_page"] and page.get("image_count", 0) == 0:
                flag(
                    page["url"],
                    "no-images",
                    "Add useful supporting visuals where they help explain the offer or topic.",
                    "no_supporting_images",
                    "low",
                    f"No visible images found: {page['url']}",
                )

        for field, tag, issue_type, severity in (
            ("meta_title", "duplicate-meta-title", "duplicate_meta_title", "medium"),
            ("meta_description", "duplicate-meta-description", "duplicate_meta_description", "low"),
        ):
            groups: dict[str, list[str]] = {}
            for page in analyzed:
                value = page.get(field)
                if value:
                    groups.setdefault(value, []).append(page["url"])
            for value, urls in groups.items():
                if len(urls) <= 1:
                    continue
                issues.append(
                    {
                        "type": issue_type,
                        "severity": severity,
                        "detail": f"{field.replace('_', ' ')} '{value}' reused on {len(urls)} pages",
                        "data": urls,
                        "page": None,
                    }
                )
                for page_url in urls:
                    page_reports[page_url]["tags"].append(tag)
                    page_reports[page_url]["suggestions"].append(
                        f"This {field.replace('_', ' ')} is duplicated across {len(urls)} "
                        "pages - make it unique."
                    )

        unique_links = {link for links in links_by_page.values() for link in links}
        broken = await self._check_broken_links(list(unique_links))
        for page_url, links in links_by_page.items():
            for link in links:
                if link in broken:
                    status = broken[link]
                    page_reports[page_url]["tags"].append("broken-link")
                    page_reports[page_url]["suggestions"].append(
                        f"Fix or remove the broken link to {link}."
                    )
                    issues.append(
                        {
                            "type": "broken_link",
                            "severity": "medium",
                            "detail": f"Broken link ({status or 'request failed'}): {link}",
                            "page": page_url,
                        }
                    )

        return list(page_reports.values()), issues, analyzed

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

    # ------------------------------------------------------------------
    # Performance
    # ------------------------------------------------------------------

    async def _fetch_pagespeed_for_pages(
        self, base_url: str, pages: list[dict], issues: list[dict]
    ) -> list[dict]:
        other_urls = [
            p["url"] for p in pages if p["url"].rstrip("/") != base_url.rstrip("/")
        ][:OTHER_PAGESPEED_PAGES]
        targets = [base_url, *other_urls]

        results = []
        for target in targets:
            core_web_vitals, performance_score = await self._fetch_pagespeed(target)
            if core_web_vitals is None:
                issues.append(
                    {
                        "type": "core_web_vitals_unavailable",
                        "severity": "low",
                        "detail": f"PageSpeed Insights unavailable for {target}.",
                        "page": target,
                    }
                )
            elif performance_score is not None and performance_score < 50:
                issues.append(
                    {
                        "type": "poor_mobile_performance",
                        "severity": "high",
                        "detail": f"Mobile PageSpeed score is {round(performance_score)} for {target}.",
                        "page": target,
                    }
                )
            elif performance_score is not None and performance_score < 80:
                issues.append(
                    {
                        "type": "mobile_performance_needs_work",
                        "severity": "medium",
                        "detail": f"Mobile PageSpeed score is {round(performance_score)} for {target}.",
                        "page": target,
                    }
                )
            results.append(
                {
                    "url": target,
                    "core_web_vitals": core_web_vitals,
                    "performance_score": performance_score,
                }
            )
        return results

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
        }

        return core_web_vitals, psi_score

    # ------------------------------------------------------------------
    # Google: ranking position + competitor domains
    # ------------------------------------------------------------------

    async def _check_google_rankings(
        self, url: str, keywords: list[str], issues: list[dict]
    ) -> list[dict]:
        if not settings.google_search_api_key or not settings.google_search_engine_id:
            issues.append(
                {
                    "type": "google_ranking_unavailable",
                    "severity": "low",
                    "detail": "Google Custom Search API not configured; skipped ranking check.",
                    "page": None,
                }
            )
            return []

        if not keywords:
            issues.append(
                {
                    "type": "google_ranking_keywords_missing",
                    "severity": "low",
                    "detail": "No brand name or target keywords available; skipped ranking check.",
                    "page": None,
                }
            )
            return []

        own_domain = self._normalize_domain(url)
        rankings: list[dict] = []

        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            for keyword in keywords[:MAX_KEYWORDS]:
                try:
                    response = await client.get(
                        GOOGLE_SEARCH_ENDPOINT,
                        params={
                            "key": settings.google_search_api_key,
                            "cx": settings.google_search_engine_id,
                            "q": keyword,
                            "num": MAX_GOOGLE_RANK_CHECK,
                        },
                    )
                    response.raise_for_status()
                    data = response.json()
                except (httpx.HTTPError, ValueError):
                    issues.append(
                        {
                            "type": "google_ranking_check_failed",
                            "severity": "low",
                            "detail": f"Google ranking check failed for keyword '{keyword}'.",
                            "page": None,
                        }
                    )
                    continue

                items = data.get("items", [])
                rank = None
                result_url = None
                for position, item in enumerate(items, start=1):
                    link = item.get("link")
                    if link and self._normalize_domain(link) == own_domain:
                        rank = position
                        result_url = link
                        break

                rankings.append(
                    {
                        "keyword": keyword,
                        "rank": rank,
                        "result_url": result_url,
                        "checked_top": len(items),
                    }
                )

        return rankings

    async def _find_competitors(
        self, keywords: list[str], own_url: str
    ) -> tuple[list[dict], list[dict]]:
        issues: list[dict] = []

        if not settings.google_search_api_key or not settings.google_search_engine_id:
            issues.append(
                {
                    "type": "competitor_search_unavailable",
                    "severity": "low",
                    "detail": "Google Custom Search API not configured; skipped competitor discovery.",
                    "page": None,
                }
            )
            return [], issues

        if not keywords:
            issues.append(
                {
                    "type": "competitor_keywords_missing",
                    "severity": "low",
                    "detail": "No brand name or target keywords available; skipped competitor discovery.",
                    "page": None,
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
                            "severity": "low",
                            "detail": f"Google search failed for keyword '{keyword}'.",
                            "page": None,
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

    # ------------------------------------------------------------------
    # Reddit
    # ------------------------------------------------------------------

    async def _check_reddit(
        self, url: str, brand_name: str | None, keywords: list[str], issues: list[dict]
    ) -> dict:
        topic = brand_name or (keywords[0] if keywords else None) or "your business"
        not_found = {
            "found": False,
            "post": None,
            "suggestion": f"No Reddit presence found — consider posting about {topic}",
        }

        if not reddit_client.is_configured():
            issues.append(
                {
                    "type": "reddit_check_unavailable",
                    "severity": "low",
                    "detail": "Reddit API credentials not configured; skipped Reddit check.",
                    "page": None,
                }
            )
            return not_found

        domain = self._normalize_domain(url)
        queries = [f"url:{domain}"]
        if brand_name:
            queries.append(brand_name)

        try:
            posts = await reddit_client.search_posts_multi(queries, limit_per_query=1)
        except reddit_client.RedditClientError:
            issues.append(
                {
                    "type": "reddit_check_failed",
                    "severity": "low",
                    "detail": "Could not query the Reddit API.",
                    "page": None,
                }
            )
            return not_found

        if posts:
            post = posts[0]
            return {
                "found": True,
                "post": {
                    "title": post["title"],
                    "link": post["url"],
                    "subreddit": post["subreddit"],
                },
                "suggestion": None,
            }

        return not_found

    def _build_ai_audit_report(
        self,
        url: str,
        brand_name: str | None,
        analyzed_pages: list[dict],
        page_reports: list[dict],
        page_speed: list[dict],
        issues: list[dict],
        google_rankings: list[dict],
        competitor_gaps: list[dict],
        reddit: dict,
    ) -> dict:
        issue_counts = Counter(issue.get("type", "unknown") for issue in issues)
        severity_counts = Counter(issue.get("severity", "low") for issue in issues)
        pages_by_url = {page["url"]: page for page in analyzed_pages}
        total_words = sum(page.get("word_count", 0) for page in analyzed_pages)
        avg_words = round(total_words / len(analyzed_pages)) if analyzed_pages else 0
        total_images = sum(page.get("image_count", 0) for page in analyzed_pages)
        total_missing_alt = sum(page.get("images_missing_alt", 0) for page in analyzed_pages)
        speed_scores = [item["performance_score"] for item in page_speed if item["performance_score"] is not None]
        avg_speed = round(sum(speed_scores) / len(speed_scores)) if speed_scores else None

        weak_pages = sorted(
            analyzed_pages,
            key=lambda page: (page.get("word_count", 0), page.get("images_missing_alt", 0)),
        )[:5]

        priority_actions = []
        if issue_counts["missing_meta_description"]:
            priority_actions.append(
                f"Write unique meta descriptions for {issue_counts['missing_meta_description']} page(s)."
            )
        if issue_counts["thin_content"]:
            priority_actions.append(
                f"Expand {issue_counts['thin_content']} thin page(s) with clearer benefits, proof, FAQs, and calls to action."
            )
        if total_missing_alt:
            priority_actions.append(
                f"Add descriptive alt text to {total_missing_alt} image(s)."
            )
        if avg_speed is not None and avg_speed < 80:
            priority_actions.append(
                "Improve mobile speed by compressing images, reducing render-blocking scripts, and caching static assets."
            )
        if not priority_actions:
            priority_actions.append("Keep publishing useful content and monitor speed, metadata, and internal links monthly.")

        blog_topics = self._suggest_blog_topics(brand_name, analyzed_pages, competitor_gaps)

        return {
            "summary": {
                "site": url,
                "brand": brand_name,
                "pages_checked": len(analyzed_pages),
                "overall_status": self._status_from_counts(severity_counts, avg_speed),
                "average_words_per_page": avg_words,
                "average_mobile_speed": avg_speed,
            },
            "priority_actions": priority_actions[:6],
            "text_content": {
                "status": self._section_status(
                    issue_counts["thin_content"] + issue_counts["missing_meta_description"]
                ),
                "findings": [
                    f"Average page depth is {avg_words} words.",
                    f"{issue_counts['thin_content']} page(s) are below {THIN_CONTENT_WORD_THRESHOLD} words.",
                    f"{issue_counts['missing_meta_description']} page(s) are missing meta descriptions.",
                ],
                "recommendations": [
                    "Make each key page answer who it is for, what problem it solves, why it is trustworthy, and what to do next.",
                    "Add specific proof: services, locations, examples, testimonials, FAQs, and internal links.",
                    "Give every important page a unique meta title and description aligned to search intent.",
                ],
            },
            "images": {
                "status": self._section_status(total_missing_alt),
                "findings": [
                    f"{total_images} image(s) detected across checked full pages.",
                    f"{total_missing_alt} image(s) are missing alt text.",
                ],
                "recommendations": [
                    "Use original, relevant images that explain the service/product instead of decorative stock imagery.",
                    "Compress large images and serve modern formats such as WebP where possible.",
                    "Write alt text that describes the image naturally and supports accessibility.",
                ],
            },
            "blog_strategy": {
                "status": "needs-work" if len(blog_topics) else "monitor",
                "findings": [
                    "Blog recommendations are based on current page coverage, thin-content signals, and competitor discovery.",
                    f"{len(competitor_gaps)} competitor domain(s) were suggested for comparison.",
                ],
                "recommended_topics": blog_topics,
            },
            "speed": {
                "status": "needs-work" if avg_speed is not None and avg_speed < 80 else "good",
                "findings": [
                    f"Average mobile PageSpeed score: {avg_speed if avg_speed is not None else 'not available'}.",
                    *[
                        f"{item['url']}: {round(item['performance_score'])}/100"
                        for item in page_speed
                        if item.get("performance_score") is not None
                    ],
                ],
                "recommendations": [
                    "Optimize the largest contentful element, usually hero images or large above-the-fold media.",
                    "Defer non-critical JavaScript and remove unused plugin/theme assets.",
                    "Enable page caching, browser caching, compression, and CDN delivery.",
                ],
            },
            "search_visibility": {
                "findings": [
                    f"{len(google_rankings)} keyword ranking check(s) completed.",
                    "Reddit presence found." if reddit.get("found") else reddit.get("suggestion", "Reddit check unavailable."),
                ],
                "recommendations": [
                    "Use confirmed competitor sites to identify missing service pages and blog topics.",
                    "Create internally linked articles that support high-value service or landing pages.",
                ],
            },
            "page_recommendations": [
                {
                    "url": page["url"],
                    "word_count": page.get("word_count", 0),
                    "images_missing_alt": page.get("images_missing_alt", 0),
                    "suggestions": next(
                        (report.get("suggestions", []) for report in page_reports if report["url"] == page["url"]),
                        [],
                    )[:5],
                }
                for page in weak_pages
                if page["url"] in pages_by_url
            ],
        }

    @staticmethod
    def _status_from_counts(severity_counts: Counter, avg_speed: int | None) -> str:
        if severity_counts["high"] or (avg_speed is not None and avg_speed < 50):
            return "needs urgent attention"
        if severity_counts["medium"] or (avg_speed is not None and avg_speed < 80):
            return "needs improvement"
        return "healthy"

    @staticmethod
    def _section_status(problem_count: int) -> str:
        if problem_count >= 5:
            return "needs-work"
        if problem_count > 0:
            return "monitor"
        return "good"

    def _suggest_blog_topics(
        self, brand_name: str | None, analyzed_pages: list[dict], competitor_gaps: list[dict]
    ) -> list[str]:
        site_name = brand_name or "your business"
        thin_pages = [page for page in analyzed_pages if page.get("word_count", 0) < THIN_CONTENT_WORD_THRESHOLD]
        topics = [
            f"How to choose the right {site_name} solution for your needs",
            f"{site_name}: common questions answered before you get started",
            f"Beginner's guide to {site_name} services, pricing, and expected results",
        ]
        for page in thin_pages[:2]:
            path = urlparse(page["url"]).path.strip("/") or "homepage"
            topics.append(f"Complete guide to {path.replace('-', ' ')}")
        for gap in competitor_gaps[:2]:
            topics.append(f"What customers compare when choosing between {site_name} and {gap['domain']}")
        return topics[:6]

    def _score(self, issues: list[dict], performance_scores: list[float | None]) -> int:
        penalty = sum(SEVERITY_WEIGHTS.get(issue.get("severity"), 0) for issue in issues)
        crawl_score = max(0, 100 - penalty)

        valid_scores = [s for s in performance_scores if s is not None]
        if valid_scores:
            avg_performance = sum(valid_scores) / len(valid_scores)
            blended = 0.6 * crawl_score + 0.4 * avg_performance
        else:
            blended = crawl_score

        return round(max(0, min(100, blended)))
