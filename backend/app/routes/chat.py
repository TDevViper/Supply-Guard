from fastapi import APIRouter

from app.models.event_model import ChatRequest, ChatResponse
from app.services.chat_service import answer

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    """Ask the AI analyst about current risks."""
    return answer(req.message.strip(), req.history)
