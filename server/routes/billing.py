"""
File: routes/billing.py
Operations:
    GET  /billing/me                          own dues, deposit, bills, receipts  (resident)
    POST /billing/payments                    record a payment, create receipt    (warden, owner)
    POST /billing/meter-readings              save meter reading with photo       (warden, owner)
    POST /billing/deductions                  add a deposit deduction             (owner)
    POST /billing/deductions/{id}/dispute     dispute own deduction               (resident)
Calls: services/billing_service.py
"""
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from routes.auth import require_role
from services import billing_service

router = APIRouter(prefix="/billing", tags=["billing"])

staff = require_role("warden", "owner")
owner = require_role("owner")
resident = require_role("resident")

MAX_PHOTO_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}


class PaymentIn(BaseModel):
    tenancy_id: str
    amount: int = Field(gt=0)
    mode: Literal["cash", "upi", "bank"]


class DeductionIn(BaseModel):
    tenancy_id: str
    item: str = Field(min_length=1, max_length=200)
    amount: int = Field(gt=0)


@router.get("/me")
def my_bills(user=Depends(resident)):
    return billing_service.my_bills(user)


@router.post("/payments", status_code=201)
def record_payment(body: PaymentIn, user=Depends(staff)):
    return billing_service.record_payment(body.model_dump(), user)


@router.post("/meter-readings", status_code=201)
def save_reading(
    room_id: str = Form(),
    month: str = Form(pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    value: float = Form(ge=0),
    rate: float = Form(ge=0),
    photo: UploadFile = File(),
    user=Depends(staff),
):
    if photo.content_type not in PHOTO_TYPES:
        raise HTTPException(415, "Upload a JPG, PNG or WebP photo.")
    content = photo.file.read(MAX_PHOTO_BYTES + 1)
    if len(content) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "Photo must be under 5 MB.")
    reading = {"room_id": room_id, "month": month, "value": value, "rate": rate}
    return billing_service.save_reading(reading, content, photo.content_type, user)


@router.post("/deductions", status_code=201)
def add_deduction(body: DeductionIn, user=Depends(owner)):
    return billing_service.add_deduction(body.model_dump(), user)


@router.post("/deductions/{deduction_id}/dispute")
def dispute_deduction(deduction_id: str, user=Depends(resident)):
    return billing_service.dispute_deduction(deduction_id, user)