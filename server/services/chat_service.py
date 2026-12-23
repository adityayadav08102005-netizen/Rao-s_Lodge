# server/services/chat_service.py
import json
import re

from ai import rag
from ai.llm_client import AIUnavailable
from database import db
from services.auth_service import oid
from services.billing_service import my_bills

CREATOR_REPLY = (
    "This website was created by Aditya Raj, "
    "a final year student at ADYPU, Pune, India."
)

CREATOR_QUESTION = re.compile(
    r"\bwho\s+(created|made|built|developed)\s+(this|you|it)"
    r"(\s+(web\w*(\s+site)?|site|app|system|project))?\s*[?.!]*$"
    r"|\b(creator|developer)\s+of\s+(this|the)\s+(web|site|app|system|project)"
    r"|^who('s|\s+is)\s+(the|your)\s+(creator|developer)\s*[?.!]*$",
    re.IGNORECASE,
)

NO_ANSWER = re.compile(r"\s*i\s+(do\s+not|don['’]?t)\s+know[\s.!]*", re.IGNORECASE)

FALLBACK_REPLY = (
    "I couldn't find that in the lodge records. "
    "Please ask the owner or warden."
)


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
    question = message.strip()
    if CREATOR_QUESTION.search(question):
        return {"answer": CREATOR_REPLY, "sources": []}

    records = json.dumps(my_bills({"id": str(user_id)}), default=str)
    try:
        result = rag.answer(question, str(user_id), records)
    except AIUnavailable:
        return {"answer": "The assistant is not available right now.", "sources": []}

    if NO_ANSWER.fullmatch(result["answer"]):
        return {"answer": FALLBACK_REPLY, "sources": []}
    return result