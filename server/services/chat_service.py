# server/services/chat_service.py
import json

from ai import rag
from ai.llm_client import AIUnavailable
from database import db
from services.auth_service import oid
from services.billing_service import my_bills


def build_index():
    """Indexes only files listed in `documents`. ID documents are never indexed."""
    documents = [{"path": d["file_path"],
                  "owner_id": str(d["owner_id"]) if d.get("owner_id") else None}
                 for d in db.documents.find({"type": {"$ne": "id"}})]
    return rag.build_index(documents)


def add_document(file_path, type_, owner_id=None):
    db.documents.insert_one({"owner_id": oid(owner_id) if owner_id else None,
                             "type": type_, "file_path": file_path})
    return {"chunks": build_index()}


def ask(user_id, message):
    records = json.dumps(my_bills({"id": str(user_id)}), default=str)
    try:
        return rag.answer(message.strip(), str(user_id), records)
    except AIUnavailable:
        return {"answer": "The assistant is not available right now.", "sources": []}
