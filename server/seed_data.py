# server/seed_data.py
"""Starting data: 5 users. Run once on an empty database."""
from database import create_indexes, db
from services import (auth_service, billing_service, chat_service,
                      maintenance_service, property_service)

PASSWORD = "lodge12345"

if db.rooms.count_documents({}):
    raise SystemExit("Database already has rooms, nothing added.")
create_indexes()


def user(name, phone, role, guardian=None):
    return auth_service.create_user(name, phone, role, PASSWORD, guardian)["id"]


owner = user("Aditya Raj", "9000000001", "owner")
warden = user("Sunil Prasad", "9000000002", "warden")
user("Meena Devi", "9000000003", "trusted_contact")
resident = user("Rahul Kumar", "9000000004", "resident", guardian="9000000006")
second = user("Amit Singh", "9000000005", "resident", guardian="9000000007")

room = property_service.add_room("101", 2, 3000, ["L1", "L2"])["id"]
property_service.add_room("102", 3, 2500)  # stays unverified, for testing
property_service.verify_room(room, owner)
tenancy = property_service.allocate_bed(resident, room)["id"]
property_service.assign_locker(tenancy, "L1")
tenancy_2 = property_service.allocate_bed(second, room)["id"]
property_service.assign_locker(tenancy_2, "L2")

billing_service.record_deposit(tenancy, 3000, None)
billing_service.record_deposit(tenancy_2, 3000, None)
billing_service.add_meter_reading(room, "2026-10", 1200, None, warden, 9)
billing_service.add_meter_reading(room, "2026-11", 1260, None, warden, 9)
billing_service.generate_rent_bills("2026-12")
billing_service.record_payment(tenancy, 2000, "cash", warden)

maintenance_service.set_water_schedule("06:00", "05:30")

chat_service.add_document("data/documents/lodge_rules.md", "rules")
chat_service.add_document("data/documents/agreement_101.md", "agreement", resident)

print(f"5 users added. Password for all: {PASSWORD}")