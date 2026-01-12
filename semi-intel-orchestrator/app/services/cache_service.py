import hashlib
import json
from redis import asyncio as aioredis
from app.core.config import settings
from typing import Optional

class CacheService:
    def __init__(self):
        self.redis = aioredis.from_url(settings.REDIS_URL)
        self.ttl = 300  # Cache for 5 minutes

    def _generate_key(self, message: str, history: list) -> str:
        """Create a unique hash based on the user query and recent history"""
        # We only look at the last message to keep it simple for this phase
        # In a real semantic cache, you'd use vector embeddings similarity
        payload = f"{message}-{len(history)}"
        return "chat_cache:" + hashlib.sha256(payload.encode()).hexdigest()

    async def get_cached_response(self, message: str, history: list) -> Optional[dict]:
        key = self._generate_key(message, history)
        data = await self.redis.get(key)
        if data:
            return json.loads(data)
        return None

    async def set_cached_response(self, message: str, history: list, response: dict):
        key = self._generate_key(message, history)
        # Store as JSON
        await self.redis.set(key, json.dumps(response), ex=self.ttl)