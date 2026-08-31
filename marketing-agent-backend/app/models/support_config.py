from sqlalchemy import Float, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class SupportConfig(Base):
    __tablename__ = "support_config"

    client_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("clients.id", ondelete="CASCADE"), primary_key=True
    )
    knowledge_base_doc: Mapped[str | None] = mapped_column(Text, nullable=True)
    tone_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_threshold: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
