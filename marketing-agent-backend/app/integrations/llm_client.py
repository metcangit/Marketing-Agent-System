"""Shared text-generation client (OpenAI). Used by every agent that drafts
or classifies text: InboxAgent, PostCreatorAgent, PostReplyAgent, BlogWriterAgent.

Note: gpt-5.5 (and other current models) reject the legacy `max_tokens` param
and require `max_completion_tokens` instead - confirmed against the live API,
not assumed.
"""
import openai

from app.config import settings

MODEL = settings.openai_text_model

client = openai.AsyncOpenAI(api_key=settings.openai_api_key)


async def parse(system: str, messages: list[dict], output_format, max_tokens: int, model: str = MODEL):
    """Structured-output call. Returns (parsed_pydantic_instance, (input_tokens, output_tokens))."""
    response = await client.chat.completions.parse(
        model=model,
        messages=[{"role": "system", "content": system}, *messages],
        response_format=output_format,
        max_completion_tokens=max_tokens,
    )
    usage = response.usage
    tokens = (usage.prompt_tokens, usage.completion_tokens) if usage else (0, 0)
    return response.choices[0].message.parsed, tokens


async def create_text(system: str, messages: list[dict], max_tokens: int, model: str = MODEL) -> str:
    """Plain free-text completion. Returns the response text."""
    response = await client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system}, *messages],
        max_completion_tokens=max_tokens,
    )
    return response.choices[0].message.content or ""
