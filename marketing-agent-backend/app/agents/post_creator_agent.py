from pydantic import BaseModel, Field

from app.agents.base import BaseAgent
from app.integrations import llm_client

MAX_RECENT_TOPICS = 20


class PostDraft(BaseModel):
    topic: str = Field(
        description="A short label for what this post is about, e.g. 'summer_sale', "
        "'behind_the_scenes'. Used later to avoid repeating the same topic."
    )
    caption: str = Field(description="The full caption text for the post, ready to publish.")
    image_brief: str = Field(
        description="A brief for a designer/photographer describing the image or video "
        "to pair with this post."
    )
    hashtags: list[str] = Field(
        default_factory=list, description="Relevant hashtags, without the '#' character."
    )


class PostCreatorAgent(BaseAgent):
    name = "post_creator_agent"
    trigger_type = "cron"

    async def run(self, payload: dict) -> dict:
        marketing_strategy_doc = payload.get("marketing_strategy_doc")
        social_analysis = payload.get("social_analysis")
        recent_topics = (payload.get("recent_topics") or [])[:MAX_RECENT_TOPICS]
        platform = payload.get("platform", "instagram")

        draft = await self._generate(
            marketing_strategy_doc, social_analysis, recent_topics, platform
        )

        return {
            "topic": draft.topic,
            "caption": draft.caption,
            "image_brief": draft.image_brief,
            "hashtags": draft.hashtags,
            "requires_approval": True,  # no auto-publish, ever
        }

    async def _generate(
        self,
        marketing_strategy_doc: str | None,
        social_analysis: dict | None,
        recent_topics: list[str],
        platform: str,
    ) -> PostDraft:
        system_parts = [
            f"You are a social media content creator drafting a single {platform} post "
            "on behalf of a business. Produce one post: a caption, a brief for the "
            "accompanying image or video, a short topic label, and relevant hashtags."
        ]
        if marketing_strategy_doc:
            system_parts.append(f"MARKETING STRATEGY:\n{marketing_strategy_doc}")
        if social_analysis:
            summary = (
                social_analysis.get("summary")
                if isinstance(social_analysis, dict)
                else str(social_analysis)
            )
            if summary:
                system_parts.append(
                    "Recent social/competitive analysis summary (use it to inform tone, "
                    f"timing, and angle - don't just restate it):\n{summary}"
                )
        if recent_topics:
            system_parts.append(
                "Do NOT repeat these recently-covered topics - pick something different: "
                + ", ".join(recent_topics)
            )

        result, _ = await llm_client.parse(
            system="\n\n".join(system_parts),
            messages=[{"role": "user", "content": "Draft the next scheduled post."}],
            output_format=PostDraft,
            max_tokens=1024,
        )
        return result
