from app.agents.base import BaseAgent
from app.agents.blog_writer_agent import BlogWriterAgent
from app.agents.inbox_agent import InboxAgent

_inbox_agent = InboxAgent()
_blog_writer_agent = BlogWriterAgent()

AGENT_REGISTRY: dict[str, list[BaseAgent]] = {
    "whatsapp_message": [_inbox_agent],
    "instagram_dm": [_inbox_agent],
    "blog_post_requested": [_blog_writer_agent],
}
