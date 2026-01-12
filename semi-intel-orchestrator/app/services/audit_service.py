from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.db.models.conversation import Conversation, Message
from typing import Dict, Any, Optional
import uuid

class AuditService:
    async def get_or_create_conversation(self, db: AsyncSession, conversation_id: Optional[str], user_id: str = "default_user") -> Conversation:
        if conversation_id:
            # Try to fetch existing
            stmt = select(Conversation).where(Conversation.id == int(conversation_id))
            result = await db.execute(stmt)
            conversation = result.scalar_one_or_none()
            if conversation:
                return conversation
        
        # Create new if not found or no ID provided
        # Note: In a real app, handle ID collision or use UUID for PK. 
        # For this phase, we let DB auto-increment ID, but track a UUID separately if needed.
        new_conv = Conversation(user_id=user_id)
        db.add(new_conv)
        await db.commit()
        await db.refresh(new_conv)
        return new_conv

    async def log_interaction(
        self, 
        db: AsyncSession, 
        conversation_id: int, 
        user_text: str, 
        assistant_response: Dict[str, Any]
    ):
        """
        Logs a full turn (User -> Assistant) into the database.
        """
        # 1. Log User Message
        user_msg = Message(
            conversation_id=conversation_id,
            role="user",
            content=user_text
        )
        db.add(user_msg)

        # 2. Log Assistant Message (including Tool Calls)
        assistant_msg = Message(
            conversation_id=conversation_id,
            role="assistant",
            content=assistant_response["content"],
            tool_calls=assistant_response.get("tool_calls", [])
        )
        db.add(assistant_msg)

        # 3. Commit
        await db.commit()