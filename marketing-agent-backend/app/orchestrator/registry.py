from app.agents.base import BaseAgent
from app.agents.inbox_agent import InboxAgent

_inbox_agent = InboxAgent()

AGENT_REGISTRY: dict[str, list[BaseAgent]] = {
    "whatsapp_message": [_inbox_agent],
    "instagram_dm": [_inbox_agent],
}
