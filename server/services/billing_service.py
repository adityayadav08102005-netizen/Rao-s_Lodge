# server/services/billing_service.py
import uuid
from pathlib import Path

from pymongo import ReturnDocument

from database import db
from services.auth_service import now, oid, show_time

UPLOADS = Path("data/uploads")
EXTENSIONS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def _tenancy(tenancy_id):
    tenancy = db.tenancies.find_one({"_id": oid(tenancy_id), "left_date": None})
    if not tenancy:
        raise LookupError("Resident not found")
    return tenancy


def _my_tenancy_ids(user_id):
    return [t["_id"] for t in db.tenancies.find({"user_id": oid(user_id)})]


def due_for(user_id):
    query = {"tenancy_id": {"$in": _my_tenancy_ids(user_id)}}
    billed = sum(b["amount"] for b in db.bills.find(query))
    paid = sum(p["amount"] for p in db.payments.find(query))
    return round(billed - paid, 2)


def my_bills(user):
    query = {"tenancy_id": {"$in": _my_tenancy_ids(user["id"])}}
    deposits = list(db.deposits.find(query))
    return {
        "due": due_for(user["id"]),
        "deposit": sum(d["amount"] for d in deposits),
        "refund_date": next((d["refund_due"] for d in deposits if d.get("refund_due")), None),
        "deductions": [{"id": str(d["_id"]), "item": d["item"], "amount": d["amount"],
                        "status": d["status"]} for d in db.deductions.find(query)],
        "electricity": [{"month": b["month"], "units": b["units"], "rate": b["rate"],
                         "share": b["amount"]}
                        for b in db.bills.find({**query, "type": "electricity"}).sort("month", -1)],
        "receipts": [{"receipt_no": p["receipt_no"], "date": show_time(p["date"]),
                      "mode": p["mode"], "amount": p["amount"]}
                     for p in db.payments.find(query).sort("date", -1)],
    }


def record_payment(data, user):
    tenancy = _tenancy(data["tenancy_id"])
    counter = db.counters.find_one_and_update(
        {"_id": "receipt"}, {"$inc": {"value": 1}},
        upsert=True, return_document=ReturnDocument.AFTER)
    receipt_no = f"RCPT-{counter['value']:06d}"
    db.payments.insert_one({"tenancy_id": tenancy["_id"], "amount": data["amount"],
                            "mode": data["mode"], "receipt_no": receipt_no,
                            "date": now(), "recorded_by": oid(user["id"])})
    return {"receipt_no": receipt_no}


def generate_rent_bills(month):
    """month is 'YYYY-MM'. Safe to run twice."""
    for tenancy in db.tenancies.find({"left_date": None}):
        room = db.rooms.find_one({"_id": tenancy["room_id"]})
        db.bills.update_one(
            {"tenancy_id": tenancy["_id"], "month": month, "type": "rent"},
            {"$setOnInsert": {"amount": room["rent"], "created_at": now()}}, upsert=True)


def save_reading(reading, content, content_type, user):
    room_id, month, value = oid(reading["room_id"]), reading["month"], reading["value"]
    if not db.rooms.find_one({"_id": room_id}):
        raise LookupError("Room not found")
    if db.meter_readings.find_one({"room_id": room_id, "month": {"$gte": month}}):
        raise ValueError("A reading for this month or a later one already exists")
    previous = db.meter_readings.find_one(
        {"room_id": room_id, "month": {"$lt": month}}, sort=[("month", -1)])
    if previous and value < previous["value"]:
        raise ValueError("Reading is lower than the previous one")

    UPLOADS.mkdir(parents=True, exist_ok=True)
    path = UPLOADS / f"{uuid.uuid4().hex}{EXTENSIONS[content_type]}"
    path.write_bytes(content)
    db.meter_readings.insert_one({"room_id": room_id, "month": month, "value": value,
                                  "photo_path": str(path), "confirmed_by": oid(user["id"])})
    if not previous:  # the first reading is only the starting point
        return {"units": 0, "share": 0}

    units = round(value - previous["value"], 2)
    tenancies = list(db.tenancies.find({"room_id": room_id, "left_date": None}))
    share = round(units * reading["rate"] / len(tenancies), 2) if tenancies else 0
    for tenancy in tenancies:
        db.bills.insert_one({"tenancy_id": tenancy["_id"], "month": month,
                             "type": "electricity", "amount": share, "units": units,
                             "rate": reading["rate"], "created_at": now()})
    return {"units": units, "share": share}


def add_deduction(data, user):
    tenancy = _tenancy(data["tenancy_id"])
    deposit = sum(d["amount"] for d in db.deposits.find({"tenancy_id": tenancy["_id"]}))
    used = sum(d["amount"] for d in db.deductions.find({"tenancy_id": tenancy["_id"]}))
    if used + data["amount"] > deposit:
        raise ValueError("Deductions cannot be more than the deposit")
    db.deductions.insert_one({"tenancy_id": tenancy["_id"], "item": data["item"],
                              "amount": data["amount"], "status": "pending",
                              "added_by": oid(user["id"]), "date": now()})
    return {"added": True}


def dispute_deduction(deduction_id, user):
    result = db.deductions.update_one(
        {"_id": oid(deduction_id), "status": "pending",
         "tenancy_id": {"$in": _my_tenancy_ids(user["id"])}},
        {"$set": {"status": "disputed"}})
    if not result.matched_count:
        raise LookupError("Deduction not found")
    return {"status": "disputed"}
