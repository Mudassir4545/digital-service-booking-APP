"""Conversation state storage."""

import uuid
import json
import logging
from typing import Dict, Optional, List
from datetime import datetime
from app.models.requests import ConversationState, ConversationStep
from app.config import Settings

logger = logging.getLogger(__name__)

try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


class StateStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        self._memory_store: Dict[str, ConversationState] = {}
        self.redis_client = None

        if settings.USE_REDIS and REDIS_AVAILABLE:
            try:
                self.redis_client = redis.from_url(
                    settings.REDIS_URL,
                    password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
                    decode_responses=True,
                    encoding="utf-8"
                )
                logger.info(f"Redis client initialized: {settings.REDIS_URL}")
            except Exception as e:
                logger.warning(f"Redis initialization failed: {e}. Falling back to in-memory storage")
                self.redis_client = None
        elif settings.USE_REDIS and not REDIS_AVAILABLE:
            logger.warning("Redis enabled but redis package not installed. Run: pip install redis. Falling back to in-memory storage")

    def create_conversation(self, user_id: str) -> ConversationState:
        conversation_id = f"conv_{uuid.uuid4().hex[:12]}"
        state = ConversationState(
            conversationId=conversation_id,
            userId=user_id,
            currentStep=ConversationStep.INITIAL,
            createdAt=datetime.utcnow(),
            updatedAt=datetime.utcnow()
        )

        self._memory_store[conversation_id] = state
        return state

    async def get_conversation(self, conversation_id: str, user_id: str = None) -> Optional[ConversationState]:
        if self.redis_client and user_id:
            try:
                key = f"user:{user_id}:conv:{conversation_id}"
                data = await self.redis_client.get(key)

                if data:
                    return ConversationState.model_validate_json(data)
            except Exception as e:
                print(f"✗ Redis get failed: {e}")

        return self._memory_store.get(conversation_id)

    async def get_or_create_conversation(
        self,
        conversation_id: Optional[str],
        user_id: str
    ) -> ConversationState:
        if conversation_id:
            state = await self.get_conversation(conversation_id, user_id)
            if state:
                return state

        return self.create_conversation(user_id)

    async def save_conversation(self, state: ConversationState) -> None:
        state.updatedAt = datetime.utcnow()

        if self.redis_client:
            try:
                key = f"user:{state.userId}:conv:{state.conversationId}"

                await self.redis_client.setex(
                    key,
                    self.settings.REDIS_TTL,
                    state.model_dump_json()
                )

                user_convs_key = f"user:{state.userId}:conversations"
                await self.redis_client.sadd(user_convs_key, state.conversationId)
                await self.redis_client.expire(user_convs_key, self.settings.REDIS_TTL)

                if state.conversationHistory:
                    history_key = f"user:{state.userId}:conv:{state.conversationId}:history"
                    await self.redis_client.setex(
                        history_key,
                        self.settings.REDIS_TTL,
                        json.dumps(state.conversationHistory)
                    )
            except Exception as e:
                print(f"✗ Redis save failed: {e}")
                print("  Falling back to in-memory storage")
                self._memory_store[state.conversationId] = state
        else:
            self._memory_store[state.conversationId] = state

    def delete_conversation(self, conversation_id: str) -> bool:
        if conversation_id in self._memory_store:
            del self._memory_store[conversation_id]
            return True
        return False

    async def list_user_conversations(self, user_id: str) -> List[ConversationState]:
        if self.redis_client:
            try:
                user_convs_key = f"user:{user_id}:conversations"
                conv_ids = await self.redis_client.smembers(user_convs_key)

                conversations = []
                for conv_id in conv_ids:
                    conv = await self.get_conversation(conv_id, user_id)
                    if conv:
                        conversations.append(conv)

                return conversations
            except Exception as e:
                print(f"✗ Redis list failed: {e}")

        return [
            state for state in self._memory_store.values()
            if state.userId == user_id
        ]

    async def get_message_history(
        self,
        user_id: str,
        conversation_id: str,
        limit: int = 50
    ) -> List[Dict]:
        if self.redis_client:
            try:
                history_key = f"user:{user_id}:conv:{conversation_id}:history"
                data = await self.redis_client.get(history_key)

                if data:
                    history = json.loads(data)
                    return history[-limit:]
            except Exception as e:
                print(f"✗ Redis get history failed: {e}")

        state = self._memory_store.get(conversation_id)
        return state.conversationHistory[-limit:] if state and hasattr(state, 'conversationHistory') else []

    async def close(self):
        if self.redis_client:
            await self.redis_client.close()
