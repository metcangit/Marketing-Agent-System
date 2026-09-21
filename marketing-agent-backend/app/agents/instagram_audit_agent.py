from datetime import datetime, timezone

import httpx

from app.agents.base import BaseAgent
from app.agents.post_reply_agent import PostReplyAgent
from app.config import settings
from app.db import SessionLocal
from app.integrations import instagram_client
from app.models import InstagramAudit, Website

NEGATIVE_TERMS = {
    "scam",
    "fake",
    "fraud",
    "hate",
    "worst",
    "terrible",
    "abuse",
    "spam",
    "refund",
    "angry",
}
TOXIC_TERMS = {"idiot", "stupid", "kill", "trash", "racist", "abusive"}


class InstagramAuditAgent(BaseAgent):
    name = "instagram_audit_agent"
    trigger_type = "manual"

    def __init__(self) -> None:
        self.reply_agent = PostReplyAgent()

    async def run(self, payload: dict) -> dict:
        audit_id = payload["audit_id"]
        website_id = payload["website_id"]
        account_id = payload.get("instagram_account_id")

        db = SessionLocal()
        try:
            audit = db.get(InstagramAudit, audit_id)
            website = db.get(Website, website_id)
            if audit is None or website is None:
                return {}

            period = self._last_full_month_period()
            account, posts, comments, messages, issues = await self._collect(account_id, period)
            flagged_comments = [comment for comment in comments if comment.get("flagged")]
            report = self._build_report(account, posts, comments, messages, issues, period)

            audit.status = "complete"
            audit.score = report["score"]
            audit.report_json = report
            audit.posts_json = posts
            audit.comments_json = comments
            audit.messages_json = messages
            audit.flagged_comments_json = flagged_comments
            audit.completed_at = datetime.now(timezone.utc)
            db.commit()
            return report
        finally:
            db.close()

    def _last_full_month_period(self) -> dict:
        now = datetime.now(timezone.utc)
        end = datetime(now.year, now.month, 1, tzinfo=timezone.utc)
        if end.month == 1:
            start = datetime(end.year - 1, 12, 1, tzinfo=timezone.utc)
        else:
            start = datetime(end.year, end.month - 1, 1, tzinfo=timezone.utc)
        return {
            "label": start.strftime("%B %Y"),
            "start": start,
            "end": end,
            "start_date": start.date().isoformat(),
            "end_date": end.date().isoformat(),
        }

    def _parse_meta_datetime(self, value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

    def _in_period(self, value: str | None, period: dict) -> bool:
        parsed = self._parse_meta_datetime(value)
        if parsed is None:
            return False
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return period["start"] <= parsed < period["end"]

    async def _collect(
        self, account_id: str | None, period: dict
    ) -> tuple[dict | None, list, list, list, list]:
        issues: list[dict] = []
        if not account_id:
            issues.append(
                {
                    "type": "instagram_account_missing",
                    "severity": "high",
                    "detail": "Add the numeric Instagram professional account ID before running a live audit.",
                }
            )
            return None, [], [], [], issues
        if not account_id.isdigit():
            issues.append(
                {
                    "type": "instagram_account_invalid",
                    "severity": "high",
                    "detail": "Instagram account ID must be numeric, usually starting with 178. Do not paste an app secret or token into this field.",
                }
            )
            return None, [], [], [], issues

        try:
            account = await instagram_client.fetch_account_snapshot(account_id)
            raw_posts = await instagram_client.fetch_recent_media(account_id, limit=100)
        except (RuntimeError, httpx.HTTPError, ValueError) as exc:
            issues.append(
                {
                    "type": "instagram_api_unavailable",
                    "severity": "high",
                    "detail": f"Could not read Instagram account data: {exc}",
                }
            )
            return None, [], [], [], issues

        monthly_posts = [post for post in raw_posts if self._in_period(post.get("timestamp"), period)]
        if not monthly_posts:
            issues.append(
                {
                    "type": "no_monthly_posts",
                    "severity": "medium",
                    "detail": f"No Instagram posts were found for {period['label']}.",
                }
            )

        posts: list[dict] = []
        comments: list[dict] = []
        for post in raw_posts:
            caption = post.get("caption") or ""
            in_audit_period = self._in_period(post.get("timestamp"), period)
            children = post.get("children", {}).get("data", [])
            preview_url = (
                post.get("thumbnail_url")
                or post.get("media_url")
                or next(
                    (
                        child.get("thumbnail_url") or child.get("media_url")
                        for child in children
                        if child.get("thumbnail_url") or child.get("media_url")
                    ),
                    None,
                )
            )
            posts.append(
                {
                    "id": post.get("id"),
                    "caption": caption,
                    "permalink": post.get("permalink"),
                    "media_type": post.get("media_type"),
                    "media_url": post.get("media_url"),
                    "thumbnail_url": post.get("thumbnail_url"),
                    "preview_url": preview_url,
                    "children": children,
                    "timestamp": post.get("timestamp"),
                    "like_count": post.get("like_count", 0),
                    "comments_count": post.get("comments_count", 0),
                    "caption_length": len(caption.strip()),
                    "needs_caption_work": len(caption.strip()) < 80,
                    "in_audit_period": in_audit_period,
                }
            )
            try:
                raw_comments = await instagram_client.fetch_media_comments(post["id"], limit=12)
            except (RuntimeError, httpx.HTTPError, ValueError):
                if in_audit_period:
                    issues.append(
                        {
                            "type": "comments_unavailable",
                            "severity": "medium",
                            "detail": f"Could not fetch comments for media {post.get('id')}.",
                        }
                    )
                continue
            comments.extend(self._format_comments(raw_comments, post))

        messages = await self._fetch_messages(account_id, issues, period)
        return account, posts, comments, messages, issues

    def _format_comments(self, raw_comments: list[dict], post: dict) -> list[dict]:
        result: list[dict] = []
        for comment in raw_comments:
            text = comment.get("text") or ""
            lower = text.lower()
            flagged = any(term in lower for term in TOXIC_TERMS | NEGATIVE_TERMS)
            result.append(
                {
                    "id": comment.get("id"),
                    "post_id": post.get("id"),
                    "post_permalink": post.get("permalink"),
                    "username": comment.get("username"),
                    "text": text,
                    "timestamp": comment.get("timestamp"),
                    "like_count": comment.get("like_count", 0),
                    "hidden": comment.get("hidden"),
                    "flagged": flagged,
                    "reason": "Potentially harmful, spammy, or negative language." if flagged else None,
                    "suggested_reply": self._suggest_reply_fallback(text),
                }
            )
        return result

    async def _fetch_messages(self, account_id: str, issues: list[dict], period: dict) -> list[dict]:
        try:
            conversations = await instagram_client.fetch_recent_conversations(account_id)
        except (RuntimeError, httpx.HTTPError, ValueError):
            issues.append(
                {
                    "type": "messages_unavailable",
                    "severity": "medium",
                    "detail": "Could not fetch Instagram DMs. Check instagram_business_manage_messages permission.",
                }
            )
            return []

        messages: list[dict] = []
        for conversation in conversations:
            for message in conversation.get("messages", {}).get("data", []):
                if not self._in_period(message.get("created_time"), period):
                    continue
                text = message.get("message") or ""
                messages.append(
                    {
                        "conversation_id": conversation.get("id"),
                        "message_id": message.get("id"),
                        "from": message.get("from"),
                        "text": text,
                        "created_time": message.get("created_time"),
                        "needs_reply": "?" in text or any(term in text.lower() for term in NEGATIVE_TERMS),
                        "suggested_reply": await self._suggest_reply(text),
                    }
                )
        return messages

    async def _classify_comments(self, raw_comments: list[dict], post: dict) -> list[dict]:
        result: list[dict] = []
        for comment in raw_comments:
            text = comment.get("text") or ""
            classification = await self._classify_text(text, post.get("caption"))
            flagged = classification["flagged"]
            result.append(
                {
                    "id": comment.get("id"),
                    "post_id": post.get("id"),
                    "post_permalink": post.get("permalink"),
                    "username": comment.get("username"),
                    "text": text,
                    "timestamp": comment.get("timestamp"),
                    "like_count": comment.get("like_count", 0),
                    "hidden": comment.get("hidden"),
                    "flagged": flagged,
                    "reason": classification["reason"] if flagged else None,
                    "suggested_reply": classification["suggested_reply"],
                }
            )
        return result

    async def _classify_text(self, text: str, context: str | None) -> dict:
        lower = text.lower()
        fallback_flagged = any(term in lower for term in TOXIC_TERMS | NEGATIVE_TERMS)
        fallback_reason = "Potentially harmful, spammy, or negative language."
        if not settings.openai_api_key:
            return {
                "flagged": fallback_flagged,
                "reason": fallback_reason,
                "suggested_reply": self._suggest_reply_fallback(text),
            }

        try:
            result = await self.reply_agent.run({"comment_text": text, "post_context": context})
        except Exception:
            return {
                "flagged": fallback_flagged,
                "reason": fallback_reason,
                "suggested_reply": self._suggest_reply_fallback(text),
            }

        flagged = result["sentiment"] == "negative" or result["ambiguous"] or fallback_flagged
        reason = (
            f"{result['sentiment']} sentiment, {result['intent']} intent"
            if flagged
            else None
        )
        return {
            "flagged": flagged,
            "reason": reason,
            "suggested_reply": result["reply"],
        }

    async def _suggest_reply(self, text: str) -> str:
        if not settings.openai_api_key:
            return self._suggest_reply_fallback(text)
        try:
            result = await self.reply_agent.run({"comment_text": text, "post_context": "Instagram DM"})
            return result["reply"]
        except Exception:
            return self._suggest_reply_fallback(text)

    def _suggest_reply_fallback(self, text: str) -> str:
        if "?" in text:
            return "Thanks for asking. Please send us a DM with a few more details and we will help you there."
        if any(term in text.lower() for term in NEGATIVE_TERMS):
            return "Thanks for sharing this. Please DM us the details so our team can look into it properly."
        return "Thanks for your comment. We appreciate you being here."

    def _build_report(
        self,
        account: dict | None,
        posts: list[dict],
        comments: list[dict],
        messages: list[dict],
        issues: list[dict],
        period: dict,
    ) -> dict:
        short_captions = [post for post in posts if post.get("needs_caption_work")]
        flagged = [comment for comment in comments if comment.get("flagged")]
        unreplied = [message for message in messages if message.get("needs_reply")]
        total_likes = sum(int(post.get("like_count") or 0) for post in posts)
        total_post_comments = sum(int(post.get("comments_count") or 0) for post in posts)

        score = 100
        score -= min(len(short_captions) * 6, 24)
        score -= min(len(flagged) * 8, 32)
        score -= min(len(unreplied) * 5, 20)
        no_monthly_posts = any(issue["type"] == "no_monthly_posts" for issue in issues)
        if no_monthly_posts:
            score -= 35
        blocking_setup_issue = any(
            issue["type"] in {"instagram_account_missing", "instagram_account_invalid", "instagram_api_unavailable"}
            for issue in issues
        )
        if blocking_setup_issue:
            score = 0
        else:
            score -= 20 if any(issue["severity"] == "high" for issue in issues) else 0
        score = max(score, 0)

        if blocking_setup_issue:
            priority_actions = [
                issues[0]["detail"],
                "Set INSTAGRAM_ACCESS_TOKEN in the backend .env, then restart the backend.",
                "Use the Instagram professional account ID, not the app secret or access token.",
            ]
        else:
            priority_actions = [
                f"Publish consistently during {period['label']}; no posts were found for that month."
                if no_monthly_posts
                else "Recent posting volume is available for review.",
                "Review and hide flagged comments before they damage trust."
                if flagged
                else "No high-risk comments found in the sampled posts.",
                "Reply to DMs/questions that are waiting for a clear response."
                if unreplied
                else "Recent DMs do not show urgent unanswered questions.",
            ]

        return {
            "score": score,
            "account": account,
            "audit_period": {
                "label": period["label"],
                "start_date": period["start_date"],
                "end_date": period["end_date"],
            },
            "summary": {
                "posts_checked": len(posts),
                "comments_checked": len(comments),
                "messages_checked": len(messages),
                "flagged_comments": len(flagged),
                "messages_needing_reply": len(unreplied),
                "total_likes": total_likes,
                "total_post_comments": total_post_comments,
                "average_likes_per_post": round(total_likes / len(posts), 1) if posts else 0,
                "average_comments_per_post": round(total_post_comments / len(posts), 1) if posts else 0,
            },
            "priority_actions": priority_actions,
            "issues": issues,
        }
