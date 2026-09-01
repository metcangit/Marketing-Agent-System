from typing import Literal

from pydantic import BaseModel, Field

from app.agents.base import BaseAgent
from app.db import SessionLocal
from app.integrations import llm_client
from app.models import SupportConfig

DEFAULT_FAQ_CONFIDENCE_THRESHOLD = 0.8


class CommentClassification(BaseModel):
    sentiment: Literal["positive", "neutral", "negative"] = Field(
        description="Overall sentiment of the comment."
    )
    is_faq: bool = Field(
        description="True only if this is clearly a frequently-asked-question-style "
        "comment with a factual, formulaic answer (hours, pricing, shipping, etc.)."
    )
    ambiguous: bool = Field(
        description="True if the intent or sentiment is unclear, mixed, sarcastic, or "
        "could plausibly be read more than one way."
    )
    intent: str = Field(description="A short label for what the commenter wants or means.")
    confidence: float = Field(description="Confidence in this classification, from 0.0 to 1.0.")


class PostReplyAgent(BaseAgent):
    """Replies to new comments on a published post. Auto-reply is only ever allowed
    for a clear, high-confidence FAQ — negative or ambiguous comments always go to a
    human, regardless of confidence. That gate is a hard `if`, not folded into the
    confidence threshold, so it can't be tuned away by a config change.
    """

    name = "post_reply_agent"
    trigger_type = "webhook"

    async def run(self, payload: dict) -> dict:
        comment_text = payload["comment_text"]
        client_id = payload.get("client_id")
        post_context = payload.get("post_context")

        support_config = self._load_support_config(client_id)
        faq_confidence_threshold = (
            support_config.confidence_threshold
            if support_config
            else DEFAULT_FAQ_CONFIDENCE_THRESHOLD
        )
        knowledge_base_doc = support_config.knowledge_base_doc if support_config else None

        classification = await self._classify(comment_text, post_context)
        reply = await self._draft_reply(comment_text, post_context, knowledge_base_doc)

        # Hard rule, not a threshold: negative or ambiguous always needs a human.
        if classification.sentiment == "negative" or classification.ambiguous:
            requires_approval = True
        elif classification.is_faq and classification.confidence >= faq_confidence_threshold:
            requires_approval = False
        else:
            requires_approval = True

        return {
            "reply": reply,
            "sentiment": classification.sentiment,
            "is_faq": classification.is_faq,
            "ambiguous": classification.ambiguous,
            "intent": classification.intent,
            "confidence": classification.confidence,
            "requires_approval": requires_approval,
        }

    def _load_support_config(self, client_id: int | None) -> SupportConfig | None:
        if client_id is None:
            return None
        db = SessionLocal()
        try:
            return db.get(SupportConfig, client_id)
        finally:
            db.close()

    async def _classify(
        self, comment_text: str, post_context: str | None
    ) -> CommentClassification:
        system = (
            "You are analyzing a public comment on a business's social media post. "
            "Classify its sentiment and whether it's a clear FAQ. Be conservative: only "
            "mark is_faq=true when the answer is purely factual and unambiguous, and "
            "mark ambiguous=true whenever sentiment or intent could be read more than "
            "one way (including sarcasm or mixed signals)."
        )
        user_content = (
            f"Post context: {post_context}\n\nComment: {comment_text}"
            if post_context
            else f"Comment: {comment_text}"
        )

        result, _ = await llm_client.parse(
            system=system,
            messages=[{"role": "user", "content": user_content}],
            output_format=CommentClassification,
            max_tokens=512,
        )
        return result

    async def _draft_reply(
        self, comment_text: str, post_context: str | None, knowledge_base_doc: str | None
    ) -> str:
        system_parts = [
            "You are replying to a public comment on a business's social media post. "
            "Keep the reply short, friendly, and public-appropriate."
        ]
        if knowledge_base_doc:
            system_parts.append(
                "Use the following knowledge base to answer accurately. If the answer "
                "isn't in it, keep the reply general rather than guessing.\n\n"
                f"KNOWLEDGE BASE:\n{knowledge_base_doc}"
            )

        user_content = (
            f"Post context: {post_context}\n\nComment: {comment_text}"
            if post_context
            else f"Comment: {comment_text}"
        )

        return await llm_client.create_text(
            system="\n\n".join(system_parts),
            messages=[{"role": "user", "content": user_content}],
            max_tokens=512,
        )
