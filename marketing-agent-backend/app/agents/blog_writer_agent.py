import re
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field

from app.agents.base import BaseAgent
from app.db import SessionLocal
from app.integrations import llm_client
from app.integrations.wp_connector import fetch_pages
from app.models import Client, Website
from app.security import decrypt_secret

SAMPLE_POST_COUNT = 3  # "check the current 2 or 3 blogs"
REQUEST_TIMEOUT = 10.0
MAX_CRAWL_CANDIDATES = 8
EXCERPT_CHARS = 1500

STATIC_PAGE_SLUGS = {
    "home", "about", "about-us", "contact", "contact-us", "privacy",
    "privacy-policy", "terms", "terms-of-service", "faq", "pricing", "cart",
    "checkout", "my-account", "login",
}
BLOG_PATH_HINTS = ("/blog/", "/post/", "/posts/", "/article/", "/articles/", "/news/")


def _strip_html(html: str) -> str:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html or "", flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _slug_format(urls: list[str]) -> str:
    slugs = [urlparse(u).path.rstrip("/").rsplit("/", 1)[-1] for u in urls if u]
    slugs = [s for s in slugs if s]
    if not slugs:
        return "unknown"
    hyphenated = sum(1 for s in slugs if "-" in s and s.islower())
    return "lowercase-hyphenated" if hyphenated >= len(slugs) / 2 else "mixed"


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


class StyleSummary(BaseModel):
    tone: str = Field(description="One or two words, e.g. 'friendly professional'.")
    style_notes: str = Field(
        description="2-4 sentences on voice, sentence length, typical intro/conclusion "
        "pattern, and use of lists/examples."
    )
    internal_linking_notes: str = Field(
        description="1-2 sentences on how this site tends to link internally, if evident "
        "from the excerpts; empty string if nothing evident."
    )


class BlogDraft(BaseModel):
    title: str = Field(description="The H1 title text.")
    html: str = Field(
        description="The full article body as semantic HTML (h1/h2/h3/p/ul/ol), matching "
        "the site's detected style. No <html>/<head>/<body> tags."
    )
    outline: list[str] = Field(description="The H2 section headings, in order.")
    meta_title: str = Field(description="SEO meta title, 60 characters or fewer.")
    meta_description: str = Field(description="SEO meta description, 150-160 characters.")
    focus_keyword: str = Field(description="The single best primary keyword for this post.")
    secondary_keywords: list[str] = Field(description="4-8 supporting keywords/LSI terms.")
    slug: str = Field(description="Lowercase, hyphenated URL slug, 6 words or fewer.")
    categories: list[str] = Field(description="1-3 broad WordPress category names for this post.")
    tags: list[str] = Field(description="3-8 specific WordPress tag names for this post.")


class BlogWriterAgent(BaseAgent):
    """Writes a new blog post draft in the style of a site's existing posts.

    Approach ported from the seo_ai_agent reference project: pull a handful
    of the site's current posts, derive style stats locally (word count,
    heading pattern, slug format - no LLM cost), have the model summarize
    tone/voice from real excerpts, then generate a new draft grounded in
    both. Always requires_approval - this agent drafts, it never publishes.
    """

    name = "blog_writer_agent"
    trigger_type = "cron"

    async def run(self, payload: dict) -> dict:
        website_id = payload["website_id"]
        topic = payload.get("topic")
        if not topic:
            raise ValueError("BlogWriterAgent requires a 'topic' in payload")

        target_keywords = payload.get("target_keywords") or []
        word_count = payload.get("word_count", 1200)
        tone_hint = payload.get("tone", "professional")
        language = payload.get("language", "English")
        audience = payload.get("audience", "")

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

        sample_posts = await self._gather_sample_posts(url, connection_status, access_token)

        style_stats = self._compute_style_stats(sample_posts)
        style_summary, style_in, style_out = await self._summarize_style(sample_posts)

        draft, draft_in, draft_out = await self._generate_draft(
            topic=topic,
            keywords=target_keywords,
            tone=tone_hint,
            word_count=word_count,
            language=language,
            audience=audience,
            brand_name=brand_name,
            style_stats=style_stats,
            style_summary=style_summary,
        )

        total_input = style_in + draft_in
        total_output = style_out + draft_out

        return {
            "title": draft.title,
            "content_html": draft.html,
            "outline": draft.outline,
            "slug": draft.slug or _slugify(draft.title),
            "categories": draft.categories,
            "tags": draft.tags,
            "seo": {
                "meta_title": draft.meta_title,
                "meta_description": draft.meta_description,
                "focus_keyword": draft.focus_keyword,
                "secondary_keywords": draft.secondary_keywords,
            },
            "style_profile": {
                **style_stats,
                "tone": style_summary.tone,
                "style_notes": style_summary.style_notes,
                "internal_linking_notes": style_summary.internal_linking_notes,
                "sample_count": len(sample_posts),
                "sample_urls": [p.get("url") for p in sample_posts],
            },
            "ai_tokens": {
                "input_tokens": total_input,
                "output_tokens": total_output,
                "total_tokens": total_input + total_output,
                "calls": 2,
            },
            "requires_approval": True,
        }

    # ------------------------------------------------------------------
    # Sample-post collection: connector plugin (rich, direct) or a small
    # targeted crawl (fallback) - reuses the same two-source pattern as
    # AuditAgent, but only needs a handful of posts, not full-site coverage.
    # ------------------------------------------------------------------

    async def _gather_sample_posts(
        self, url: str, connection_status: str, access_token: str | None
    ) -> list[dict]:
        if connection_status == "connected" and access_token:
            data, _ = await fetch_pages(url, access_token)
            if data:
                posts = [p for p in data if isinstance(p, dict) and p.get("type") == "post"]
                # Pre-1.1.0 plugin installs won't send "type" - fall back to
                # everything returned rather than silently finding no samples.
                candidates = posts or [p for p in data if isinstance(p, dict)]
                return candidates[:SAMPLE_POST_COUNT]

        return await self._find_blog_posts_by_crawl(url)

    async def _find_blog_posts_by_crawl(self, url: str) -> list[dict]:
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as http:
                home = await http.get(url)
                home.raise_for_status()
        except httpx.HTTPError:
            return []

        if "text/html" not in home.headers.get("content-type", ""):
            return []

        soup = BeautifulSoup(home.text, "html.parser")
        base_netloc = urlparse(url).netloc

        candidate_links: list[str] = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            absolute = urljoin(url, href)
            parsed = urlparse(absolute)
            if parsed.netloc != base_netloc:
                continue
            path = parsed.path.lower()
            slug = path.rstrip("/").rsplit("/", 1)[-1]
            if not slug or slug in STATIC_PAGE_SLUGS:
                continue
            is_blog_like = any(hint in path for hint in BLOG_PATH_HINTS) or path.count("/") >= 2
            if is_blog_like and absolute not in candidate_links:
                candidate_links.append(absolute)
            if len(candidate_links) >= MAX_CRAWL_CANDIDATES:
                break

        posts: list[dict] = []
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as http:
            for link in candidate_links:
                if len(posts) >= SAMPLE_POST_COUNT:
                    break
                try:
                    response = await http.get(link)
                    response.raise_for_status()
                except httpx.HTTPError:
                    continue
                if "text/html" not in response.headers.get("content-type", ""):
                    continue

                page_soup = BeautifulSoup(response.text, "html.parser")
                title_tag = page_soup.find("title")
                title = title_tag.get_text(strip=True) if title_tag else None
                text = _strip_html(response.text)
                if len(text.split()) < 150:
                    continue  # too short to be a real post - likely a listing/tag page

                posts.append(
                    {
                        "type": "post",
                        "title": title,
                        "url": link,
                        "meta_title": title,
                        "meta_description": None,
                        "content": response.text,
                    }
                )

        return posts

    # ------------------------------------------------------------------
    # Local (no LLM cost) structural analysis of the sample posts
    # ------------------------------------------------------------------

    def _compute_style_stats(self, posts: list[dict]) -> dict:
        if not posts:
            return {"avg_word_count": 0, "heading_pattern": "", "slug_format": "lowercase-hyphenated"}

        word_counts = []
        html_blobs = []
        for post in posts:
            html = post.get("content") or ""
            word_counts.append(len(_strip_html(html).split()))
            html_blobs.append(html)

        n = len(posts)
        h1 = sum(bool(re.search(r"<h1[^>]*>", h, re.IGNORECASE)) for h in html_blobs)
        h2 = sum(bool(re.search(r"<h2[^>]*>", h, re.IGNORECASE)) for h in html_blobs)
        h3 = sum(bool(re.search(r"<h3[^>]*>", h, re.IGNORECASE)) for h in html_blobs)

        return {
            "avg_word_count": round(sum(word_counts) / n) if word_counts else 0,
            "heading_pattern": f"{h1}/{n} posts use H1, {h2}/{n} use H2 sections, {h3}/{n} use H3 sub-sections.",
            "slug_format": _slug_format([p.get("url", "") for p in posts]),
        }

    # ------------------------------------------------------------------
    # LLM calls
    # ------------------------------------------------------------------

    async def _summarize_style(self, posts: list[dict]) -> tuple[StyleSummary, int, int]:
        excerpts = [_strip_html(p.get("content") or "")[:EXCERPT_CHARS] for p in posts]
        excerpts = [e for e in excerpts if e]

        if not excerpts:
            return StyleSummary(tone="professional", style_notes="", internal_linking_notes=""), 0, 0

        joined = "\n\n---\n\n".join(excerpts)
        result, (input_tokens, output_tokens) = await llm_client.parse(
            system=(
                "You are an editorial analyst. Study these sample articles from a single "
                "website and produce a concise, actionable style brief a ghostwriter could "
                "use to match the site's existing voice exactly."
            ),
            messages=[
                {"role": "user", "content": f"Excerpts from the site's existing posts:\n\n{joined}"}
            ],
            output_format=StyleSummary,
            max_tokens=600,
        )
        return result, input_tokens, output_tokens

    async def _generate_draft(
        self,
        topic: str,
        keywords: list[str],
        tone: str,
        word_count: int,
        language: str,
        audience: str,
        brand_name: str | None,
        style_stats: dict,
        style_summary: StyleSummary,
    ) -> tuple[BlogDraft, int, int]:
        kw_text = ", ".join(keywords) if keywords else "(derive natural keywords from the topic)"
        primary_keyword = keywords[0] if keywords else topic

        style_lines = ["Match this website's existing writing style:"]
        if style_summary.tone and style_summary.tone != tone:
            style_lines.append(f"- The site's usual tone is '{style_summary.tone}'; lean toward it.")
        if style_summary.style_notes:
            style_lines.append(f"- Voice/formatting notes: {style_summary.style_notes}")
        if style_summary.internal_linking_notes:
            style_lines.append(f"- Internal linking habits: {style_summary.internal_linking_notes}")
        if style_stats.get("heading_pattern"):
            style_lines.append(f"- Heading style used on this site: {style_stats['heading_pattern']}")
        if style_stats.get("avg_word_count"):
            style_lines.append(f"- Existing posts average about {style_stats['avg_word_count']} words.")
        style_block = "\n".join(style_lines) if len(style_lines) > 1 else ""

        brand_line = f"Writing on behalf of: {brand_name}." if brand_name else ""
        audience_line = f"Audience / additional instructions: {audience}" if audience else ""

        system = (
            "You are an expert SEO content writer and copy editor. You write original, "
            "engaging, human-like articles that read naturally, avoid AI-sounding filler "
            "and repetition, and are structured for both readers and search engines. You "
            "never plagiarize; everything is written from scratch in your own words."
        )

        user = f"""Write a complete blog article in {language}.

Topic: {topic}
{brand_line}
Target keywords (use naturally, ~1-2% density, no stuffing): {kw_text}
Primary SEO keyphrase that MUST appear exactly: {primary_keyword}
Tone: {tone}
Approximate length: {word_count} words
{audience_line}

{style_block}

Requirements:
- Structure the body as clean semantic HTML using exactly one <h1>, then multiple
  <h2> sections and <h3> sub-sections where useful.
- Open with a compelling introduction that hooks the reader and states the value.
- Use short paragraphs (2-4 sentences), bullet/numbered lists where helpful
  (<ul>/<ol>), and a clear conclusion with a call to action.
- Use the primary SEO keyphrase in the <h1>, in the first paragraph, in at least
  one <h2>, and naturally 2-5 times across the body.
- Include 2-4 internal-link placeholders as HTML links with
  href="#internal-link-topic", using relevant anchor text - the editor will
  replace these with real links.
- Add an FAQ section (<h2>Frequently Asked Questions</h2>) with 3-4 Q&As.
- Do NOT include <html>, <head> or <body> tags - only the article markup.
- Also produce SEO metadata: meta_title (<=60 chars, includes the focus keyword),
  meta_description (150-160 chars, includes the focus keyword, ends with a soft
  call to action), focus_keyword, 4-8 secondary_keywords, and a
  lowercase-hyphenated slug (<=6 words, no stop words).
- Suggest 1-3 broad WordPress categories and 3-8 specific tags for this post."""

        result, (input_tokens, output_tokens) = await llm_client.parse(
            system=system,
            messages=[{"role": "user", "content": user}],
            output_format=BlogDraft,
            max_tokens=min(8000, word_count * 3 + 1500),
        )
        return result, input_tokens, output_tokens
