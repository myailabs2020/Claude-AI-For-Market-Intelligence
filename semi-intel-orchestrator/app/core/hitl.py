import json
import uuid
import logging
from redis import asyncio as aioredis
from app.core.config import settings
from typing import Optional, Dict, Any

logger = logging.getLogger("hitl-manager")

class HITLManager:
    """
    Manages 'Human-in-the-Loop' states.
    Stores pending tool calls in Redis with a short TTL (Time To Live).
    """
    SENSITIVE_TOOLS = ["draft_research_note", "send_email", "delete_file"]

    def __init__(self):
        self.redis = aioredis.from_url(settings.REDIS_URL, encoding="utf-8", decode_responses=True)
        self.ttl = 600 # 10 minutes to approve

    def is_sensitive(self, tool_name: str) -> bool:
        return tool_name in self.SENSITIVE_TOOLS

    async def create_pending_action(self, user_id: str, tool_name: str, tool_args: Dict[str, Any]) -> str:
        """
        Stashes the action and returns an Action ID.
        """
        action_id = str(uuid.uuid4())
        key = f"pending_action:{action_id}"
        
        payload = {
            "user_id": user_id,
            "tool_name": tool_name,
            "tool_args": tool_args,
            "status": "PENDING"
        }
        
        await self.redis.set(key, json.dumps(payload), ex=self.ttl)
        logger.info(f"Created pending action {action_id} for user {user_id}")
        return action_id

    async def retrieve_action(self, action_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieves action only if it belongs to the requesting user.
        """
        key = f"pending_action:{action_id}"
        data = await self.redis.get(key)
        
        if not data:
            return None
        
        payload = json.loads(data)
        if payload["user_id"] != user_id:
            logger.warning(f"Security Alert: User {user_id} tried to approve action {action_id} owned by {payload['user_id']}")
            return None
            
        return payload

    async def delete_action(self, action_id: str):
        await self.redis.delete(f"pending_action:{action_id}")