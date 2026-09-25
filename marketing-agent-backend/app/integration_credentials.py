import json

from app.db import SessionLocal, tenant_schema_context
from app.models.integration_credential import IntegrationCredential
from app.security import decrypt_secret, encrypt_secret


def load_tenant_credentials(provider: str) -> tuple[dict[str, str], dict]:
    if tenant_schema_context.get() is None:
        return {}, {}
    db = SessionLocal()
    try:
        row = db.get(IntegrationCredential, provider)
        if row is None:
            return {}, {}
        credentials = json.loads(decrypt_secret(row.credentials_encrypted))
        return credentials, row.metadata_json or {}
    finally:
        db.close()


def save_tenant_credentials(
    provider: str, values: dict[str, str], metadata: dict | None = None
) -> IntegrationCredential:
    db = SessionLocal()
    try:
        row = db.get(IntegrationCredential, provider)
        existing: dict[str, str] = {}
        if row is not None:
            existing = json.loads(decrypt_secret(row.credentials_encrypted))
        merged = {**existing, **{key: value for key, value in values.items() if value}}
        encrypted = encrypt_secret(json.dumps(merged))
        if row is None:
            row = IntegrationCredential(
                provider=provider,
                credentials_encrypted=encrypted,
                metadata_json=metadata or {},
            )
            db.add(row)
        else:
            row.credentials_encrypted = encrypted
            row.metadata_json = {**(row.metadata_json or {}), **(metadata or {})}
        db.commit()
        db.refresh(row)
        return row
    finally:
        db.close()
