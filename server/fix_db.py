from getpass import getpass
from pathlib import Path
from urllib.parse import quote_plus
from pymongo import MongoClient

user = input("Database username: ").strip()
pw = getpass("Database password (hidden): ").strip()
print("Password length:", len(pw))
uri = f"mongodb+srv://{user}:{quote_plus(pw)}@cluster0.dwbd3mw.mongodb.net/aman_lodge"
MongoClient(uri).admin.command("ping")

env = Path(".env")
lines = [l for l in env.read_text().splitlines() if not l.startswith("MONGODB_URI=")]
env.write_text("\n".join(lines + [f"MONGODB_URI={uri}"]) + "\n")
print("Connected. Saved to .env")
