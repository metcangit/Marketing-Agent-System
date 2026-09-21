"""Read-only shipment lookup, using sample API unless a provider is configured."""

import httpx

from app.config import settings


class ShipmentTrackingError(Exception):
    pass


SAMPLE_API_URL = "http://sample-api/api/shipments/{awb}"


def is_configured() -> bool:
    return True


async def track(awb_number: str) -> dict:
    if not awb_number.isascii() or not awb_number.isdigit() or not 8 <= len(awb_number) <= 11:
        raise ShipmentTrackingError("AWB must be 8 to 11 digits.")

    headers = {"Accept": "application/json"}
    if settings.shipment_tracking_api_key:
        value = settings.shipment_tracking_api_key
        if settings.shipment_tracking_auth_scheme:
            value = f"{settings.shipment_tracking_auth_scheme} {value}"
        headers[settings.shipment_tracking_auth_header] = value

    template = settings.shipment_tracking_api_url or SAMPLE_API_URL
    if "{awb}" not in template:
        raise ShipmentTrackingError("Shipment tracking API URL must contain {awb}.")
    url = template.format(awb=awb_number)
    try:
        if settings.shipment_tracking_api_url:
            client = httpx.AsyncClient(timeout=15)
        else:
            from app.main import app

            client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), timeout=15)
        async with client:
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
