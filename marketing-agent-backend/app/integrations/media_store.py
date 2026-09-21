"""Local disk storage for generated images, served via a static file mount."""
import base64
import re
import uuid
from pathlib import Path

from app.config import BACKEND_DIR, settings

STATIC_MOUNT_PATH = "/generated-images"


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-") or "image"


def image_dir() -> Path:
    configured = Path(settings.generated_image_dir)
    if configured.is_absolute():
        return configured.resolve()
    return (BACKEND_DIR / configured).resolve()


def save_image(image_bytes: bytes, title: str) -> dict:
    base_dir = image_dir()
    base_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{_slugify(title)}-{uuid.uuid4().hex[:8]}.png"
    path = base_dir / filename
    path.write_bytes(image_bytes)

    return {
        "filename": filename,
        "path": str(path),
        "url": f"{STATIC_MOUNT_PATH}/{filename}",
    }


def read_image_base64(url: str) -> str | None:
    """Given a URL previously returned by save_image(), read the file back
    and return it base64-encoded, for handing to the WP publish endpoint."""
    if not url.startswith(STATIC_MOUNT_PATH):
        return None
    filename = url.rsplit("/", 1)[-1]
    path = image_dir() / filename
    if not path.is_file():
        return None
    return base64.b64encode(path.read_bytes()).decode("ascii")
