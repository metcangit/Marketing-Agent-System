from fastapi import APIRouter, HTTPException

from app.integrations.sample_shipments import get_shipment

router = APIRouter(prefix="/api/shipments", tags=["shipments"])


@router.get("/{awb_number}")
def shipment_by_awb(awb_number: str) -> dict:
    if not awb_number.isascii() or not awb_number.isdigit() or not 8 <= len(awb_number) <= 11:
        raise HTTPException(status_code=400, detail="AWB must be 8 to 11 digits.")
    shipment = get_shipment(awb_number)
    if shipment is None:
        raise HTTPException(status_code=404, detail="AWB not found in sample shipments.")
    return {**shipment, "data_source": "sample"}
