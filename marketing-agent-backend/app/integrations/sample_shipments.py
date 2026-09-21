"""Sample shipment records for local AWB lookup demos."""

import json
from pathlib import Path

from app.config import BACKEND_DIR

DATA_PATH = BACKEND_DIR / "data" / "sample_shipments.json"


def get_shipment(awb_number: str) -> dict | None:
    shipments = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return next((item for item in shipments if item["awb_number"] == awb_number), None)
