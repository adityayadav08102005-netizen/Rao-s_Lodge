"""
File: routes/property.py
Operations:
  Listing
    GET  /listing/rooms                  list rooms                 (warden, owner)
    POST /listing/rooms                  add a room                 (owner)
    POST /listing/rooms/{id}/verify      mark a room as verified    (owner)
    POST /listing/allocations            give a bed to a resident   (warden, owner)
  Tenancy
    GET  /tenancy/residents              list current residents     (warden, owner)
    GET  /tenancy/me                     own ID status and consent  (resident)
    GET  /tenancy/notices                list notices               (any user)
    POST /tenancy/notices                send a written notice      (owner)
    GET  /tenancy/agreement              download own agreement     (resident)
    POST /tenancy/id-deletion-request    ask to delete own ID       (resident)
Calls: services/property_service.py
"""
from datetime import date

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from routes.auth import current_user, require_role
from services import property_service

listing = APIRouter(prefix="/listing", tags=["listing"])
tenancy = APIRouter(prefix="/tenancy", tags=["tenancy"])

staff = require_role("warden", "owner")
owner = require_role("owner")
resident = require_role("resident")

PHONE = r"^[0-9]{10}$"


class RoomIn(BaseModel):
    number: str = Field(min_length=1, max_length=10)
    capacity: int = Field(ge=1, le=20)
    rent: int = Field(ge=0)


class AllocationIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    phone: str = Field(pattern=PHONE)
    guardian_phone: str = Field(pattern=PHONE)
    room_id: str
    join_date: date
    deposit: int = Field(ge=0)


class NoticeIn(BaseModel):
    tenancy_id: str
    message: str = Field(min_length=1, max_length=1000)


@listing.get("/rooms")
def list_rooms(user=Depends(staff)):
    return property_service.list_rooms()


@listing.post("/rooms", status_code=201)
def add_room(body: RoomIn, user=Depends(owner)):
    return property_service.add_room(body.model_dump())


@listing.post("/rooms/{room_id}/verify")
def verify_room(room_id: str, user=Depends(owner)):
    return property_service.verify_room(room_id, user)


@listing.post("/allocations", status_code=201)
def allocate_bed(body: AllocationIn, user=Depends(staff)):
    return property_service.allocate_bed(body.model_dump(), user)


@tenancy.get("/residents")
def list_residents(user=Depends(staff)):
    return property_service.list_residents()


@tenancy.get("/me")
def my_tenancy(user=Depends(resident)):
    return property_service.my_tenancy(user)


@tenancy.get("/notices")
def list_notices(user=Depends(current_user)):
    return property_service.list_notices(user)


@tenancy.post("/notices", status_code=201)
def send_notice(body: NoticeIn, user=Depends(owner)):
    return property_service.send_notice(body.model_dump(), user)


@tenancy.get("/agreement")
def my_agreement(user=Depends(resident)):
    path = property_service.agreement_path(user)
    return FileResponse(path, media_type="application/pdf", filename="agreement.pdf")


@tenancy.post("/id-deletion-request", status_code=202)
def request_id_deletion(user=Depends(resident)):
    return property_service.request_id_deletion(user)

class MessageIn(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class AbsenceIn(BaseModel):
    return_date: date


class BasisIn(BaseModel):
    basis: str = Field(min_length=10, max_length=500)


@tenancy.post("/notices/broadcast")
def broadcast(body: MessageIn, user=Depends(owner)):
    return property_service.broadcast(body.message, user)


@tenancy.post("/absence")
def set_absence(body: AbsenceIn, user=Depends(resident)):
    return property_service.set_absence(body.return_date, user)


@tenancy.post("/absence/return")
def mark_returned(user=Depends(resident)):
    return property_service.mark_returned(user)


@tenancy.get("/absences")
def list_absences(user=Depends(staff)):
    return property_service.list_absences()


@tenancy.post("/absences/{absence_id}/notice")
def final_notice(absence_id: str, user=Depends(owner)):
    return property_service.final_notice(absence_id, user)


@tenancy.post("/absences/{absence_id}/close")
def close_absence(absence_id: str, body: BasisIn, user=Depends(owner)):
    return property_service.close_absence(absence_id, body.basis, user)