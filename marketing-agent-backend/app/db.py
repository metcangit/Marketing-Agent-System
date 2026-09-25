from collections.abc import Generator
from contextvars import ContextVar
import re

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

engine = create_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
tenant_schema_context: ContextVar[str | None] = ContextVar("tenant_schema", default=None)
user_id_context: ContextVar[int | None] = ContextVar("user_id", default=None)
_SCHEMA_RE = re.compile(r"^tenant_[a-f0-9]{32}$")


class Base(DeclarativeBase):
    pass


class ControlBase(DeclarativeBase):
    pass


def validate_tenant_schema(schema: str) -> str:
    if not _SCHEMA_RE.fullmatch(schema):
        raise ValueError("Invalid tenant schema")
    return schema


@event.listens_for(Session, "after_begin")
def _set_tenant_search_path(session: Session, transaction, connection) -> None:
    schema = session.info.get("tenant_schema") or tenant_schema_context.get()
    if schema:
        validate_tenant_schema(schema)
        connection.exec_driver_sql(f'SET LOCAL search_path TO "{schema}", public')


def get_db() -> Generator[Session, None, None]:
    schema = tenant_schema_context.get()
    db = SessionLocal(info={"tenant_schema": schema} if schema else {})
    try:
        yield db
    finally:
        db.close()


def control_session() -> Session:
    return SessionLocal(info={"tenant_schema": None})
