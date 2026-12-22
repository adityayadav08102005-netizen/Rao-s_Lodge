# server/routes/chat.py
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from routes.auth import current_user
from services import chat_service

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


@router.post("")
def ask(body: ChatIn, user: dict = Depends(current_user)):
    return chat_service.ask(user["id"], body.question)