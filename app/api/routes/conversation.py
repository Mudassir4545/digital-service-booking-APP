"""Conversation API endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from app.config import Settings, get_settings
from app.models.requests import MessageRequest, MessageResponse
from app.services.data_service import DataService
from app.services.factory import get_data_service_dependency
from app.conversation.manager import ConversationManager
from app.conversation.state import StateStore

router = APIRouter(prefix="/api/v1/conversation", tags=["conversation"])

# Global state store (in production, use dependency injection)
_state_store = None


def get_state_store(settings: Settings = Depends(get_settings)) -> StateStore:
    """Get or create state store instance."""
    global _state_store
    if _state_store is None:
        _state_store = StateStore(settings)
    return _state_store


@router.post("/message", response_model=MessageResponse)
async def send_message(
    request: MessageRequest,
    data_service: DataService = Depends(get_data_service_dependency),
    state_store: StateStore = Depends(get_state_store),
    settings: Settings = Depends(get_settings)
):
    """
    Send a message in the conversation.

    This endpoint processes user messages and returns bot responses.
    It handles the full booking flow using the conversation manager.

    Args:
        request: User message request
        data_service: Injected data service (mock or real)
        state_store: Conversation state storage
        settings: Application settings

    Returns:
        Bot response with message and optional quick replies

    Example:
        POST /api/v1/conversation/message
        {
            "userId": "user_123",
            "message": "I need an oil change for my XC90"
        }
    """
    try:
        # Create conversation manager
        manager = ConversationManager(data_service, state_store)

        # Process message
        response = await manager.process_message(request)

        # Add debug info if in debug mode
        if settings.DEBUG:
            response.debugInfo = {
                "api_mode": "mock" if settings.USE_MOCK_API else "real",
                "user_id": request.userId,
                "conversation_id": response.conversationId
            }

        return response

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing message: {str(e)}"
        )


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: str,
    state_store: StateStore = Depends(get_state_store)
):
    """
    Get conversation state by ID.

    Args:
        conversation_id: Conversation identifier
        state_store: State storage

    Returns:
        Conversation state
    """
    state = await state_store.get_conversation(conversation_id, user_id="system")

    if not state:
        raise HTTPException(
            status_code=404,
            detail=f"Conversation {conversation_id} not found"
        )

    return state


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    state_store: StateStore = Depends(get_state_store)
):
    """
    Delete a conversation.

    Args:
        conversation_id: Conversation identifier
        state_store: State storage

    Returns:
        Success status
    """
    success = state_store.delete_conversation(conversation_id)

    if not success:
        raise HTTPException(
            status_code=404,
            detail=f"Conversation {conversation_id} not found"
        )

    return {"status": "deleted", "conversationId": conversation_id}


@router.get("/users/{user_id}/conversations")
async def list_user_conversations(
    user_id: str,
    state_store: StateStore = Depends(get_state_store)
):
    """
    List all conversations for a user.

    Args:
        user_id: User identifier
        state_store: State storage

    Returns:
        List of conversation states
    """
    conversations = await state_store.list_user_conversations(user_id)
    return {"userId": user_id, "conversations": conversations}
