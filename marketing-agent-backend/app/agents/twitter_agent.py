"""X (Twitter) agent. Structure mirrors PostReplyAgent (post analysis ->
reply generation -> approval gating) and InboxAgent (DM history -> response
generation -> send), bundled into one agent behind an `action` dispatch
since X's post and DM flows share the same account and auth.

app/integrations/twitter_client.py owns every real API call; this agent
never talks to X directly. A missing credential, a rate limit, or an X API
failure all surface as TwitterClientError (TwitterRateLimitError included,
since it subclasses it) and are degraded into an issue in the response
rather than raised - callers can build against the response shape either way.
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy import select

from app.agents.base import BaseAgent
from app.db import SessionLocal
from app.integrations import llm_client, twitter_client
from app.models import AuditLog, Conversation, SupportConfig, TwitterPost

DM_SOURCE = "twitter"
DM_HISTORY_LIMIT = 20
DEFAULT_CONFIDENCE_THRESHOLD = 0.8
MAX_SEARCH_KEYWORDS = 5

# Errors expected from an unconfigured client or a failed X API call -
# handled as a degraded result rather than an unhandled exception.
CLIENT_ERRORS = (twitter_client.TwitterClientError,)


class PostRelevance(BaseModel):
    is_relevant: bool = Field(
        description="True only if this post is a genuine, on-topic match for the "
        "configured marketing/business topic - not just a coincidental keyword hit."
    )
    reason: str = Field(description="One short sentence explaining the verdict.")
    confidence: float = Field(description="Confidence in this verdict, from 0.0 to 1.0.")


class PostClassification(BaseModel):
    sentiment: Literal["positive", "neutral", "negative"] = Field(
        description="Overall sentiment of the post/mention."
    )
    is_faq: bool = Field(
        description="True only if this is clearly a frequently-asked-question-style "
        "post with a factual, formulaic answer."
    )
    ambiguous: bool = Field(
        description="True if the intent or sentiment is unclear, mixed, sarcastic, or "
        "could plausibly be read more than one way."
    )
    intent: str = Field(description="A short label for what the poster wants or means.")
    confidence: float = Field(description="Confidence in this classification, from 0.0 to 1.0.")


class TwitterAgent(BaseAgent):
    name = "twitter_agent"
    trigger_type = "manual"

    async def run(self, payload: dict) -> dict:
        action = payload.get("action")
        if action == "search_posts":
            return await self._search_posts(payload)
        if action == "reply_to_post":
            return await self._reply_to_post(payload)
        if action == "read_dms":
            return await self._read_dms(payload)
        if action == "reply_to_dm":
            return await self._reply_to_dm(payload)
        raise ValueError(f"Unknown TwitterAgent action: {action!r}")

    # ------------------------------------------------------------------
    # Reading / searching posts -> AI relevance analysis -> store/log
    # ------------------------------------------------------------------
    # X API -> Read/Search Posts -> AI Analysis -> Store/Log Result.
    # No replies happen here - see _reply_to_post for that, a separate action.

    async def _search_posts(self, payload: dict) -> dict:
        website_id = payload.get("website_id")
        keywords = [kw.strip() for kw in (payload.get("keywords") or []) if kw and kw.strip()]
        if website_id is None:
            raise ValueError("TwitterAgent search_posts requires 'website_id'")
        if not keywords:
            raise ValueError("TwitterAgent search_posts requires a non-empty 'keywords' list")

        topic = (payload.get("topic") or ", ".join(keywords)).strip()
        max_results = payload.get("max_results", 20)
        query = self._build_search_query(keywords[:MAX_SEARCH_KEYWORDS])

        issues: list[dict] = []
        try:
            posts = await twitter_client.search_posts(query, max_results=max_results)
        except CLIENT_ERRORS as exc:
            issues.append(self._issue("x_search_unavailable", str(exc)))
            posts = []

        analyzed: list[dict] = []
        skipped_duplicate = 0
        db = SessionLocal()
        try:
            new_posts = self._exclude_already_processed(db, website_id, posts)
            skipped_duplicate = len(posts) - len(new_posts)

            for post in new_posts:
                text = post.get("text") or ""
                try:
                    relevance = await self._analyze_relevance(text, topic)
                except Exception as exc:
                    issues.append(self._issue("x_relevance_analysis_failed", str(exc)))
                    continue
                row = self._store_post(db, website_id, post, query, relevance)
                analyzed.append(self._serialize_post(row))
            db.commit()
        finally:
            db.close()

        result = {
            "topic": topic,
            "query": query,
            "posts_found": len(posts),
            "posts_skipped_duplicate": skipped_duplicate,
            "posts_processed": len(analyzed),
            "posts": analyzed,
            "issues": issues,
            "requires_approval": False,
        }
        self._log(payload, result, client_id=payload.get("client_id"))
        return result

    def _build_search_query(self, keywords: list[str]) -> str:
        terms = [f'"{kw}"' if " " in kw else kw for kw in keywords]
        return f"({' OR '.join(terms)}) -is:retweet"

    def _exclude_already_processed(
        self, db, website_id: int, posts: list[dict]
    ) -> list[dict]:
        """Dedup gate: a post already stored for this website has already been
        read and judged, so it's skipped before it ever reaches the LLM again.
        """
        post_ids = [post["id"] for post in posts if post.get("id")]
        if not post_ids:
            return []
        existing_ids = set(
            db.execute(
                select(TwitterPost.post_id).where(
                    TwitterPost.website_id == website_id, TwitterPost.post_id.in_(post_ids)
                )
            ).scalars()
        )
        return [post for post in posts if post.get("id") and post["id"] not in existing_ids]

    async def _analyze_relevance(self, post_text: str, topic: str) -> PostRelevance:
        system = (
            "You are screening public X (Twitter) posts found via keyword search to "
            "decide whether each one is a genuine, relevant opportunity for a business "
            "to engage with, given its marketing/business topic. Keyword matches are "
            "often coincidental or off-topic - be conservative and only mark "
            "is_relevant=true when the post is clearly about, or a real opportunity "
            "related to, the given topic."
        )
        result, _ = await llm_client.parse(
            system=system,
            messages=[
                {"role": "user", "content": f"Business/marketing topic: {topic}\n\nPost: {post_text}"}
            ],
            output_format=PostRelevance,
            max_tokens=256,
        )
        return result

    def _store_post(
        self, db, website_id: int, post: dict, matched_query: str, relevance: PostRelevance
    ) -> TwitterPost:
        row = TwitterPost(
            website_id=website_id,
            post_id=post["id"],
            author_id=post.get("author_id"),
            text=post.get("text") or "",
            matched_query=matched_query,
            is_relevant=relevance.is_relevant,
            relevance_reason=relevance.reason,
            relevance_confidence=relevance.confidence,
            posted_at=self._parse_x_datetime(post.get("created_at")),
        )
        db.add(row)
        db.flush()
        return row

    def _parse_x_datetime(self, value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None

    def _serialize_post(self, row: TwitterPost) -> dict:
        return {
            "id": row.id,
            "post_id": row.post_id,
            "author_id": row.author_id,
            "text": row.text,
            "matched_query": row.matched_query,
            "is_relevant": row.is_relevant,
            "relevance_reason": row.relevance_reason,
            "relevance_confidence": row.relevance_confidence,
            "posted_at": row.posted_at.isoformat() if row.posted_at else None,
            "fetched_at": row.fetched_at.isoformat(),
        }

    # ------------------------------------------------------------------
    # Post analysis, reply generation, publishing
    # ------------------------------------------------------------------

    async def _reply_to_post(self, payload: dict) -> dict:
        post_id = payload["post_id"]
        post_text = payload["post_text"]
        client_id = payload.get("client_id")

        support_config = self._load_support_config(client_id)
        confidence_threshold = (
            support_config.confidence_threshold if support_config else DEFAULT_CONFIDENCE_THRESHOLD
        )

        classification = await self._analyze_post(post_text)
        reply = await self._generate_reply(post_text, support_config)

        # Hard rule, not a threshold: negative or ambiguous always needs a human.
        if classification.sentiment == "negative" or classification.ambiguous:
            requires_approval = True
        elif classification.is_faq and classification.confidence >= confidence_threshold:
            requires_approval = False
        else:
            requires_approval = True

        issues: list[dict] = []
        published = None
        if not requires_approval:
            try:
                published = await self._publish_reply(post_id, reply)
            except CLIENT_ERRORS as exc:
                issues.append(self._issue("x_reply_publish_unavailable", str(exc)))
                requires_approval = True

        result = {
            "reply": reply,
            "sentiment": classification.sentiment,
            "is_faq": classification.is_faq,
            "ambiguous": classification.ambiguous,
            "intent": classification.intent,
            "confidence": classification.confidence,
            "requires_approval": requires_approval,
            "published": published,
            "issues": issues,
        }
        self._log(payload, result, client_id=client_id)
        return result

    async def _analyze_post(self, post_text: str) -> PostClassification:
        system = (
            "You are analyzing a public post/mention of a business on X (Twitter). "
            "Classify its sentiment and whether it's a clear FAQ. Be conservative: only "
            "mark is_faq=true when the answer is purely factual and unambiguous, and "
            "mark ambiguous=true whenever sentiment or intent could be read more than "
            "one way (including sarcasm or mixed signals)."
        )
        result, _ = await llm_client.parse(
            system=system,
            messages=[{"role": "user", "content": f"Post: {post_text}"}],
            output_format=PostClassification,
            max_tokens=512,
        )
        return result

    async def _generate_reply(self, post_text: str, support_config: SupportConfig | None) -> str:
        system_parts = [
            "You are replying to a public post/mention of a business on X (Twitter). "
            "Keep the reply short (under 280 characters), friendly, and public-appropriate."
        ]
        if support_config and support_config.knowledge_base_doc:
            system_parts.append(
                "Use the following knowledge base to answer accurately. If the answer "
                "isn't in it, keep the reply general rather than guessing.\n\n"
                f"KNOWLEDGE BASE:\n{support_config.knowledge_base_doc}"
            )

        return await llm_client.create_text(
            system="\n\n".join(system_parts),
            messages=[{"role": "user", "content": f"Post: {post_text}"}],
            max_tokens=256,
        )

    async def _publish_reply(self, post_id: str, reply: str) -> dict:
        return await twitter_client.post_reply(post_id, reply)

    # ------------------------------------------------------------------
    # DMs: reading, response generation, sending
    # ------------------------------------------------------------------

    async def _read_dms(self, payload: dict) -> dict:
        twitter_user_id = payload["twitter_user_id"]
        max_results = payload.get("max_results", 20)

        issues: list[dict] = []
        try:
            conversations = await twitter_client.get_dm_conversations(
                twitter_user_id, max_results=max_results
            )
        except CLIENT_ERRORS as exc:
            issues.append(self._issue("x_dm_read_unavailable", str(exc)))
            conversations = []

        result = {"conversations": conversations, "issues": issues, "requires_approval": False}
        self._log(payload, result)
        return result

    async def _reply_to_dm(self, payload: dict) -> dict:
        contact_id = payload["contact_id"]
        text = payload["text"]
        client_id = payload.get("client_id")

        db = SessionLocal()
        try:
            history_rows = db.execute(
                select(Conversation)
                .where(Conversation.contact_id == contact_id, Conversation.source == DM_SOURCE)
                .order_by(Conversation.created_at.asc())
                .limit(DM_HISTORY_LIMIT)
            ).scalars().all()
            history_turns = [{"role": row.role, "content": row.message} for row in history_rows]
            messages = [*history_turns, {"role": "user", "content": text}]

            support_config = db.get(SupportConfig, client_id) if client_id is not None else None
            reply = await self._generate_dm_response(messages, support_config)

            issues: list[dict] = []
            sent = None
            try:
                sent = await self._send_dm(contact_id, reply)
            except CLIENT_ERRORS as exc:
                issues.append(self._issue("x_dm_send_unavailable", str(exc)))

            db.add(Conversation(contact_id=contact_id, source=DM_SOURCE, role="user", message=text))
            db.add(
                Conversation(
                    contact_id=contact_id, source=DM_SOURCE, role="assistant", message=reply
                )
            )
            db.commit()

            result = {
                "reply": reply,
                "sent": sent,
                "issues": issues,
                "requires_approval": sent is None,
            }
            self._log(payload, result, client_id=client_id)
            return result
        finally:
            db.close()

    async def _generate_dm_response(
        self, messages: list[dict], support_config: SupportConfig | None
    ) -> str:
        system_parts = [
            "You are a helpful customer support assistant replying on behalf of a "
            "business over X (Twitter) DMs. Keep replies concise and conversational."
        ]
        if support_config and support_config.tone_instructions:
            system_parts.append(f"Tone guidance: {support_config.tone_instructions}")
        if support_config and support_config.knowledge_base_doc:
            system_parts.append(
                "Use the following knowledge base to answer accurately. If the answer "
                "isn't in it, say you're not sure rather than guessing.\n\n"
                f"KNOWLEDGE BASE:\n{support_config.knowledge_base_doc}"
            )

        return await llm_client.create_text(
            system="\n\n".join(system_parts),
            messages=messages,
            max_tokens=1024,
        )

    async def _send_dm(self, contact_id: str, text: str) -> dict:
        return await twitter_client.send_dm(contact_id, text)

    # ------------------------------------------------------------------
    # Shared: config lookup, logging, error handling
    # ------------------------------------------------------------------

    def _load_support_config(self, client_id: int | None) -> SupportConfig | None:
        if client_id is None:
            return None
        db = SessionLocal()
        try:
            return db.get(SupportConfig, client_id)
        finally:
            db.close()

    def _issue(self, issue_type: str, detail: str, severity: str = "info") -> dict:
        return {"type": issue_type, "severity": severity, "detail": detail}

    def _log(self, payload: dict, result: dict, client_id: int | None = None) -> None:
        """Best-effort audit trail via the existing AuditLog table - a logging
        failure here must never take down the agent action that produced it.
        """
        db = SessionLocal()
        try:
            db.add(
                AuditLog(
                    agent_name=self.name,
                    client_id=client_id or payload.get("client_id"),
                    input_json=payload,
                    output_json=result,
                    status="pending_approval" if result.get("requires_approval") else "executed",
                )
            )
            db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()
