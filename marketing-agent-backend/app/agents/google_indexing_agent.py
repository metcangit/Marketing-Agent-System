import re
from datetime import datetime, timezone
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.agents.base import BaseAgent
from app.config import settings
from app.db import SessionLocal
from app.integrations.wp_connector import fetch_pages
from app.models import Client, GoogleAudit, Website
from app.security import decrypt_secret

REQUEST_TIMEOUT = 10.0
GOOGLE_SEARCH_ENDPOINT = "https://www.googleapis.com/customsearch/v1"
COMMON_SITEMAP_PATHS = ("sitemap.xml", "sitemap_index.xml", "wp-sitemap.xml")
MAX_PAGES_TO_CHECK = 10
MAX_CRAWL_LINKS = 50

SEVERITY_WEIGHTS = {"high": 15, "medium": 7, "low": 3}
SEVERITY_ORDER = {"high": 3, "medium": 2, "low": 1}


class GoogleIndexingAgent(BaseAgent):
    """Audits a site's Google indexing/search-visibility posture: robots.txt,
    XML sitemap, an estimated indexed-page count via the site: search
    operator, and per-page canonical/noindex/title/meta-description checks.

    Note on "indexing status": there's no authoritative signal available here
    without the client granting Search Console access (OAuth + site
    ownership verification), which this system doesn't have. The site:
    operator via Google's Custom Search API is the best available proxy
    without that - reported as an estimate, not a fact.
    """

    name = "google_indexing_agent"
    trigger_type = "cron"

    async def run(self, payload: dict) -> dict:
        website_id = payload["website_id"]
        audit_id = payload.get("audit_id")

        db = SessionLocal()
        try:
            website = db.get(Website, website_id)
            if website is None:
                raise ValueError(f"Website {website_id} not found")
            client_row = db.get(Client, website.client_id)
            url = website.url
            connection_status = website.connection_status
            access_token = (
                decrypt_secret(website.access_token_encrypted)
                if website.access_token_encrypted
                else None
            )
            brand_name = client_row.name if client_row else None
        finally:
            db.close()

        issues: list[dict] = []

        robots, robots_issues = await self._check_robots_txt(url)
        issues.extend(robots_issues)

        sitemap, sitemap_issues = await self._check_sitemap(url, robots.get("sitemap_urls", []))
        issues.extend(sitemap_issues)

        indexing, indexing_issues = await self._check_site_search(url, brand_name)
        issues.extend(indexing_issues)

        candidate_urls = await self._get_candidate_urls(url, connection_status, access_token)
        pages_html = await self._fetch_pages_html(candidate_urls)
        page_reports, page_issues = self._analyze_pages(pages_html)
        issues.extend(page_issues)

        issues.sort(key=lambda i: SEVERITY_ORDER.get(i["severity"], 0), reverse=True)
        score = self._score(issues)

        result = {
            "score": score,
            "issues": issues,
            "robots": robots,
            "sitemap": sitemap,
            "indexing": indexing,
            "pages": page_reports,
            "requires_approval": False,
        }

        if audit_id is not None:
            self._write_result(audit_id, result)

        return result

    def _write_result(self, audit_id: int, result: dict) -> None:
        db = SessionLocal()
        try:
            audit = db.get(GoogleAudit, audit_id)
            if audit is None:
                return
            audit.status = "complete"
            audit.score = result["score"]
            audit.issues_json = result["issues"]
            audit.robots_json = result["robots"]
            audit.sitemap_json = result["sitemap"]
            audit.indexing_json = result["indexing"]
            audit.pages_json = result["pages"]
            audit.completed_at = datetime.now(timezone.utc)
            db.commit()
        finally:
            db.close()

    # ------------------------------------------------------------------
    # robots.txt
    # ------------------------------------------------------------------

    async def _check_robots_txt(self, url: str) -> tuple[dict, list[dict]]:
        issues: list[dict] = []
        robots_url = urljoin(url.rstrip("/") + "/", "robots.txt")

        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
                response = await client.get(robots_url)
        except httpx.HTTPError:
            issues.append(
                {
                    "type": "robots_txt_unreachable",
                    "severity": "medium",
                    "detail": f"Could not fetch {robots_url}. Confirm the site is reachable and "
                    "not blocking automated requests.",
                    "page": None,
                }
            )
            return {"found": False, "url": robots_url, "sitemap_urls": []}, issues

        if response.status_code != 200:
            issues.append(
                {
                    "type": "robots_txt_missing",
                    "severity": "low",
                    "detail": f"No robots.txt at {robots_url} (HTTP {response.status_code}). Not "
                    "required, but add one to give crawlers explicit guidance and a sitemap pointer.",
                    "page": None,
                }
            )
            return {"found": False, "url": robots_url, "sitemap_urls": []}, issues

        text = response.text
        lines = [line.strip() for line in text.splitlines()]
        disallow_all = any(re.match(r"disallow:\s*/\s*$", line, re.IGNORECASE) for line in lines)
        sitemap_lines = [line for line in lines if line.lower().startswith("sitemap:")]
        sitemap_urls = [line.split(":", 1)[1].strip() for line in sitemap_lines if ":" in line]

        if disallow_all:
            issues.append(
                {
                    "type": "robots_disallow_all",
                    "severity": "high",
                    "detail": "robots.txt contains 'Disallow: /', which blocks the entire site "
                    "from being crawled and will remove it from Google's index over time. Remove "
                    "or narrow this rule unless blocking the whole site is intentional.",
                    "page": None,
                }
            )
        if not sitemap_urls:
            issues.append(
                {
                    "type": "robots_missing_sitemap_directive",
                    "severity": "low",
                    "detail": "robots.txt doesn't reference a sitemap. Add a line like "
                    "'Sitemap: https://yoursite.com/sitemap.xml' to help crawlers find it faster.",
                    "page": None,
                }
            )

        return {
            "found": True,
            "url": robots_url,
            "disallow_all": disallow_all,
            "sitemap_urls": sitemap_urls,
            "raw_excerpt": text[:2000],
        }, issues

    # ------------------------------------------------------------------
    # XML sitemap
    # ------------------------------------------------------------------

    async def _check_sitemap(
        self, url: str, robots_sitemap_urls: list[str]
    ) -> tuple[dict, list[dict]]:
        issues: list[dict] = []
        candidates = list(robots_sitemap_urls) + [
            urljoin(url.rstrip("/") + "/", path) for path in COMMON_SITEMAP_PATHS
        ]

        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
            for candidate in candidates:
                try:
                    response = await client.get(candidate)
                except httpx.HTTPError:
                    continue
                if response.status_code != 200:
                    continue

                body_start = response.text[:500].lower()
                is_index = "<sitemapindex" in body_start
                is_urlset = "<urlset" in body_start
                if not (is_index or is_urlset):
                    continue

                url_count = len(re.findall(r"<loc>", response.text, re.IGNORECASE))
                return {
                    "found": True,
                    "url": candidate,
                    "is_sitemap_index": is_index,
                    "url_count": url_count,
                }, issues

        issues.append(
            {
                "type": "sitemap_missing",
                "severity": "high",
                "detail": "No XML sitemap found at robots.txt-referenced locations or common paths "
                "(/sitemap.xml, /sitemap_index.xml, /wp-sitemap.xml). Generate one and submit it "
                "in Google Search Console to speed up discovery and indexing.",
                "page": None,
            }
        )
        return {"found": False, "url": None, "is_sitemap_index": False, "url_count": 0}, issues

    # ------------------------------------------------------------------
    # Indexing / site: search visibility
    # ------------------------------------------------------------------

    async def _check_site_search(
        self, url: str, brand_name: str | None
    ) -> tuple[dict, list[dict]]:
        issues: list[dict] = []
        domain = self._normalize_domain(url)

        if not settings.google_search_api_key or not settings.google_search_engine_id:
            issues.append(
                {
                    "type": "site_search_unavailable",
                    "severity": "low",
                    "detail": "Google Custom Search API not configured; skipped the site: search "
                    "indexing check.",
                    "page": None,
                }
            )
            return {
                "configured": False,
                "estimated_indexed_pages": None,
                "sample_urls": [],
                "note": "Estimated via Google's site: search operator, not Search Console data.",
            }, issues

        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                response = await client.get(
                    GOOGLE_SEARCH_ENDPOINT,
                    params={
                        "key": settings.google_search_api_key,
                        "cx": settings.google_search_engine_id,
                        "q": f"site:{domain}",
                        "num": 10,
                    },
                )
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            issues.append(
                {
                    "type": "site_search_failed",
                    "severity": "low",
                    "detail": f"Google site:{domain} search request failed: {self._google_error_detail(exc.response)}",
                    "page": None,
                }
            )
            return {
                "configured": True,
                "estimated_indexed_pages": None,
                "sample_urls": [],
                "note": "Estimated via Google's site: search operator, not Search Console data.",
            }, issues
        except (httpx.HTTPError, ValueError):
            issues.append(
                {
                    "type": "site_search_failed",
                    "severity": "low",
                    "detail": f"Google site:{domain} search request failed.",
                    "page": None,
                }
            )
            return {
                "configured": True,
                "estimated_indexed_pages": None,
                "sample_urls": [],
                "note": "Estimated via Google's site: search operator, not Search Console data.",
            }, issues

        items = data.get("items", [])
        sample_urls = [item.get("link") for item in items if item.get("link")]
        total_results = data.get("searchInformation", {}).get("totalResults")
        estimated = int(total_results) if total_results and str(total_results).isdigit() else None

        if not items:
            issues.append(
                {
                    "type": "no_indexed_pages_found",
                    "severity": "high",
                    "detail": f"Google's site:{domain} search returned no results, suggesting the "
                    "site may not be indexed at all. Check Google Search Console for crawl errors, "
                    "manual actions, or a noindex directive blocking the whole site.",
                    "page": None,
                }
            )
        elif estimated is not None and estimated < 3:
            issues.append(
                {
                    "type": "low_indexed_page_count",
                    "severity": "medium",
                    "detail": f"Only about {estimated} page(s) appear indexed for site:{domain}. "
                    "Submit a sitemap and use Search Console's URL Inspection tool to request "
                    "indexing for key pages.",
                    "page": None,
                }
            )

        return {
            "configured": True,
            "estimated_indexed_pages": estimated,
            "sample_urls": sample_urls,
            "note": "Estimated via Google's site: search operator, not Search Console data.",
        }, issues

    def _google_error_detail(self, response: httpx.Response) -> str:
        try:
            payload = response.json()
        except ValueError:
            return f"HTTP {response.status_code}."

        error = payload.get("error") if isinstance(payload, dict) else None
        if isinstance(error, dict):
            message = error.get("message")
            status = error.get("status")
            reason = None
            details = error.get("errors")
            if isinstance(details, list) and details and isinstance(details[0], dict):
                reason = details[0].get("reason")
            parts = [f"HTTP {response.status_code}"]
            if status:
                parts.append(str(status))
            if reason:
                parts.append(f"reason={reason}")
            if message:
                parts.append(str(message))
            return "; ".join(parts) + "."

        return f"HTTP {response.status_code}."

    # ------------------------------------------------------------------
    # Per-page: canonical, noindex, title/meta-description search appearance
    # ------------------------------------------------------------------

    async def _get_candidate_urls(
        self, url: str, connection_status: str, access_token: str | None
    ) -> list[str]:
        urls = [url]

        if connection_status == "connected" and access_token:
            data, _ = await fetch_pages(url, access_token)
            if data:
                urls.extend(
                    p.get("url") for p in data if isinstance(p, dict) and p.get("url")
                )
        else:
            try:
                async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
                    home = await client.get(url)
                    home.raise_for_status()
            except httpx.HTTPError:
                home = None

            if home is not None and "text/html" in home.headers.get("content-type", ""):
                soup = BeautifulSoup(home.text, "html.parser")
                base_netloc = urlparse(url).netloc
                for a in soup.find_all("a", href=True)[:MAX_CRAWL_LINKS]:
                    href = a["href"].strip()
                    if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                        continue
                    absolute = urljoin(url, href)
                    if urlparse(absolute).netloc == base_netloc:
                        urls.append(absolute)

        seen: set[str] = set()
        deduped: list[str] = []
        for u in urls:
            if u and u not in seen:
                seen.add(u)
                deduped.append(u)
        return deduped[:MAX_PAGES_TO_CHECK]

    async def _fetch_pages_html(self, urls: list[str]) -> list[dict]:
        pages: list[dict] = []
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
            for u in urls:
                try:
                    response = await client.get(u)
                    response.raise_for_status()
                except httpx.HTTPError:
                    continue
                if "text/html" not in response.headers.get("content-type", ""):
                    continue
                pages.append({"url": u, "html": response.text})
        return pages

    def _analyze_pages(self, pages: list[dict]) -> tuple[list[dict], list[dict]]:
        issues: list[dict] = []
        reports: list[dict] = []

        for page in pages:
            page_url = page["url"]
            soup = BeautifulSoup(page["html"], "html.parser")

            title_tag = soup.find("title")
            title = title_tag.get_text(strip=True) if title_tag else None

            meta_desc_tag = soup.find("meta", attrs={"name": "description"})
            meta_description = (
                (meta_desc_tag.get("content") or "").strip() if meta_desc_tag else None
            ) or None

            canonical_tag = soup.find("link", attrs={"rel": "canonical"})
            canonical_url = canonical_tag.get("href") if canonical_tag else None
            is_self_canonical = bool(canonical_url) and self._urls_match(canonical_url, page_url)

            robots_meta = soup.find(
                "meta", attrs={"name": lambda v: bool(v) and v.lower() in ("robots", "googlebot")}
            )
            robots_content = (robots_meta.get("content") or "").lower() if robots_meta else ""
            has_noindex = "noindex" in robots_content

            reports.append(
                {
                    "url": page_url,
                    "title": title,
                    "title_length": len(title) if title else 0,
                    "meta_description": meta_description,
                    "meta_description_length": len(meta_description) if meta_description else 0,
                    "canonical_url": canonical_url,
                    "is_self_canonical": is_self_canonical,
                    "has_noindex": has_noindex,
                }
            )

            if has_noindex:
                issues.append(
                    {
                        "type": "page_has_noindex",
                        "severity": "high",
                        "detail": "This page has a noindex directive and is excluded from Google's "
                        f"index. Remove it unless this page is intentionally kept out of search: {page_url}",
                        "page": page_url,
                    }
                )
            if not canonical_url:
                issues.append(
                    {
                        "type": "missing_canonical",
                        "severity": "medium",
                        "detail": "No canonical tag found. Add "
                        '<link rel="canonical" href="..."> to prevent duplicate-content '
                        f"issues: {page_url}",
                        "page": page_url,
                    }
                )
            elif not is_self_canonical:
                issues.append(
                    {
                        "type": "canonical_points_elsewhere",
                        "severity": "low",
                        "detail": f"Canonical tag points to a different URL ({canonical_url}) - "
                        f"confirm this is intentional: {page_url}",
                        "page": page_url,
                    }
                )

            if not title:
                issues.append(
                    {
                        "type": "missing_title_tag",
                        "severity": "high",
                        "detail": "No <title> tag - this is the clickable headline shown in "
                        f"Google search results: {page_url}",
                        "page": page_url,
                    }
                )
            elif len(title) > 60:
                issues.append(
                    {
                        "type": "title_too_long",
                        "severity": "low",
                        "detail": f"Title is {len(title)} characters and may be truncated in "
                        f"search results (aim for 60 or fewer): {page_url}",
                        "page": page_url,
                    }
                )

            if not meta_description:
                issues.append(
                    {
                        "type": "missing_meta_description",
                        "severity": "medium",
                        "detail": "No meta description - Google will auto-generate a snippet "
                        f"instead of using your copy: {page_url}",
                        "page": page_url,
                    }
                )
            elif len(meta_description) > 160:
                issues.append(
                    {
                        "type": "meta_description_too_long",
                        "severity": "low",
                        "detail": f"Meta description is {len(meta_description)} characters and "
                        f"may be truncated (aim for 160 or fewer): {page_url}",
                        "page": page_url,
                    }
                )

        return reports, issues

    @staticmethod
    def _urls_match(a: str, b: str) -> bool:
        def strip_www(netloc: str) -> str:
            netloc = netloc.lower()
            return netloc[4:] if netloc.startswith("www.") else netloc

        pa, pb = urlparse(a), urlparse(b)
        return (
            strip_www(pa.netloc) == strip_www(pb.netloc)
            and pa.path.rstrip("/") == pb.path.rstrip("/")
        )

    @staticmethod
    def _normalize_domain(url: str) -> str:
        netloc = urlparse(url if "//" in url else f"//{url}").netloc.lower()
        return netloc[4:] if netloc.startswith("www.") else netloc

    def _score(self, issues: list[dict]) -> int:
        penalty = sum(SEVERITY_WEIGHTS.get(issue.get("severity"), 0) for issue in issues)
        return max(0, min(100, 100 - penalty))
