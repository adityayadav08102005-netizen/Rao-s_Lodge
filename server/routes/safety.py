"""
File: routes/safety.py
Operations:
  Access
    GET  /access/me                                own entry requests, locker   (resident)
    POST /access/entry-requests                    ask to enter a room          (warden, owner)
    POST /access/entry-requests/{id}/decision      allow or deny entry          (resident)
    GET  /access/late-passes                       list late passes             (warden, owner)
    POST /access/late-passes                       ask for a late pass          (resident)
    POST /access/late-passes/{id}/decision         approve or reject            (warden, owner)
    POST /access/visitors                          log a visitor                (warden, owner)
  Safety
    GET   /safety/incidents                        list reports you may see     (any user)
    POST  /safety/incidents                        report a problem             (resident)
    PATCH /safety/incidents/{id}                   change report status         (warden, owner)
    GET   /safety/cameras                          camera locations             (any user)
    POST  /safety/emergency                        send an emergency alert      (resident)
    GET   /safety/emergencies                      list alerts                  (warden, owner)
    POST  /safety/emergencies/{id}/acknowledge     acknowledge an alert         (warden, owner)
Calls: services/safety_service.py
Note: the service decides who may see each report (never the accused person).
"""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from routes.auth import current_user, require_role
from services import safety_service

access = APIRouter(prefix="/access", tags=["access"])
safety = APIRouter(prefix="/safety", tags=["safety"])

staff = require_role("warden", "owner")
resident = require_role("resident")


class EntryIn(BaseModel):
    room_id: str
    reason: str = Field(min_length=1, max_length=200)


class DecisionIn(BaseModel):
    approved: bool


class LatePassIn(BaseModel):
    return_time: datetime
    reason: str = Field(min_length=1, max_length=200)


class VisitorIn(BaseModel):
    visitor: str = Field(min_length=2, max_length=80)
    room_id: str


class IncidentIn(BaseModel):
    category: Literal["harassment", "violence", "theft", "camera", "other"]
    against: Literal["resident", "staff", "owner", "unknown"]
    details: str = Field(min_length=1, max_length=2000)
    room_change: bool = False


class IncidentStatusIn(BaseModel):
    status: Literal["in_review", "resolved"]


@access.get("/me")
def my_access(user=Depends(resident)):
    return safety_service.my_access(user)


@access.post("/entry-requests", status_code=201)
def request_entry(body: EntryIn, user=Depends(staff)):
    return safety_service.request_entry(body.model_dump(), user)


@access.post("/entry-requests/{request_id}/decision")
def decide_entry(request_id: str, body: DecisionIn, user=Depends(resident)):
    return safety_service.decide_entry(request_id, body.approved, user)


@access.get("/late-passes")
def list_late_passes(user=Depends(staff)):
    return safety_service.list_late_passes()


@access.post("/late-passes", status_code=201)
def request_late_pass(body: LatePassIn, user=Depends(resident)):
    return safety_service.request_late_pass(body.model_dump(), user)


@access.post("/late-passes/{pass_id}/decision")
def decide_late_pass(pass_id: str, body: DecisionIn, user=Depends(staff)):
    return safety_service.decide_late_pass(pass_id, body.approved, user)


@access.post("/visitors", status_code=201)
def log_visitor(body: VisitorIn, user=Depends(staff)):
    return safety_service.log_visitor(body.model_dump(), user)


@safety.get("/incidents")
def list_incidents(user=Depends(current_user)):
    return safety_service.list_incidents(user)


@safety.post("/incidents", status_code=201)
def report_incident(body: IncidentIn, user=Depends(resident)):
    return safety_service.report_incident(body.model_dump(), user)


@safety.patch("/incidents/{incident_id}")
def update_incident(incident_id: str, body: IncidentStatusIn, user=Depends(staff)):
    return safety_service.update_incident(incident_id, body.status, user)


@safety.get("/cameras")
def list_cameras(user=Depends(current_user)):
    return safety_service.list_cameras()


@safety.post("/emergency", status_code=201)
def send_emergency(user=Depends(resident)):
    return safety_service.send_emergency(user)


@safety.get("/emergencies")
def list_emergencies(user=Depends(staff)):
    return safety_service.list_emergencies(user)


@safety.post("/emergencies/{alert_id}/acknowledge")
def acknowledge_emergency(alert_id: str, user=Depends(staff)):
    return safety_service.acknowledge_emergency(alert_id, user)