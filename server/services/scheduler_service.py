# server/services/scheduler_service.py
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from database import db
from services.auth_service import IST, now
from services.billing_service import due_for, generate_rent_bills


def _notify(user_id, message):
    db.notifications.insert_one({"user_id": user_id, "message": message, "created_at": now()})


def monthly_rent_bills():
    generate_rent_bills(datetime.now(IST).strftime("%Y-%m"))


def rent_reminders():
    for tenancy in db.tenancies.find({"left_date": None}):
        due = due_for(str(tenancy["user_id"]))
        if due > 0:
            _notify(tenancy["user_id"], f"Reminder: Rs {due} is due.")


def escalate_tickets():
    owners = [u["_id"] for u in db.users.find({"role": "owner"})]
    overdue = db.tickets.find({"status": {"$nin": ["resolved", "closed"]},
                               "escalated": {"$ne": True}, "deadline": {"$lt": now()}})
    for ticket in overdue:
        for owner_id in owners:
            _notify(owner_id, f"Overdue {ticket['category']} ticket: {ticket['description']}")
        db.tickets.update_one({"_id": ticket["_id"]}, {"$set": {"escalated": True}})


def create_scheduler():
    scheduler = BackgroundScheduler(
        timezone=IST, job_defaults={"misfire_grace_time": 86400, "coalesce": True})
    scheduler.add_job(monthly_rent_bills, "cron", day=1, hour=0, minute=5)
    scheduler.add_job(rent_reminders, "cron", day=5, hour=9)
    scheduler.add_job(escalate_tickets, "interval", hours=1)
    return scheduler
