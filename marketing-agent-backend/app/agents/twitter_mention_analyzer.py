import re
from typing import Literal

from pydantic import BaseModel, Field

from app.integrations import llm_client

AWB_PATTERN = re.compile(r"(?<!\d)(\d{8,11})(?!\d)")


class MentionAnalysis(BaseModel):
    intent: Literal[
        "shipment_tracking",
        "delivery_complaint",
        "support_request",
        "sales_interest",
        "feedback",
        "spam",
        "other",
    ]
    confidence: float = Field(ge=0, le=1)
    awb_number: str | None = None
    courier: str | None = None


async def analyze_mention(text: str) -> MentionAnalysis:
    number_match = AWB_PATTERN.search(text)
    number = number_match.group(1) if number_match else None
    lower = text.lower()
    courier_hint = "bluedart" if "blue dart" in lower or "bluedart" in lower else None

    system = (
        "Classify an X mention or reply sent to a business. Extract a shipment AWB or waybill only "
        "when it is an 8 to 11 digit standalone number. Identify Blue Dart only when the text names "
        "Blue Dart; otherwise leave courier null. Use shipment_tracking for status/location/ETA "
        "requests and delivery_complaint for delayed, missing, damaged, or failed deliveries."
    )
    try:
        result, _ = await llm_client.parse(
            system=system,
            messages=[{"role": "user", "content": text}],
            output_format=MentionAnalysis,
            max_tokens=256,
        )
        # The structured model classifies intent; only the deterministic match
        # may drive a shipment lookup, never a number invented by the model.
        result.awb_number = number
        if courier_hint and not result.courier:
            result.courier = courier_hint
        return result
    except Exception:
        shipping_words = ("track", "awb", "waybill", "shipment", "delivery", "parcel", "courier")
        complaint_words = ("late", "delay", "missing", "lost", "damaged", "failed", "not delivered")
        if number and any(word in lower for word in complaint_words):
            intent = "delivery_complaint"
        elif number or any(word in lower for word in shipping_words):
            intent = "shipment_tracking"
        elif "help" in lower or "support" in lower:
            intent = "support_request"
        else:
            intent = "other"
        return MentionAnalysis(
            intent=intent,
            confidence=0.7 if number else 0.5,
            awb_number=number,
            courier=courier_hint,
        )
