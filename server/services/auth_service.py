# server/services/auth_service.py
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from bson import ObjectId
from bson.errors import InvalidId

from database import db

ROLES = {"resident", "warden", "owner", "trusted_contact"}
IST = ZoneInfo("Asia/Kolkata")


class AuthError(Exception):
    pass


# ---------- shared helpers ----------
def now():
    return datetime.now(timezone.utc)


def oid(value):
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise ValueError("Invalid id")


def show_time(value):
    """MongoDB returns UTC without a timezone; show it in Indian time."""
    return value.replace(tzinfo=timezone.utc).astimezone(IST).strftime("%d %b %Y, %H:%M")


# ---------- passwords ----------
def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def _matches(password, stored):
    salt, digest = stored.split("$")
    check = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**14, r=8, p=1)
    return hmac.compare_digest(check.hex(), digest)


def _key(token):
    return hashlib.sha256(token.encode()).hexdigest()


# ---------- sessions ----------
def create_user(name, phone, role, password, guardian_contact=None):
    if role not in ROLES:
        raise ValueError("Unknown role")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters")
    if db.users.find_one({"phone": phone}):
        raise ValueError("Phone number already registered")
    user = {"name": name, "phone": phone, "role": role,
            "password_hash": hash_password(password), "guardian_contact": guardian_contact}
    db.users.insert_one(user)
    return {"id": str(user["_id"])}


def login(phone, password):
    user = db.users.find_one({"phone": phone})
    if not user or not _matches(password, user["password_hash"]):
        raise AuthError("Wrong phone number or password.")
    token = secrets.token_urlsafe(32)
    db.sessions.insert_one({"_id": _key(token), "user_id": user["_id"],
                            "expires_at": now() + timedelta(hours=12)})
    return {"token": token, "role": user["role"], "name": user["name"]}


def user_from_token(token):
    session = db.sessions.find_one({"_id": _key(token), "expires_at": {"$gt": now()}})
    user = db.users.find_one({"_id": session["user_id"]}) if session else None
    if not user:
        raise AuthError("Please log in again.")
    return {"id": str(user["_id"]), "name": user["name"],
            "phone": user["phone"], "role": user["role"]}


def logout(token):
    db.sessions.delete_one({"_id": _key(token)})
