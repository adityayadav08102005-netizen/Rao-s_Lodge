"""
File: routes/maintenance.py
Operations:
    GET   /maintenance/tickets           list complaints               (any user)
    POST  /maintenance/tickets           raise a complaint             (resident)
    PATCH /maintenance/tickets/{id}      change status                 (any user, see note)
    GET   /maintenance/water-schedule    water tank and pump timings   (any user)
Calls: services/maintenance_service.py
Note: the service enforces that staff set in_progress or resolved,
and only the resident who raised a complaint can close it.
"""
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from routes.auth import current_user, require_role
from services import maintenance_service

router = APIRouter(prefix="/maintenance", tags=["maintenance"])

resident = require_role("resident")


class TicketIn(BaseModel):
    category: Literal["water", "pest", "other"]
    description: str = Field(min_length=1, max_length=1000)


class TicketStatusIn(BaseModel):
    status: Literal["in_progress", "resolved", "closed"]


@router.get("/tickets")
def list_tickets(user=Depends(current_user)):
    return maintenance_service.list_tickets(user)


@router.post("/tickets", status_code=201)
def raise_ticket(body: TicketIn, user=Depends(resident)):
    return maintenance_service.raise_ticket(body.model_dump(), user)


@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: str, body: TicketStatusIn, user=Depends(current_user)):
    return maintenance_service.update_ticket(ticket_id, body.status, user)


@router.get("/water-schedule")
def water_schedule(user=Depends(current_user)):
    return maintenance_service.water_schedule()