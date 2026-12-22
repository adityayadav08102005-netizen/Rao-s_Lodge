# server/services/maintenance_service.py
from datetime import timedelta

from ai import classifier
from ai.llm_client import AIUnavailable
from database import db
from services.auth_service import now, oid, show_time

DEADLINE_HOURS = {"water": 6, "pest": 72, "other": 48}
STAFF = ("warden", "owner")


def list_tickets(user):
    if user["role"] in STAFF:
        query = {}
    else:
        query = {"reported_by": oid(user["id"])}
    rows = []
    for t in db.tickets.find(query).sort("deadline", 1):
        room = db.rooms.find_one({"_id": t["room_id"]})
        rows.append({"id": str(t["_id"]), "room": room["number"] if room else "-",
                     "category": t["category"], "description": t["description"],
                     "status": t["status"], "deadline": show_time(t["deadline"])})
    return rows


def raise_ticket(data, user):
    tenancy = db.tenancies.find_one({"user_id": oid(user["id"]), "left_date": None})
    if not tenancy:
        raise LookupError("No active room")
    ticket = {**data, "room_id": tenancy["room_id"], "reported_by": oid(user["id"]),
              "status": "open", "created_at": now(),
              "deadline": now() + timedelta(hours=DEADLINE_HOURS[data["category"]])}
    db.tickets.insert_one(ticket)
    try:  # the ticket is already saved; AI only adds a suggestion
        suggestion = classifier.classify(data["description"])
        db.tickets.update_one({"_id": ticket["_id"]}, {"$set": {"ai_suggestion": suggestion}})
    except AIUnavailable:
        pass
    return {"id": str(ticket["_id"])}


def update_ticket(ticket_id, status, user):
    query = {"_id": oid(ticket_id)}
    if status == "closed":  # only the person who raised it
        query.update(reported_by=oid(user["id"]), status="resolved")
    elif user["role"] in STAFF:
        query["status"] = "open" if status == "in_progress" else "in_progress"
    else:
        raise PermissionError("Only staff can do this")
    if not db.tickets.update_one(query, {"$set": {"status": status}}).matched_count:
        raise LookupError("Ticket not found or cannot move to this status")
    return {"status": status}


def water_schedule():
    saved = db.schedules.find_one({"_id": "water"}) or {}
    return [{"time": saved[key], "activity": label}
            for key, label in (("pump_time", "Pump on"), ("tank_time", "Tank filled"))
            if key in saved]
