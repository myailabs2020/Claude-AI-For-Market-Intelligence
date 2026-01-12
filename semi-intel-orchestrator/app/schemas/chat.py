from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal

class Message(BaseModel):
    role: Literal["user", "assistant"]
    content: str

class ChatRequest(BaseModel):
    conversation_id: Optional[str] = None
    message: str
    # Context filters for our specific domain
    context_filters: Optional[Dict[str, Any]] = Field(
        default_factory=lambda: {"tickers": [], "timeframe": "recent"}
    )

class ChatResponse(BaseModel):
    conversation_id: str
    response: str
    tool_calls: List[Dict[str, Any]] = [] # Audit what tools were used
    tokens_used: int = 0