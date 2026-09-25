from pathlib import Path
import uuid

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.db import control_session, validate_tenant_schema

BACKEND_DIR = Path(__file__).resolve().parents[1]


def new_tenant_schema() -> str:
    return f"tenant_{uuid.uuid4().hex}"


def migrate_tenant(schema: str) -> None:
    validate_tenant_schema(schema)
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.attributes["tenant_schema"] = schema
    command.upgrade(config, "head")


def provision_tenant(schema: str) -> None:
    validate_tenant_schema(schema)
    db = control_session()
    try:
        db.execute(text(f'CREATE SCHEMA "{schema}"'))
        db.commit()
    finally:
        db.close()
    try:
        migrate_tenant(schema)
    except Exception:
        db = control_session()
        try:
            db.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            db.commit()
        finally:
            db.close()
        raise
