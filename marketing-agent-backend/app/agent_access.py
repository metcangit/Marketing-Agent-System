import re


AGENT_CATALOG = (
    {"key": "site_audit", "name": "Site Audit"},
    {"key": "brand_competitor", "name": "Brand & Competitor"},
    {"key": "google_audit", "name": "Google Audit"},
    {"key": "instagram", "name": "Instagram"},
    {"key": "reddit", "name": "Reddit"},
    {"key": "twitter", "name": "X (Twitter)"},
    {"key": "blog_writer", "name": "Blog Writer"},
)
AGENT_KEYS = {agent["key"] for agent in AGENT_CATALOG}

_PATH_RULES = (
    ("site_audit", re.compile(r"^/(?:websites/\d+/audit|audits/\d+)$")),
    (
        "brand_competitor",
        re.compile(r"^/(?:websites/\d+/brand-competitor-audit|brand-competitor-audits/\d+)$"),
    ),
    ("google_audit", re.compile(r"^/(?:websites/\d+/google-audits?|google-audits/\d+)$")),
    (
        "instagram",
        re.compile(r"^/(?:websites/\d+/instagram-audits?|instagram-audits(?:/.*)?|integrations/instagram)$"),
    ),
    ("reddit", re.compile(r"^/websites/\d+/reddit-(?:search|posts)$")),
    (
        "twitter",
        re.compile(r"^/(?:websites/\d+/twitter-(?:search|posts|agent|activities)(?:/.*)?|integrations/twitter)$"),
    ),
    (
        "blog_writer",
        re.compile(r"^/(?:websites/\d+/(?:generate-blog|blog-drafts)|blog-drafts/\d+(?:/.*)?)$"),
    ),
)


def agent_key_for_path(path: str) -> str | None:
    for key, pattern in _PATH_RULES:
        if pattern.fullmatch(path):
            return key
    return None


def records_agent_usage(method: str, path: str) -> bool:
    return method.upper() in {"POST", "PUT", "PATCH", "DELETE"} and agent_key_for_path(path) is not None
