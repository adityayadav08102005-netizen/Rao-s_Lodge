# server/services/property_service.py
import os
import secrets

from database import db
from services.auth_service import create_user, now, oid, show_time


def _active(user_id):
    return db.tenancies.find_one({"user_id": oid(user_id), "left_date": None})


def list_rooms():
    return [{"id": str(r["_id"]), "number": r["number"], "occupied": r["occupied"],
             "capacity": r["capacity"], "rent": r["rent"], "verified": r["verified"]}
            for r in db.rooms.find().sort("number", 1)]


def add_room(data):
    if db.rooms.find_one({"number": data["number"]}):
        raise ValueError("Room number already listed")
    room = {**data, "occupied": 0, "verified": False, "locker_ids": []}
    db.rooms.insert_one(room)
    return {"id": str(room["_id"])}


def verify_room(room_id, user):
    result = db.rooms.update_one({"_id": oid(room_id)}, {"$set": {
        "verified": True, "verified_by": oid(user["id"]), "verified_at": now()}})
    if not result.matched_count:
        raise LookupError("Room not found")
    return {"verified": True}


def allocate_bed(data, user):
    resident = db.users.find_one({"phone": data["phone"]})
    if resident and resident["role"] != "resident":
        raise ValueError("This phone number belongs to a staff account")
    if resident and _active(str(resident["_id"])):
        raise ValueError("This resident already has a room")

    room_id = oid(data["room_id"])
    # One atomic update, so two requests cannot take the last bed
    result = db.rooms.update_one(
        {"_id": room_id, "verified": True, "$expr": {"$lt": ["$occupied", "$capacity"]}},
        {"$inc": {"occupied": 1}})
    if not result.modified_count:
        raise ValueError("Room is full, not verified or not found")

    response = {}
    if resident:
        resident_id = resident["_id"]
    else:
        password = secrets.token_urlsafe(8)
        resident_id = oid(create_user(data["name"], data["phone"], "resident",
                                      password, data["guardian_phone"])["id"])
        response["temp_password"] = password

    tenancy = {"user_id": resident_id, "room_id": room_id,
               "join_date": data["join_date"].isoformat(), "left_date": None,
               "notice_history": [], "id_verified": False, "consent": False,
               "locker_id": None}
    db.tenancies.insert_one(tenancy)
    if data["deposit"]:
        db.deposits.insert_one({"tenancy_id": tenancy["_id"], "amount": data["deposit"],
                                "refund_due": None})
    return response


def list_residents():
    rows = []
    for tenancy in db.tenancies.find({"left_date": None}):
        person = db.users.find_one({"_id": tenancy["user_id"]})
        room = db.rooms.find_one({"_id": tenancy["room_id"]})
        rows.append({"tenancy_id": str(tenancy["_id"]), "name": person["name"],
                     "room": room["number"]})
    return rows


def my_tenancy(user):
    tenancy = _active(user["id"]) or {}
    consent = tenancy.get("consent_date")
    return {"id_status": "Verified" if tenancy.get("id_verified") else "Not verified",
            "consent_date": show_time(consent) if consent else None}


def list_notices(user):
    query = {"user_id": oid(user["id"])} if user["role"] == "resident" else {}
    notices = [n for t in db.tenancies.find(query) for n in t["notice_history"]]
    notices.sort(key=lambda n: n["date"], reverse=True)
    return [{"date": show_time(n["date"]), "message": n["message"]} for n in notices]


def send_notice(data, user):
    """Notices are only added, never edited or removed."""
    result = db.tenancies.update_one({"_id": oid(data["tenancy_id"])}, {"$push": {
        "notice_history": {"message": data["message"], "issued_by": oid(user["id"]),
                           "date": now()}}})
    if not result.matched_count:
        raise LookupError("Resident not found")
    return {"sent": True}


def agreement_path(user):
    docs = db.documents.find({"owner_id": oid(user["id"]), "type": "agreement"})
    for doc in docs:
        if doc["file_path"].endswith(".pdf") and os.path.exists(doc["file_path"]):
            return doc["file_path"]
    raise LookupError("No PDF agreement has been uploaded yet")


def request_id_deletion(user):
    db.deletion_requests.update_one(
        {"user_id": oid(user["id"]), "status": "pending"},
        {"$setOnInsert": {"requested_at": now()}}, upsert=True)
    return {"status": "pending"}

from datetime import date, timedelta

NOTICE_DAYS = 30


def broadcast(message, user):
    note = {"message": message, "issued_by": oid(user["id"]), "date": now()}
    result = db.tenancies.update_many({"left_date": None}, {"$push": {"notice_history": note}})
    return {"sent": result.modified_count}


def set_absence(return_date, user):
    tenancy = _active(user["id"])
    if not tenancy:
        raise LookupError("No active room")
    if return_date < date.today():
        raise ValueError("Return date cannot be in the past")
    db.absences.update_one(
        {"tenancy_id": tenancy["_id"], "returned": False},
        {"$set": {"return_date": return_date.isoformat()}}, upsert=True)
    return {"saved": True}


def mark_returned(user):
    tenancy = _active(user["id"])
    if tenancy:
        db.absences.update_many({"tenancy_id": tenancy["_id"]}, {"$set": {"returned": True}})
    return {"returned": True}


def list_absences():
    rows = []
    for a in db.absences.find({"returned": False}):
        t = db.tenancies.find_one({"_id": a["tenancy_id"], "left_date": None})
        if not t:
            continue
        person = db.users.find_one({"_id": t["user_id"]})
        late = (date.today() - date.fromisoformat(a["return_date"])).days
        sent = a.get("final_notice_at")
        rows.append({"id": str(a["_id"]), "name": person["name"], "phone": person["phone"],
                     "guardian": person.get("guardian_contact"),
                     "return_date": a["return_date"], "days_late": max(late, 0),
                     "notice_date": show_time(sent) if sent else None})
    return rows


def final_notice(absence_id, user):
    a = db.absences.find_one({"_id": oid(absence_id), "returned": False})
    if not a or date.fromisoformat(a["return_date"]) >= date.today():
        raise ValueError("This resident is not overdue")
    if a.get("final_notice_at"):
        raise ValueError("Notice already sent")
    text = (f"You were due back on {a['return_date']}. Please return or reply in writing "
            f"within {NOTICE_DAYS} days.")
    send_notice({"tenancy_id": str(a["tenancy_id"]), "message": text}, user)
    db.absences.update_one({"_id": a["_id"]}, {"$set": {"final_notice_at": now()}})
    return {"sent": True}


def close_absence(absence_id, basis, user):
    a = db.absences.find_one({"_id": oid(absence_id), "returned": False,
                              "final_notice_at": {"$lte": now() - timedelta(days=NOTICE_DAYS)}})
    if not a:
        raise ValueError(f"Send the notice and wait {NOTICE_DAYS} days first")
    t = db.tenancies.find_one_and_update(
        {"_id": a["tenancy_id"], "left_date": None},
        {"$set": {"left_date": now(), "closed_basis": basis, "closed_by": oid(user["id"])}})
    if not t:
        raise LookupError("Already closed")
    db.rooms.update_one({"_id": t["room_id"]}, {"$inc": {"occupied": -1}})
    return {"closed": True}