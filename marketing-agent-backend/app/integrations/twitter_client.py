"""X (Twitter) API v2 client — official API only, no scraping/automation.
Mirrors instagram_client.py's shape (auth helper, base URL constants, a
shared error-raising helper, one function per capability) but adds what X
specifically needs on top: OAuth 1.0a request signing for user-context
endpoints, and rate-limit-aware error handling.

Two independent credential sets, used only where X requires them:
  - X_BEARER_TOKEN (OAuth 2.0 App-Only): search, mentions, post lookup.
  - X_API_KEY/X_API_SECRET/X_ACCESS_TOKEN/X_ACCESS_TOKEN_SECRET (OAuth 1.0a
    user context): posting replies, reading/sending DMs, identifying the
    authenticated account.

Every request goes through `_request`, which owns timeout handling, error
handling, and rate-limit handling in one place. Logging never includes the
Authorization header, signing key, or any credential value - only method,
path, status, and X's own (credential-free) error/rate-limit metadata.
"""
import base64
import hashlib
import hmac
import logging
import secrets
import time
from typing import Literal
from urllib.parse import quote

import httpx

from app.config import settings
from app.integration_credentials import load_tenant_credentials

X_API_BASE = "https://api.twitter.com/2"
REQUEST_TIMEOUT = 15.0

logger = logging.getLogger(__name__)


class TwitterClientError(Exception):
    """Raised when X isn't configured, or a request to it fails."""


class TwitterRateLimitError(TwitterClientError):
    """Raised on HTTP 429. Carries how long X says to wait, in seconds, so a
    caller can decide whether to skip/defer rather than treat this the same
    as any other failure - never retried automatically here, since a rate
    limit window can be up to 15 minutes and this is a request-serving
    backend, not a batch job.
    """

    def __init__(self, message: str, retry_after_seconds: int | None) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


# ---------------------------------------------------------------------------
# Authentication / configuration validation
# ---------------------------------------------------------------------------
# X endpoints need one of two credential sets depending on what they do:
#  - read-only (search, mentions, post lookup): app-only bearer token
#  - write / user-context (reply, read DMs, send DMs, whoami): OAuth 1.0a 4-tuple
# Each is validated independently so a missing credential is reported against
# only the endpoints that actually need it, not the whole integration.

def _credentials() -> dict[str, str | None]:
    tenant, _ = load_tenant_credentials("twitter")
    return {
        "bearer_token": tenant.get("bearer_token") or settings.x_bearer_token,
        "api_key": tenant.get("api_key") or settings.x_api_key,
        "api_secret": tenant.get("api_secret") or settings.x_api_secret,
        "access_token": tenant.get("access_token") or settings.x_access_token,
        "access_token_secret": tenant.get("access_token_secret") or settings.x_access_token_secret,
    }


def is_read_configured() -> bool:
    return bool(_credentials()["bearer_token"])


def is_write_configured() -> bool:
    credentials = _credentials()
    return bool(
        credentials["api_key"]
        and credentials["api_secret"]
        and credentials["access_token"]
        and credentials["access_token_secret"]
    )


def _bearer_token() -> str:
    """App-only OAuth 2.0 bearer token, used for read-only endpoints such as
    recent search and mentions lookup."""
    if not is_read_configured():
        raise TwitterClientError("X API credentials are not configured (X_BEARER_TOKEN).")
    return str(_credentials()["bearer_token"])


def _oauth1_header(method: str, url: str, query_params: dict | None = None) -> str:
    """Builds an OAuth 1.0a `Authorization: OAuth ...` header (HMAC-SHA1),
    X's required signing method for user-context v2 endpoints. Query params
    are part of the signature; a JSON request body is not (per the OAuth 1.0a
    spec, only application/x-www-form-urlencoded bodies are signed) - so
    passing `query_params=None` for a JSON POST is correct, not an omission.

    No third-party OAuth library is used: this is the standard, well-defined
    HMAC-SHA1 signing algorithm, implemented with the stdlib so the app-secret
    and token-secret never leave this process.
    """
    credentials = _credentials()
    if not all(
        credentials[key]
        for key in ("api_key", "api_secret", "access_token", "access_token_secret")
    ):
        missing = [
            name
            for name, value in (
                ("X_API_KEY", credentials["api_key"]),
                ("X_API_SECRET", credentials["api_secret"]),
                ("X_ACCESS_TOKEN", credentials["access_token"]),
                ("X_ACCESS_TOKEN_SECRET", credentials["access_token_secret"]),
            )
            if not value
        ]
        raise TwitterClientError(
            f"X user-context credentials are not configured ({'/'.join(missing)})."
        )

    oauth_params = {
        "oauth_consumer_key": str(credentials["api_key"]),
        "oauth_nonce": secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": str(int(time.time())),
        "oauth_token": str(credentials["access_token"]),
        "oauth_version": "1.0",
    }

    signable_params = {**(query_params or {}), **oauth_params}
    base_string = _oauth1_signature_base_string(method, url, signable_params)
    signing_key = (
        f"{quote(str(credentials['api_secret']), safe='')}&"
        f"{quote(str(credentials['access_token_secret']), safe='')}"
    )
    signature = base64.b64encode(
        hmac.new(signing_key.encode(), base_string.encode(), hashlib.sha1).digest()
    ).decode()
    oauth_params["oauth_signature"] = signature

    header_params = ", ".join(
        f'{quote(key, safe="")}="{quote(value, safe="")}"'
        for key, value in sorted(oauth_params.items())
    )
    return f"OAuth {header_params}"


def _oauth1_signature_base_string(method: str, url: str, params: dict) -> str:
    normalized_params = "&".join(
        f"{quote(str(key), safe='')}={quote(str(value), safe='')}"
        for key, value in sorted(params.items())
    )
    return "&".join([method.upper(), quote(url, safe=""), quote(normalized_params, safe="")])


# ---------------------------------------------------------------------------
# Request handling: timeouts, errors, rate limits, logging - all in one place
# ---------------------------------------------------------------------------

def _raise_for_twitter_error(response: httpx.Response) -> None:
    """X's error payloads are either {errors: [...]} or {title, detail,
    type}; this reads whichever is present and never touches request headers,
    so a raised message can never contain our own credentials.
    """
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        try:
            payload = response.json()
        except ValueError:
            payload = {}

        detail = payload.get("detail") or payload.get("title")
        errors = payload.get("errors")
        if not detail and isinstance(errors, list) and errors and isinstance(errors[0], dict):
            detail = errors[0].get("message")
        if not detail and response.status_code in (401, 403):
            detail = "authentication failed - check the configured X credentials"

        raise TwitterClientError(
            f"X API error: {detail or exc} (status={response.status_code})"
        ) from exc


def _log_rate_limit(method: str, path: str, response: httpx.Response) -> None:
    remaining = response.headers.get("x-rate-limit-remaining")
    limit = response.headers.get("x-rate-limit-limit")
    reset_header = response.headers.get("x-rate-limit-reset")
    if remaining is None:
        return

    reset_in_seconds = None
    if reset_header:
        try:
            reset_in_seconds = max(0, int(reset_header) - int(time.time()))
        except ValueError:
            reset_in_seconds = None

    if remaining.isdigit() and int(remaining) <= 1:
        logger.warning(
            "X API rate limit nearly exhausted for %s %s: %s/%s remaining, resets in %ss",
            method, path, remaining, limit, reset_in_seconds,
        )
    else:
        logger.debug(
            "X API rate limit for %s %s: %s/%s remaining, resets in %ss",
            method, path, remaining, limit, reset_in_seconds,
        )


def _rate_limit_error(method: str, path: str, response: httpx.Response) -> TwitterRateLimitError:
    retry_after = response.headers.get("retry-after")
    retry_after_seconds = int(retry_after) if retry_after and retry_after.isdigit() else None
    if retry_after_seconds is None:
        reset_header = response.headers.get("x-rate-limit-reset")
        if reset_header:
            try:
                retry_after_seconds = max(0, int(reset_header) - int(time.time()))
            except ValueError:
                retry_after_seconds = None

    logger.warning(
        "X API rate limit exceeded for %s %s: retry after %ss",
        method, path, retry_after_seconds,
    )
    wait_hint = f"retry after {retry_after_seconds}s" if retry_after_seconds is not None else "retry later"
    return TwitterRateLimitError(
        f"X API rate limit exceeded for {method} {path} ({wait_hint}).",
        retry_after_seconds=retry_after_seconds,
    )


async def _request(
    method: str,
    path: str,
    *,
    auth: Literal["bearer", "user"],
    params: dict | None = None,
    json_body: dict | None = None,
) -> dict:
    """Shared request path for every endpoint below: builds the right auth
    header, sends the request with a bounded timeout, and turns every
    failure mode (timeout, connection error, 4xx/5xx, 429) into a clear,
    credential-free TwitterClientError (or TwitterRateLimitError for 429).
    Nothing here retries automatically - see TwitterRateLimitError's docstring.
    """
    url = f"{X_API_BASE}{path}"
    if auth == "bearer":
        headers = {"Authorization": f"Bearer {_bearer_token()}"}
    else:
        headers = {"Authorization": _oauth1_header(method, url, params)}
    headers["User-Agent"] = "marketing-agent-backend/0.1 (X API client)"

    logger.info("X API request: %s %s", method, path)

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.request(
                method, url, headers=headers, params=params, json=json_body
            )
    except httpx.TimeoutException as exc:
        logger.warning("X API request timed out: %s %s", method, path)
        raise TwitterClientError(f"X API request timed out: {method} {path}") from exc
    except httpx.HTTPError as exc:
        logger.warning("X API request failed before a response: %s %s (%s)", method, path, exc.__class__.__name__)
        raise TwitterClientError(
            f"X API request failed before a response was received: {method} {path} "
            f"({exc.__class__.__name__})"
        ) from exc

    _log_rate_limit(method, path, response)

    if response.status_code == 429:
        raise _rate_limit_error(method, path, response)

    _raise_for_twitter_error(response)

    logger.info("X API response: %s %s -> %s", method, path, response.status_code)
    try:
        return response.json()
    except ValueError as exc:
        raise TwitterClientError(f"X API returned a non-JSON response: {method} {path}") from exc


# ---------------------------------------------------------------------------
# Reading / searching posts (bearer token)
# ---------------------------------------------------------------------------

async def search_posts(query: str, max_results: int = 20) -> list[dict]:
    """Recent search — GET /2/tweets/search/recent."""
    data = await _request(
        "GET",
        "/tweets/search/recent",
        auth="bearer",
        params={
            "query": query,
            "max_results": max(10, min(100, max_results)),
            "tweet.fields": "created_at,author_id,public_metrics,conversation_id",
        },
    )
    return data.get("data", [])


async def get_user_mentions(user_id: str, max_results: int = 20) -> list[dict]:
    """GET /2/users/:id/mentions."""
    data = await _request(
        "GET",
        f"/users/{user_id}/mentions",
        auth="bearer",
        params={
            "max_results": max(5, min(100, max_results)),
            "tweet.fields": "created_at,author_id,public_metrics,conversation_id,referenced_tweets",
            "expansions": "author_id",
            "user.fields": "username,name",
        },
    )
    users = {
        user.get("id"): user
        for user in data.get("includes", {}).get("users", [])
        if user.get("id")
    }
    posts = data.get("data", [])
    for post in posts:
        author = users.get(post.get("author_id"), {})
        post["author_username"] = author.get("username")
    return posts


async def get_replies_to_user(username: str, max_results: int = 20) -> list[dict]:
    """Find recent replies addressed to an account, including replies without @ in the text."""
    data = await _request(
        "GET",
        "/tweets/search/recent",
        auth="bearer",
        params={
            "query": f"to:{username} is:reply",
            "max_results": max(10, min(100, max_results)),
            "tweet.fields": "created_at,author_id,conversation_id,referenced_tweets,in_reply_to_user_id",
            "expansions": "author_id",
            "user.fields": "username,name",
        },
    )
    users = {
        user.get("id"): user
        for user in data.get("includes", {}).get("users", [])
        if user.get("id")
    }
    posts = data.get("data", [])
    for post in posts:
        post["author_username"] = users.get(post.get("author_id"), {}).get("username")
    return posts


async def get_post(post_id: str) -> dict:
    """GET /2/tweets/:id."""
    data = await _request(
        "GET",
        f"/tweets/{post_id}",
        auth="bearer",
        params={"tweet.fields": "created_at,author_id,public_metrics,conversation_id"},
    )
    return data.get("data", {})


# ---------------------------------------------------------------------------
# Publishing replies (OAuth 1.0a user context)
# ---------------------------------------------------------------------------

async def post_reply(post_id: str, text: str) -> dict:
    """POST /2/tweets with reply.in_reply_to_tweet_id."""
    data = await _request(
        "POST",
        "/tweets",
        auth="user",
        json_body={"text": text, "reply": {"in_reply_to_tweet_id": post_id}},
    )
    return data.get("data", {})


# ---------------------------------------------------------------------------
# Direct messages (OAuth 1.0a user context)
# ---------------------------------------------------------------------------

async def get_dm_conversations(user_id: str, max_results: int = 20) -> list[dict]:
    """GET /2/dm_conversations/with/:participant_id/dm_events."""
    data = await _request(
        "GET",
        f"/dm_conversations/with/{user_id}/dm_events",
        auth="user",
        params={
            "max_results": max(1, min(100, max_results)),
            "event_types": "MessageCreate",
            "dm_event.fields": "created_at,sender_id,text",
        },
    )
    return data.get("data", [])


async def get_dm_events(max_results: int = 20) -> list[dict]:
    """GET /2/dm_events for the authenticated account's recent inbox."""
    data = await _request(
        "GET",
        "/dm_events",
        auth="user",
        params={
            "max_results": max(5, min(100, max_results)),
            "event_types": "MessageCreate",
            "dm_event.fields": "created_at,sender_id,text",
        },
    )
    return data.get("data", [])


async def send_dm(participant_id: str, text: str) -> dict:
    """POST /2/dm_conversations/with/:participant_id/messages."""
    return await _request(
        "POST",
        f"/dm_conversations/with/{participant_id}/messages",
        auth="user",
        json_body={"text": text},
    )


# ---------------------------------------------------------------------------
# Identity / connection check (OAuth 1.0a user context)
# ---------------------------------------------------------------------------

async def get_authenticated_user() -> dict:
    """GET /2/users/me — resolves the account behind the configured OAuth 1.0a
    credentials. This is X's documented way to verify user-context auth.
    """
    data = await _request(
        "GET", "/users/me", auth="user", params={"user.fields": "username,name"}
    )
    return data.get("data", {})


async def verify_connection() -> dict:
    """Connection/auth check for both credential sets, tested independently.
    Never raises: each side reports ok/not-ok plus a human-readable, secret-
    free detail, so this is safe to call from a script or a status check.
    See scripts/test_twitter_connection.py for a runnable entry point.
    """
    report: dict = {}

    if is_read_configured():
        try:
            results = await search_posts("from:X", max_results=10)
            report["read"] = {
                "ok": True,
                "detail": f"Bearer token accepted; recent search returned {len(results)} result(s).",
            }
        except TwitterClientError as exc:
            report["read"] = {"ok": False, "detail": str(exc)}
    else:
        report["read"] = {"ok": False, "detail": "X_BEARER_TOKEN is not set."}

    if is_write_configured():
        try:
            user = await get_authenticated_user()
            username = user.get("username")
            report["write"] = {
                "ok": True,
                "detail": f"OAuth 1.0a credentials verified for @{username}." if username else "OAuth 1.0a credentials verified.",
            }
        except TwitterClientError as exc:
            report["write"] = {"ok": False, "detail": str(exc)}
    else:
        report["write"] = {
            "ok": False,
            "detail": "X_API_KEY/X_API_SECRET/X_ACCESS_TOKEN/X_ACCESS_TOKEN_SECRET are not fully set.",
        }

    return report
