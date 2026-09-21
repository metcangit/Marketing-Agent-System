from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class TwitterPost(Base):
    """One row per X post TwitterAgent has already screened for a website -
    the unique (website_id, post_id) constraint is what makes search results
    idempotent: a post seen again in a later search is skipped rather than
    re-sent to the LLM. Stores just enough to know what was seen and what the
    relevance verdict was; no engagement metrics or media, since nothing here
    replies to or ranks posts yet.
    """

    __tablename__ = "twitter_posts"
    __table_args__ = (
        UniqueConstraint("website_id", "post_id", name="uq_twitter_posts_website_post_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    website_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("websites.id", ondelete="CASCADE"), nullable=False
    )
    post_id: Mapped[str] = mapped_column(String(32), nullable=False)
    author_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    matched_query: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_relevant: Mapped[bool] = mapped_column(nullable=False, default=False)
    relevance_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    relevance_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
