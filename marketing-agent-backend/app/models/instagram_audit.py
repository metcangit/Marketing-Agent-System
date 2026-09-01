from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class InstagramAudit(Base):
    __tablename__ = "instagram_audits"

    id: Mapped[int] = mapped_column(primary_key=True)
    website_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("websites.id", ondelete="CASCADE"), nullable=False
    )
    instagram_account_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    report_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    posts_json: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    comments_json: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    messages_json: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    flagged_comments_json: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
