"""Read-only shipment lookup, using sample API unless a provider is configured."""

import httpx

from app.config import settings
from app.integrations.sample_shipments import get_shipment


class ShipmentTrackingError(Exception):
    pass


def is_configured() -> bool:
    return True


async def track(awb_number: str) -> dict:
    if not awb_number.isascii() or not awb_number.isdigit() or not 8 <= len(awb_number) <= 11:
        raise ShipmentTrackingError("AWB must be 8 to 11 digits.")

    if not settings.shipment_tracking_api_url:
        # Read the bundled sample data directly: routing through our own HTTP
        # API would need a user session token, which a background poll lacks.
        shipment = get_shipment(awb_number)
        if shipment is None:
            raise ShipmentTrackingError("AWB not found in shipment records.")
        return {**shipment, "data_source": "sample"}

    headers = {"Accept": "application/json"}
    if settings.shipment_tracking_api_key:
        value = settings.shipment_tracking_api_key
        if settings.shipment_tracking_auth_scheme:
            value = f"{settings.shipment_tracking_auth_scheme} {value}"
        headers[settings.shipment_tracking_auth_header] = value

    template = settings.shipment_tracking_api_url
    if "{awb}" not in template:
        raise ShipmentTrackingError("Shipment tracking API URL must contain {awb}.")
    url = template.format(awb=awb_number)
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(url, headers=headers)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise ShipmentTrackingError("AWB not found in shipment records.") from exc
        raise ShipmentTrackingError(
            f"Tracking provider returned status {exc.response.status_code}."
        ) from exc
    except (httpx.HTTPError, ValueError) as exc:
        raise ShipmentTrackingError("Tracking provider request failed.") from exc

    if not isinstance(payload, dict):
        raise ShipmentTrackingError("Tracking provider returned an invalid response.")
    return payload


def status_from_payload(payload: dict) -> str | None:
    for key in ("status", "current_status", "shipment_status", "Status"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None
