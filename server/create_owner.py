# server/create_owner.py
from getpass import getpass

from services.auth_service import create_user

create_user(input("Name: "), input("Phone: "), "owner", getpass("Password (8+ characters): "))
print("Owner account created")