from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.llm_service import AnthropicService
from app.services.audit_service import AuditService
from app.db.session import get_db
from fastapi_limiter.depends import RateLimiter


router = APIRouter()
llm_service = AnthropicService()
audit_service = AuditService()

@router.post("/message", 
    response_model=ChatResponse, 
    dependencies=[Depends(RateLimiter(times=10, seconds=60))] # 10 req / minute
)
async def chat_endpoint(
    request: ChatRequest, 
    db: AsyncSession = Depends(get_db)
):
    try:
        # 1. Get or Create Conversation Session in DB
        # Note: request.conversation_id expects a string, but our DB uses Int for PK in this iteration.
        # In a full UUID setup, cast appropriately.
        conv_db_id = int(request.conversation_id) if request.conversation_id else None
        
        conversation = await audit_service.get_or_create_conversation(db, conv_db_id)
        
        # 2. TODO: In Phase 2, fetch previous messages from 'conversation' object to pass context to LLM
        history = [] 

        # 3. Run AI Logic
        result = await llm_service.run_conversation(history, request.message)
        
        # 4. Audit Log (Async Write)
        await audit_service.log_interaction(
            db=db,
            conversation_id=conversation.id,
            user_text=request.message,
            assistant_response=result
        )

        return ChatResponse(
            conversation_id=str(conversation.id),
            response=result["content"],
            tool_calls=result["tool_calls"],
            tokens_used=result["tokens"]
        )

    except Exception as e:
        print(f"Error: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))