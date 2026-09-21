import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from urllib.parse import parse_qs, quote_plus, unquote, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import settings
from app.db import SessionLocal
from app.models import Client, GoogleAudit, Website

REQUEST_TIMEOUT = 15.0
GOOGLE_SEARCH_ENDPOINT = "https://www.googleapis.com/customsearch/v1"
MAX_KEYWORDS = 8
MAX_QUERIES = 6
MAX_RESULTS_PER_QUERY = 10

STOP_WORDS = {
    "about",
    "after",
    "also",
    "and",
    "are",
    "best",
    "but",
    "can",
    "contact",
    "for",
    "from",
    "get",
    "has",
    "have",
    "how",
    "into",
    "its",
    "learn",
    "more",
    "not",
    "our",
    "services",
    "that",
    "the",
    "this",
    "with",
    "you",
    "your",
}


class BrandCompetitorAgent:
    name = "brand_competitor_agent"
    trigger_type = "manual"

    async def run(self, payload: dict) -> dict:
        audit_id = payload["audit_id"]
        website_id = payload["website_id"]
        seed_keywords = payload.get("target_keywords") or []

        db = SessionLocal()
        try:
            website = db.get(Website, website_id)
            if website is None:
                raise ValueError(f"Website {website_id} not found")
            client = db.get(Client, website.client_id)
            site_url = website.url
            brand_name = client.name if client else self._domain(site_url)
        finally:
            db.close()

        page = await self._fetch_homepage(site_url)
        content = self._analyze_content(site_url, brand_name, page, seed_keywords)
        queries = self._build_queries(content["keywords"], content["services"], brand_name)
        search_results, search_issue = await self._search_web(queries, site_url)
        competitors = self._score_competitors(search_results, content, site_url)
        comparison = self._build_comparison(content, competitors)
        issues = self._build_issues(content, competitors, search_issue)
        score = self._score(content, competitors, issues)
        source = (
            search_results[0].get("source", "Search")
            if search_results
            else "Google Search via Playwright"
        )

        report = {
            "kind": "brand_competitor_analysis",
            "source": source,
            "website": site_url,
            "brand": brand_name,
            "content_analysis": content,
            "queries": queries,
            "search_results": search_results,
            "competitors": competitors,
            "comparison": comparison,
            "score": score,
        }
        self._write_result(audit_id, report, issues, score)
        return report

    async def _fetch_homepage(self, site_url: str) -> dict:
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
                response = await client.get(site_url)
            return {
                "ok": response.status_code < 400,
                "status": response.status_code,
                "html": response.text[:500_000],
                "error": None,
            }
        except httpx.HTTPError as exc:
            return {"ok": False, "status": None, "html": "", "error": str(exc)}

    def _analyze_content(
        self, site_url: str, brand_name: str, page: dict, seed_keywords: list[str]
    ) -> dict:
        soup = BeautifulSoup(page["html"], "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()

        title = self._clean_text(soup.title.string if soup.title else "")
        description_tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
        description = self._clean_text(description_tag.get("content", "") if description_tag else "")
        headings = [
            self._clean_text(tag.get_text(" "))
            for tag in soup.find_all(["h1", "h2", "h3"])[:24]
            if self._clean_text(tag.get_text(" "))
        ]
        visible_text = self._clean_text(soup.get_text(" "))
        tokens = [
            token
            for token in re.findall(r"[a-zA-Z][a-zA-Z0-9+-]{2,}", visible_text.lower())
            if token not in STOP_WORDS and not token.isdigit()
        ]
        common_terms = [term for term, _ in Counter(tokens).most_common(30)]
        seed_terms = [self._clean_text(keyword.lower()) for keyword in seed_keywords if keyword.strip()]
        keywords = list(dict.fromkeys(seed_terms + common_terms))[:MAX_KEYWORDS]
        services = self._extract_service_phrases(headings, title, description, keywords)

        return {
            "url": site_url,
            "domain": self._domain(site_url),
            "brand_name": brand_name,
            "fetch_status": page["status"],
            "fetch_error": page["error"],
            "title": title,
            "meta_description": description,
            "headings": headings[:12],
            "seed_keywords": seed_terms,
            "keywords": keywords,
            "services": services,
            "topics": list(dict.fromkeys(services + keywords))[:12],
            "word_count": len(tokens),
        }

    def _extract_service_phrases(
        self, headings: list[str], title: str, description: str, keywords: list[str]
    ) -> list[str]:
        candidates = headings + [title, description]
        phrases: list[str] = []
        for text in candidates:
            text = re.sub(r"[^a-zA-Z0-9+& -]", " ", text).strip()
            if not text:
                continue
            chunks = re.split(r"\s+[|-]\s+|,\s+|\s+and\s+", text)
            for chunk in chunks:
                words = [word for word in chunk.split() if word.lower() not in STOP_WORDS]
                if 2 <= len(words) <= 6:
                    phrases.append(" ".join(words))
        if not phrases:
            phrases = keywords[:4]
        return list(dict.fromkeys(phrases))[:6]

    def _build_queries(self, keywords: list[str], services: list[str], brand_name: str) -> list[str]:
        raw = []
        for keyword in keywords[:4]:
            raw.append(f"best {keyword}")
            raw.append(f"{keyword} services")
            raw.append(f"{keyword} competitors")
        for phrase in services[:3]:
            raw.append(f"best {phrase}")
        raw.append(f"{brand_name} alternatives")
        return list(dict.fromkeys(query.strip() for query in raw if query.strip()))[:MAX_QUERIES]

    async def _search_web(self, queries: list[str], site_url: str) -> tuple[list[dict], dict | None]:
        if settings.google_search_api_key and settings.google_search_engine_id:
            api_results, api_issue = await self._search_google_custom(queries, site_url)
            if api_results or api_issue is None:
                return api_results, api_issue
            playwright_results, playwright_issue = await self._search_google_playwright(queries, site_url)
            if playwright_results:
                return playwright_results, None
            duckduckgo_results, duckduckgo_issue = await self._search_duckduckgo(queries, site_url)
            if duckduckgo_results:
                return duckduckgo_results, None
            return [], duckduckgo_issue or playwright_issue or api_issue

        playwright_results, playwright_issue = await self._search_google_playwright(queries, site_url)
        if playwright_results or playwright_issue is None:
            return playwright_results, playwright_issue
        duckduckgo_results, duckduckgo_issue = await self._search_duckduckgo(queries, site_url)
        if duckduckgo_results:
            return duckduckgo_results, None
        return [], duckduckgo_issue or playwright_issue

    async def _search_google_playwright(
        self, queries: list[str], site_url: str
    ) -> tuple[list[dict], dict | None]:
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return [], {
                "type": "playwright_missing",
                "severity": "high",
                "detail": "Playwright is not installed. Install backend requirements and run `playwright install chromium`.",
                "page": None,
            }

        domain = self._domain(site_url)
        results: list[dict] = []
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page(
                    user_agent=(
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
                    )
                )
                for query in queries:
                    await page.goto(
                        f"https://www.google.com/search?q={quote_plus(query)}&num={MAX_RESULTS_PER_QUERY}",
                        wait_until="domcontentloaded",
                        timeout=30_000,
                    )
                    await page.wait_for_timeout(1200)
                    body_text = await page.locator("body").inner_text()
                    if "unusual traffic" in body_text.lower():
                        await browser.close()
                        return results, {
                            "type": "google_playwright_blocked",
                            "severity": "high",
                            "detail": "Google blocked the Playwright search session with an unusual-traffic check.",
                            "page": None,
                        }
                    links = await page.locator("a").evaluate_all(
                        """anchors => anchors.map((anchor) => ({
                            href: anchor.href,
                            text: anchor.innerText
                        }))"""
                    )
                    rank = 1
                    for link in links:
                        href = self._normalize_google_href(link.get("href", ""))
                        result_domain = self._domain(href)
                        if not href or not result_domain or result_domain == domain:
                            continue
                        if self._is_google_owned(result_domain):
                            continue
                        results.append(
                            {
                                "query": query,
                                "rank": rank,
                                "title": self._clean_text(link.get("text", ""))[:160],
                                "url": href,
                                "domain": result_domain,
                                "source": "Google Search via Playwright",
                            }
                        )
                        rank += 1
                        if rank > MAX_RESULTS_PER_QUERY:
                            break
                await browser.close()
        except Exception as exc:
            return results, {
                "type": "google_search_unavailable",
                "severity": "high",
                "detail": f"Google search via Playwright failed: {exc}",
                "page": None,
            }
        return results, None

    async def _search_google_custom(self, queries: list[str], site_url: str) -> tuple[list[dict], dict | None]:
        if not settings.google_search_api_key or not settings.google_search_engine_id:
            return [], {
                "type": "google_search_api_unconfigured",
                "severity": "medium",
                "detail": "Google Custom Search API is not configured, so the blocked Playwright search could not fall back to an API search.",
                "page": None,
            }

        own_domain = self._domain(site_url)
        results: list[dict] = []
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                for query in queries:
                    response = await client.get(
                        GOOGLE_SEARCH_ENDPOINT,
                        params={
                            "key": settings.google_search_api_key,
                            "cx": settings.google_search_engine_id,
                            "q": query,
                            "num": MAX_RESULTS_PER_QUERY,
                        },
                    )
                    response.raise_for_status()
                    for rank, item in enumerate(response.json().get("items", []), start=1):
                        url = item.get("link", "")
                        domain = self._domain(url)
                        if not domain or domain == own_domain or self._is_google_owned(domain):
                            continue
                        results.append(
                            {
                                "query": query,
                                "rank": rank,
                                "title": self._clean_text(item.get("title", ""))[:160],
                                "url": url,
                                "domain": domain,
                                "source": "Google Custom Search API",
                            }
                        )
        except httpx.HTTPStatusError as exc:
            return results, {
                "type": "google_search_api_failed",
                "severity": "high",
                "detail": f"Google Custom Search API failed: {self._google_error_detail(exc.response)}",
                "page": None,
            }
        except httpx.HTTPError as exc:
            return results, {
                "type": "google_search_api_failed",
                "severity": "high",
                "detail": f"Google Custom Search API request failed before a response was received: {exc.__class__.__name__}.",
                "page": None,
            }
        return results, None

    async def _search_duckduckgo(
        self, queries: list[str], site_url: str
    ) -> tuple[list[dict], dict | None]:
        own_domain = self._domain(site_url)
        results: list[dict] = []
        try:
            async with httpx.AsyncClient(
                timeout=REQUEST_TIMEOUT,
                follow_redirects=True,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
                    )
                },
            ) as client:
                for query in queries:
                    response = await client.get(
                        "https://html.duckduckgo.com/html/",
                        params={"q": query},
                    )
                    response.raise_for_status()
                    soup = BeautifulSoup(response.text, "html.parser")
                    rank = 1
                    for link in soup.select("a.result__a"):
                        href = self._normalize_duckduckgo_href(link.get("href", ""))
                        domain = self._domain(href)
                        if not href or not domain or domain == own_domain:
                            continue
                        if self._is_search_owned(domain):
                            continue
                        results.append(
                            {
                                "query": query,
                                "rank": rank,
                                "title": self._clean_text(link.get_text(" "))[:160],
                                "url": href,
                                "domain": domain,
                                "source": "DuckDuckGo Search",
                            }
                        )
                        rank += 1
                        if rank > MAX_RESULTS_PER_QUERY:
                            break
        except httpx.HTTPError as exc:
            return results, {
                "type": "search_fallback_failed",
                "severity": "high",
                "detail": f"DuckDuckGo fallback search failed: {exc.__class__.__name__}.",
                "page": None,
            }
        return results, None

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

    def _score_competitors(self, results: list[dict], content: dict, site_url: str) -> list[dict]:
        own_domain = self._domain(site_url)
        keywords = set(content["keywords"])
        services = set(content["services"])
        grouped: dict[str, list[dict]] = defaultdict(list)
        for result in results:
            if result["domain"] != own_domain:
                grouped[result["domain"]].append(result)

        competitors = []
        for domain, domain_results in grouped.items():
            titles = " ".join(result.get("title", "").lower() for result in domain_results)
            queries = {result["query"] for result in domain_results}
            keyword_overlap = sorted(keyword for keyword in keywords if keyword in titles)
            service_overlap = sorted(service for service in services if service.lower() in titles)
            visibility = min(len(queries) * 12 + max(0, 10 - min(r["rank"] for r in domain_results)) * 2, 35)
            overlap_score = min(len(keyword_overlap) * 6 + len(service_overlap) * 10, 35)
            audience_score = 15 if overlap_score >= 12 else 7 if overlap_score else 0
            relevance_score = 15 if self._brand_relevant(domain, content) else 5
            score = min(100, visibility + overlap_score + audience_score + relevance_score)
            competitors.append(
                {
                    "domain": domain,
                    "score": score,
                    "keyword_overlap": keyword_overlap,
                    "service_overlap": service_overlap,
                    "visibility": {
                        "queries_seen": len(queries),
                        "best_rank": min(result["rank"] for result in domain_results),
                        "appearances": len(domain_results),
                    },
                    "target_audience_fit": audience_score,
                    "brand_relevance": relevance_score,
                    "results": sorted(domain_results, key=lambda item: (item["query"], item["rank"]))[:5],
                }
            )
        return sorted(competitors, key=lambda item: item["score"], reverse=True)[:10]

    def _build_comparison(self, content: dict, competitors: list[dict]) -> dict:
        """Heuristic "what are they working on, where are we ahead/behind" summary.

        Built from the same signals already collected for scoring - our own
        keywords/services vs. the terms that show up in each competitor's
        search-result titles - since we only ever fetch competitor titles, not
        their full site content.
        """
        own_terms = {term.lower() for term in content["keywords"]} | {
            service.lower() for service in content["services"]
        }

        term_counts: Counter[str] = Counter()
        per_competitor: list[dict] = []
        for competitor in competitors:
            titles = " ".join(result.get("title", "").lower() for result in competitor["results"])
            their_terms = {
                token
                for token in re.findall(r"[a-zA-Z][a-zA-Z0-9+-]{2,}", titles)
                if token not in STOP_WORDS and not token.isdigit()
            }
            for term in their_terms - own_terms:
                term_counts[term] += 1

            per_competitor.append(
                {
                    "domain": competitor["domain"],
                    "you_are_ahead_on": sorted(own_terms - their_terms)[:6],
                    "they_are_ahead_on": sorted(their_terms - own_terms)[:6],
                    "shared_focus": sorted(own_terms & their_terms)[:6],
                }
            )

        competitor_focus_areas = [term for term, _ in term_counts.most_common(10)]
        your_unique_strengths = sorted(term for term in own_terms if term not in term_counts)[:10]

        return {
            "your_unique_strengths": your_unique_strengths,
            "competitor_focus_areas": competitor_focus_areas,
            "per_competitor": per_competitor,
        }

    def _build_issues(self, content: dict, competitors: list[dict], search_issue: dict | None) -> list[dict]:
        issues: list[dict] = []
        if content["fetch_error"]:
            issues.append(
                {
                    "type": "website_content_unavailable",
                    "severity": "high",
                    "detail": f"Could not fetch the website homepage: {content['fetch_error']}",
                    "page": content["url"],
                }
            )
        if search_issue:
            issues.append(search_issue)
        if not content["services"]:
            issues.append(
                {
                    "type": "unclear_service_positioning",
                    "severity": "medium",
                    "detail": "The homepage does not expose clear service/product phrases in headings or metadata.",
                    "page": content["url"],
                }
            )
        if not competitors and not search_issue:
            issues.append(
                {
                    "type": "competitors_not_found",
                    "severity": "medium",
                    "detail": "Google searches did not return enough usable competitor websites for the extracted keywords.",
                    "page": None,
                }
            )
        return issues

    def _score(self, content: dict, competitors: list[dict], issues: list[dict]) -> int:
        score = 100
        if content["fetch_error"]:
            score -= 35
        if len(content["keywords"]) < 4:
            score -= 10
        if len(content["services"]) < 2:
            score -= 15
        if not competitors:
            score -= 25
        score -= min(sum(12 if issue["severity"] == "high" else 6 for issue in issues), 30)
        return max(score, 0)

    def _write_result(self, audit_id: int, report: dict, issues: list[dict], score: int) -> None:
        db = SessionLocal()
        try:
            audit = db.get(GoogleAudit, audit_id)
            if audit is None:
                return
            audit.status = "complete"
            audit.score = score
            audit.issues_json = issues
            audit.indexing_json = {
                "kind": "brand_competitor_analysis",
                "source": report["source"],
                "queries": report["queries"],
                "content_analysis": report["content_analysis"],
                "comparison": report["comparison"],
            }
            audit.pages_json = report["competitors"]
            audit.completed_at = datetime.now(timezone.utc)
            db.commit()
        finally:
            db.close()

    def _normalize_google_href(self, href: str) -> str:
        if not href:
            return ""
        parsed = urlparse(href)
        if parsed.path == "/url":
            target = parse_qs(parsed.query).get("q", [""])[0]
            return unquote(target)
        return href if parsed.scheme in {"http", "https"} else ""

    def _normalize_duckduckgo_href(self, href: str) -> str:
        if not href:
            return ""
        parsed = urlparse(href)
        if "duckduckgo.com" in parsed.netloc and parsed.query:
            target = parse_qs(parsed.query).get("uddg", [""])[0]
            return unquote(target)
        return href if parsed.scheme in {"http", "https"} else ""

    def _domain(self, url: str) -> str:
        try:
            parsed = urlparse(url if "://" in url else f"https://{url}")
            return parsed.netloc.lower().removeprefix("www.")
        except ValueError:
            return ""

    def _is_google_owned(self, domain: str) -> bool:
        return domain.endswith("google.com") or domain.endswith("gstatic.com")

    def _is_search_owned(self, domain: str) -> bool:
        return self._is_google_owned(domain) or domain.endswith("duckduckgo.com")

    def _brand_relevant(self, domain: str, content: dict) -> bool:
        haystack = domain.replace("-", " ")
        return any(keyword in haystack for keyword in content["keywords"][:6])

    def _clean_text(self, value: str | None) -> str:
        return re.sub(r"\s+", " ", value or "").strip()
