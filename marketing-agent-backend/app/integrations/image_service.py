"""AI featured-image generation via OpenAI's Images API.

Claude has no image-generation model, so this is a narrowly-scoped, separate
integration used only for blog featured images - not a general provider swap.
"""
import base64

import httpx

from app.config import settings

OPENAI_IMAGES_ENDPOINT = "https://api.openai.com/v1/images/generations"
REQUEST_TIMEOUT = 60.0


class ImageServiceError(Exception):
    """Raised when image generation fails or is not configured."""


def build_image_prompt(topic: str, keywords: list[str] | None = None) -> str:
    clean_topic = " ".join((topic or "").split()) or "blog article"
    clean_keywords = [str(k).strip() for k in (keywords or []) if str(k).strip()][:5]
    keyword_clause = (
        f" Naturally reflect these themes: {', '.join(clean_keywords)}." if clean_keywords else ""
    )
    return (
        "Create a premium blog featured image/thumbnail for an article titled: "
        f"{clean_topic}.{keyword_clause} Use a realistic editorial photo-composite "
        "style, not a plain stock photo and not a generic abstract graphic. Show one "
        "clear main subject plus supporting visual cues relevant to the topic. "
        "Compose it like a high-performing blog thumbnail: layered, informative, "
        "colorful, easy to understand at a glance. Do not render any text, letters, "
        "logos, or watermarks in the image."
    )


async def generate_image(prompt: str, size: str = "1024x1024") -> bytes:
    if not settings.openai_api_key:
        raise ImageServiceError("OPENAI_API_KEY is not configured.")
    if not prompt.strip():
        raise ImageServiceError("Empty image prompt.")

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            response = await client.post(
                OPENAI_IMAGES_ENDPOINT,
                headers={
                    "Authorization": f"Bearer {settings.openai_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.openai_image_model,
                    "prompt": prompt.strip()[:1000],
                    "size": size,
                    "n": 1,
                },
            )
    except httpx.HTTPError as exc:
        raise ImageServiceError(f"Image generation request failed: {exc}") from exc

    if response.status_code >= 400:
        raise ImageServiceError(f"Image API returned {response.status_code}: {response.text[:500]}")

    data = response.json()
    first = (data.get("data") or [{}])[0]

    if first.get("b64_json"):
        return base64.b64decode(first["b64_json"])

    if first.get("url"):
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            image_response = await client.get(first["url"])
        if image_response.status_code >= 400:
            raise ImageServiceError(f"Could not download generated image: {image_response.status_code}")
        return image_response.content

    raise ImageServiceError("Image API returned no image data.")
