# server/services/safety_service.py
from database import db
from services.auth_service import now, oid, show_time

LATE_FORMAT = "%d %b %Y, %H:%M"


def _tenancy(user):
    tenancy = db.tenancies.find_one({"user_id": oid(user["id"]), "left_date": None})
    if not tenancy:
        raise LookupError("No active room")
    return tenancy


def _name(user_id):
    person = db.users.find_one({"_id": user_id})
    return person["name"] if person else "Unknown"


def _log(room_id, type_, person, approved_by):
    """access_logs is insert-only."""
    db.access_logs.insert_one({"room_id": room_id, "type": type_, "person": person,
                               "approved_by": approved_by, "timestamp": now()})


# ---------- access ----------
def my_access(user):
    tenancy = db.tenancies.find_one({"user_id": oid(user["id"]), "left_date": None})
    if not tenancy:
        return {"locker": None, "night_contact": None, "entry_requests": []}
    warden = db.users.find_one({"role": "warden"})
    requests = db.entry_requests.find({"room_id": tenancy["room_id"]}).sort("created_at", -1)
    return {
        "locker": tenancy.get("locker_id"),
        "night_contact": f"{warden['name']} ({warden['phone']})" if warden else None,
        "entry_requests": [{"id": str(r["_id"]), "staff": _name(r["staff_id"]),
                            "reason": r["reason"], "status": r["status"]} for r in requests],
    }


def request_entry(data, user):
    room_id = oid(data["room_id"])
    if not db.tenancies.find_one({"room_id": room_id, "left_date": None}):
        raise ValueError("No resident in this room to approve entry")
    db.entry_requests.insert_one({"room_id": room_id, "staff_id": oid(user["id"]),
                                  "reason": data["reason"], "status": "pending",
                                  "created_at": now()})
    return {"status": "pending"}


def decide_entry(request_id, approved, user):
    status = "allowed" if approved else "denied"
    request = db.entry_requests.find_one_and_update(
        {"_id": oid(request_id), "room_id": _tenancy(user)["room_id"], "status": "pending"},
        {"$set": {"status": status, "decided_by": oid(user["id"])}})
    if not request:
        raise LookupError("Request not found or already decided")
    _log(request["room_id"], f"entry_{status}", _name(request["staff_id"]), oid(user["id"]))
    return {"status": status}


def list_late_passes():
    return [{"id": str(p["_id"]), "name": _name(p["user_id"]), "return_time": p["return_time"],
             "reason": p["reason"], "status": p["status"]}
            for p in db.late_passes.find({"status": {"$exists": True}}).sort("created_at", -1)]


def request_late_pass(data, user):
    db.late_passes.insert_one({"user_id": oid(user["id"]),
                               "return_time": data["return_time"].strftime(LATE_FORMAT),
                               "reason": data["reason"], "status": "pending",
                               "created_at": now()})
    return {"status": "pending"}


def decide_late_pass(pass_id, approved, user):
    status = "approved" if approved else "rejected"
    result = db.late_passes.update_one(
        {"_id": oid(pass_id), "status": "pending"},
        {"$set": {"status": status, "decided_by": oid(user["id"])}})
    if not result.matched_count:
        raise LookupError("Late pass not found or already decided")
    return {"status": status}


def log_visitor(data, user):
    room_id = oid(data["room_id"])
    if not db.rooms.find_one({"_id": room_id}):
        raise LookupError("Room not found")
    _log(room_id, "visitor", data["visitor"], oid(user["id"]))
    return {"logged": True}


# ---------- incidents ----------
def _visible(user):
    """Reports about staff or the owner are never shown to them."""
    mine = {"reporter_id": oid(user["id"])}
    if user["role"] == "resident":
        return mine
    if user["role"] == "trusted_contact":
        return {"routed_to": "trusted_contact"}
    return {"routed_to": "warden"}


def list_incidents(user):
    return [{"id": str(i["_id"]), "date": show_time(i["created_at"]), "category": i["category"],
             "details": i["details"], "status": i["status"]}
            for i in db.incidents.find({**_visible(user), "created_at": {"$exists": True}})
            .sort("created_at", -1)]


def report_incident(data, user):
    routed_to = "trusted_contact" if data["against"] in ("staff", "owner") else "warden"
    details = data["details"]
    if data["room_change"]:
        details = f"[Room change requested] {details}"
    db.incidents.insert_one({
        "reporter_id": oid(user["id"]), "against": data["against"],
        "category": data["category"], "details": details, "room_change": data["room_change"],
        "routed_to": routed_to, "status": "open", "created_at": now()})
    return {"status": "open"}


def update_incident(incident_id, status, user):
    result = db.incidents.update_one(
        {**_visible(user), "_id": oid(incident_id)},
        {"$set": {"status": status},
         "$push": {"events": {"note": status, "by": oid(user["id"]), "time": now()}}})
    if not result.matched_count:
        raise LookupError("Report not found")
    return {"status": status}


# ---------- cameras and emergency ----------
def list_cameras():
    return [{"location": c["location"]} for c in db.cameras.find()]


def send_emergency(user):
    db.emergencies.insert_one({"user_id": oid(user["id"]), "status": "new", "time": now()})
    return {"status": "new"}


def list_emergencies(user):
    rows = []
    for alert in db.emergencies.find().sort("time", -1).limit(20):
        tenancy = db.tenancies.find_one({"user_id": alert["user_id"], "left_date": None})
        room = db.rooms.find_one({"_id": tenancy["room_id"]}) if tenancy else None
        rows.append({"id": str(alert["_id"]), "time": show_time(alert["time"]),
                     "name": _name(alert["user_id"]),
                     "room": room["number"] if room else "-", "status": alert["status"]})
    return rows


def acknowledge_emergency(alert_id, user):
    result = db.emergencies.update_one(
        {"_id": oid(alert_id), "status": "new"},
        {"$set": {"status": "acknowledged", "by": oid(user["id"])}})
    if not result.matched_count:
        raise LookupError("Alert not found or already acknowledged")
    return {"status": "acknowledged"}
