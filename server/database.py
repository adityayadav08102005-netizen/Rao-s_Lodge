# server/database.py
from pymongo import MongoClient

from config import settings

client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
db = client.get_default_database("aman_lodge")


def create_indexes():
    """Database-level guards against duplicate records."""
    db.users.create_index("phone", unique=True)
    db.rooms.create_index("number", unique=True)
    db.payments.create_index("receipt_no", unique=True)
    db.bills.create_index([("tenancy_id", 1), ("month", 1), ("type", 1)], unique=True)
    db.meter_readings.create_index([("room_id", 1), ("month", 1)], unique=True)
    db.tenancies.create_index(
        "user_id", unique=True,
        partialFilterExpression={"left_date": {"$type": "null"}})