import anthropic
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.agents.base import BaseAgent
from app.config import settings
from app.db import SessionLocal
from app.models import Conversation, SupportConfig

MODEL = "claude-opus-5"
HISTORY_LIMIT = 20
DEFAULT_CONFIDENCE_THRESHOLD = 0.8

_client = (
    anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    if settings.anthropic_api_key
    else anthropic.AsyncAnthropic()
)


class IntentClassification(BaseModel):
    is_lead: bool = Field(
        description="True if this contact shows purchase intent or is a sales prospect."
    )
    intent: str = Field(
        description=(
            "A short label for what the contact wants, e.g. 'pricing_question', "
            "'support_issue', 'booking_request', 'general_chat'."
        )
    )
    wants_human: bool = Field(
        description=(
            "True if the contact is explicitly asking for a human agent, or is "
            "frustrated with automated replies."
        )
    )
    confidence: float = Field(description="Confidence in this classification, from 0.0 to 1.0.")


class InboxAgent(BaseAgent):
    name = "inbox_agent"
    trigger_type = "webhook"

    async def run(self, payload: dict) -> dict:
        contact_id = payload["contact_id"]
        source = payload["source"]
        message_type = payload.get("message_type") or "text"
        text = payload.get("text") or f"[{message_type} message with no text content]"
        client_id = payload.get("client_id")

        db = SessionLocal()
        try:
            history_rows = db.execute(
                select(Conversation)
                .where(Conversation.contact_id == contact_id, Conversation.source == source)
                .order_by(Conversation.created_at.asc())
                .limit(HISTORY_LIMIT)
            ).scalars().all()
            history_turns = [{"role": row.role, "content": row.message} for row in history_rows]
            messages = [*history_turns, {"role": "user", "content": text}]

            support_config = db.get(SupportConfig, client_id) if client_id is not None else None
            confidence_threshold = (
                support_config.confidence_threshold
                if support_config
                else DEFAULT_CONFIDENCE_THRESHOLD
            )

            classification = await self._classify(messages)
            reply = await self._draft_reply(messages, support_config)

            requires_approval = (
                classification.confidence < confidence_threshold or classification.wants_human
            )

            db.add(Conversation(contact_id=contact_id, source=source, role="user", message=text))
            db.add(
                Conversation(
                    contact_id=contact_id, source=source, role="assistant", message=reply
                )
            )
            db.commit()

            return {
                "reply": reply,
                "is_lead": classification.is_lead,
                "intent": classification.intent,
                "wants_human": classification.wants_human,
                "confidence": classification.confidence,
                "requires_approval": requires_approval,
            }
        finally:
            db.close()

    async def _classify(self, messages: list[dict]) -> IntentClassification:
        response = await _client.messages.parse(
            model=MODEL,
            max_tokens=512,
            system=(
                "You are analyzing an inbound message to a business's WhatsApp/Instagram "
                "inbox. Given the conversation so far, classify the most recent user message."
            ),
            messages=messages,
            output_format=IntentClassification,
        )
        return response.parsed_output

    async def _draft_reply(
        self, messages: list[dict], support_config: SupportConfig | None
    ) -> str:
        system_parts = [
            "You are a helpful customer support assistant replying on behalf of a "
            "business over chat. Keep replies concise and conversational, suitable for "
            "a WhatsApp or Instagram DM."
        ]
        if support_config and support_config.tone_instructions:
            system_parts.append(f"Tone guidance: {support_config.tone_instructions}")
        if support_config and support_config.knowledge_base_doc:
            system_parts.append(
                "Use the following knowledge base to answer accurately. If the answer "
                "isn't in it, say you're not sure rather than guessing.\n\n"
                f"KNOWLEDGE BASE:\n{support_config.knowledge_base_doc}"
            )

        response = await _client.messages.create(
            model=MODEL,
            max_tokens=1024,
            system="\n\n".join(system_parts),
            messages=messages,
        )
        return next(block.text for block in response.content if block.type == "text")
