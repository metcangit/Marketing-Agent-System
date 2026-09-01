from urllib.parse import urljoin

import httpx

CONNECTOR_PATH = "wp-json/agent/v1/pages"
PUBLISH_PATH = "wp-json/agent/v1/publish"
# WordPress core always accepts this form too, and it's the only one that works
# when the site's permalinks are set to "Plain" (pretty /wp-json/ URLs 404 there).
CONNECTOR_FALLBACK_QUERY = "?rest_route=/agent/v1/pages"
PUBLISH_FALLBACK_QUERY = "?rest_route=/agent/v1/publish"
CONNECTOR_USER_AGENT = "MarketingAgentConnector/1.0"
REQUEST_TIMEOUT = 10.0
PUBLISH_TIMEOUT = 60.0  # a featured image upload can take a while


def _candidate_urls(site_url: str) -> list[str]:
    base = site_url.rstrip("/") + "/"
    return [urljoin(base, CONNECTOR_PATH), urljoin(base, CONNECTOR_FALLBACK_QUERY)]


def _publish_candidate_urls(site_url: str) -> list[str]:
    base = site_url.rstrip("/") + "/"
    return [urljoin(base, PUBLISH_PATH), urljoin(base, PUBLISH_FALLBACK_QUERY)]


async def fetch_pages(site_url: str, access_token: str) -> tuple[list[dict] | None, str | None]:
    """Calls the connector plugin's endpoint, trying the pretty-permalink URL first
    and falling back to WP's ?rest_route= query form. Returns (pages, None) on
    success, or (None, a specific diagnostic message) on failure - a generic
    "could not verify" message isn't actionable when the real cause is usually
    one of: wrong token, plugin inactive, Plain permalinks, or a WAF blocking
    the request's User-Agent.
    """
    headers = {"X-Agent-Token": access_token, "User-Agent": CONNECTOR_USER_AGENT}
    last_error: str | None = None

    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
        for endpoint in _candidate_urls(site_url):
            try:
                response = await client.get(endpoint, headers=headers)
            except httpx.HTTPError as exc:
                last_error = f"Could not reach {endpoint}: {exc}"
                continue

            if response.status_code == 403:
                last_error = (
                    f"{endpoint} responded 403 Forbidden - the access token doesn't "
                    "match, or a security plugin/WAF is blocking the request."
                )
                continue
            if response.status_code == 404:
                last_error = (
                    f"{endpoint} responded 404 - the plugin isn't active, or (for the "
                    'pretty-URL form) permalinks may be set to "Plain".'
                )
                continue
            if response.status_code >= 400:
                last_error = f"{endpoint} responded HTTP {response.status_code}."
                continue

            try:
                data = response.json()
            except ValueError:
                last_error = f"{endpoint} did not return valid JSON."
                continue

            if not isinstance(data, list):
                last_error = f"{endpoint} returned an unexpected response shape."
                continue

            return data, None

    return None, last_error or "Could not reach the site."


async def publish_post(
    site_url: str,
    access_token: str,
    title: str,
    content_html: str,
    meta_title: str | None = None,
    meta_description: str | None = None,
    categories: list[str] | None = None,
    tags: list[str] | None = None,
    featured_image_base64: str | None = None,
    status: str = "draft",
) -> tuple[dict | None, str | None]:
    """Creates a post on the site via the connector plugin's /publish endpoint.
    Returns ({id, url, status}, None) on success, or (None, diagnostic) on failure.
    """
    headers = {
        "X-Agent-Token": access_token,
        "User-Agent": CONNECTOR_USER_AGENT,
        "Content-Type": "application/json",
    }
    body = {
        "title": title,
        "content": content_html,
        "status": status,
        "meta_title": meta_title,
        "meta_description": meta_description,
        "categories": categories or [],
        "tags": tags or [],
        "featured_image_base64": featured_image_base64,
    }
    last_error: str | None = None

    async with httpx.AsyncClient(timeout=PUBLISH_TIMEOUT, follow_redirects=True) as client:
        for endpoint in _publish_candidate_urls(site_url):
            try:
                response = await client.post(endpoint, headers=headers, json=body)
            except httpx.HTTPError as exc:
                last_error = f"Could not reach {endpoint}: {exc}"
                continue

            if response.status_code == 404:
                last_error = (
                    f"{endpoint} responded 404 - the plugin isn't active or is out of date "
                    "(the /publish endpoint requires connector plugin v1.1.0+)."
                )
                continue
            if response.status_code == 403:
                last_error = f"{endpoint} responded 403 Forbidden - the access token doesn't match."
                continue
            if response.status_code >= 400:
                try:
                    detail = response.json().get("message")
                except ValueError:
                    detail = response.text[:200]
                last_error = f"{endpoint} responded HTTP {response.status_code}: {detail}"
                continue

            try:
                data = response.json()
            except ValueError:
                last_error = f"{endpoint} did not return valid JSON."
                continue

            return data, None

    return None, last_error or "Could not reach the site."
