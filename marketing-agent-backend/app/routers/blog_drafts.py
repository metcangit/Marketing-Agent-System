from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.blog_writer_agent import BlogWriterAgent
from app.db import get_db
from app.integrations import image_service, media_store
from app.integrations.wp_connector import publish_post
from app.models import BlogDraft, Website
from app.security import decrypt_secret

router = APIRouter(tags=["blog-drafts"])

_agent = BlogWriterAgent()


class GenerateBlogRequest(BaseModel):
    topic: str
    target_keywords: list[str] = []
    tone: str = "professional"
    word_count: int = 1200
    audience: str = ""
    language: str = "English"
    generate_image: bool = True


class BlogDraftOut(BaseModel):
    id: int
    website_id: int
    topic: str
    title: str
    content_html: str
    outline: list | None
    seo_json: dict | None
    style_profile_json: dict | None
    categories: list | None
    tags: list | None
    image_url: str | None
    image_prompt: str | None
    ai_tokens_json: dict | None
    status: str
    wordpress_post_id: int | None
    wordpress_post_url: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BlogDraftSummary(BaseModel):
    id: int
    title: str
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class PublishResponse(BaseModel):
    status: str
    wordpress_post_id: int | None = None
    wordpress_post_url: str | None = None
    featured_image_uploaded: bool = False
    detail: str | None = None


@router.post("/websites/{website_id}/generate-blog", response_model=BlogDraftOut, status_code=201)
async def generate_blog(
    website_id: int, request: GenerateBlogRequest, db: Session = Depends(get_db)
) -> BlogDraft:
    website = db.get(Website, website_id)
    if website is None:
        raise HTTPException(status_code=404, detail="Website not found")

    result = await _agent.run(
        {
            "website_id": website_id,
            "topic": request.topic,
            "target_keywords": request.target_keywords,
            "tone": request.tone,
            "word_count": request.word_count,
            "audience": request.audience,
            "language": request.language,
        }
    )

    image_url = None
    image_prompt = None
    if request.generate_image:
        image_prompt = image_service.build_image_prompt(request.topic, request.target_keywords)
        try:
            image_bytes = await image_service.generate_image(image_prompt)
            saved = media_store.save_image(image_bytes, result["title"])
            image_url = saved["url"]
        except image_service.ImageServiceError:
            image_url = None  # best-effort - a missing image shouldn't block the draft

    draft = BlogDraft(
        website_id=website_id,
        topic=request.topic,
        title=result["title"],
        content_html=result["content_html"],
        outline=result["outline"],
        seo_json=result["seo"],
        style_profile_json=result["style_profile"],
        categories=result["categories"],
        tags=result["tags"],
        image_url=image_url,
        image_prompt=image_prompt,
        ai_tokens_json=result["ai_tokens"],
        status="preview",
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


@router.get("/websites/{website_id}/blog-drafts", response_model=list[BlogDraftSummary])
def list_blog_drafts(website_id: int, db: Session = Depends(get_db)) -> list[BlogDraft]:
    return list(
        db.execute(
            select(BlogDraft)
            .where(BlogDraft.website_id == website_id)
            .order_by(BlogDraft.created_at.desc())
        ).scalars()
    )


@router.get("/blog-drafts/{draft_id}", response_model=BlogDraftOut)
def get_blog_draft(draft_id: int, db: Session = Depends(get_db)) -> BlogDraft:
    draft = db.get(BlogDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Blog draft not found")
    return draft


@router.post("/blog-drafts/{draft_id}/approve", response_model=BlogDraftOut)
def approve_blog_draft(draft_id: int, db: Session = Depends(get_db)) -> BlogDraft:
    draft = db.get(BlogDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Blog draft not found")
    draft.status = "approved"
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/blog-drafts/{draft_id}/reject", response_model=BlogDraftOut)
def reject_blog_draft(draft_id: int, db: Session = Depends(get_db)) -> BlogDraft:
    draft = db.get(BlogDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Blog draft not found")
    draft.status = "rejected"
    db.commit()
    db.refresh(draft)
    return draft


@router.post("/blog-drafts/{draft_id}/publish", response_model=PublishResponse)
async def publish_blog_draft(draft_id: int, db: Session = Depends(get_db)) -> PublishResponse:
    draft = db.get(BlogDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Blog draft not found")
    if draft.status not in ("approved", "preview"):
        raise HTTPException(status_code=400, detail=f"Cannot publish a draft with status '{draft.status}'")

    website = db.get(Website, draft.website_id)
    if website is None or not website.access_token_encrypted:
        raise HTTPException(status_code=400, detail="Website is not connected via the connector plugin")

    access_token = decrypt_secret(website.access_token_encrypted)
    image_base64 = media_store.read_image_base64(draft.image_url) if draft.image_url else None

    seo = draft.seo_json or {}
    result, error = await publish_post(
        site_url=website.url,
        access_token=access_token,
        title=draft.title,
        content_html=draft.content_html,
        meta_title=seo.get("meta_title"),
        meta_description=seo.get("meta_description"),
        categories=draft.categories or [],
        tags=draft.tags or [],
        featured_image_base64=image_base64,
    )

    if result is None:
        return PublishResponse(status=draft.status, detail=error)

    draft.status = "published"
    draft.wordpress_post_id = result.get("id")
    draft.wordpress_post_url = result.get("url")
    db.commit()

    featured_image_uploaded = bool(result.get("featured_image_uploaded"))
    detail = result.get("featured_image_error")
    if draft.image_url and not image_base64:
        detail = "The post was published, but the generated image file could not be found locally."

    return PublishResponse(
        status=draft.status,
        wordpress_post_id=draft.wordpress_post_id,
        wordpress_post_url=draft.wordpress_post_url,
        featured_image_uploaded=featured_image_uploaded,
        detail=detail,
    )
