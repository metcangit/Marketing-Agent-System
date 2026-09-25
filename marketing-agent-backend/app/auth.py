import base64
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.saas_user import AuthSession, SaasUser

SCRYPT_N = 2**14
SESSION_DAYS = 14


def hash_password(password: str) -> str:
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=SCRYPT_N, r=8, p=1, dklen=64)
    return "scrypt$%d$%s$%s" % (
        SCRYPT_N,
        base64.urlsafe_b64encode(salt).decode(),
        base64.urlsafe_b64encode(digest).decode(),
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, raw_n, raw_salt, raw_digest = encoded.split("$", 3)
        if algorithm != "scrypt":
            return False
        salt = base64.urlsafe_b64decode(raw_salt)
        expected = base64.urlsafe_b64decode(raw_digest)
        actual = hashlib.scrypt(
            password.encode(), salt=salt, n=int(raw_n), r=8, p=1, dklen=len(expected)
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: SaasUser) -> str:
    token = secrets.token_urlsafe(32)
    db.add(
        AuthSession(
            token_hash=token_hash(token),
            user_id=user.id,
            expires_at=datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS),
        )
    )
    db.commit()
    return token


def authenticate_session(db: Session, token: str) -> SaasUser | None:
    now = datetime.now(timezone.utc)
    row = db.execute(
        select(SaasUser)
        .join(AuthSession, AuthSession.user_id == SaasUser.id)
        .where(
            AuthSession.token_hash == token_hash(token),
            AuthSession.expires_at > now,
            SaasUser.is_active.is_(True),
        )
    ).scalar_one_or_none()
    return row


def revoke_session(db: Session, token: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == token_hash(token)))
    db.commit()
