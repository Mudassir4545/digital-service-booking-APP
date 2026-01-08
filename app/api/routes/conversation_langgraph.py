"""
Conversation API endpoints using LangGraph manager.

This replaces the simple pattern-based manager with LangGraph + real LLM.
"""

from fastapi import APIRouter, Depends, HTTPException
from app.config import Settings, get_settings
from app.models.requests import MessageRequest, MessageResponse
from app.services.data_service import DataService
from app.services.factory import get_data_service_dependency
from app.conversation.langgraph_manager import LangGraphConversationManager

router = APIRouter(prefix="/api/v1/conversation", tags=["conversation-langgraph"])

# Global manager instance
_langgraph_manager = None


def get_langgraph_manager(
    data_service: DataService = Depends(get_data_service_dependency),
    settings: Settings = Depends(get_settings)
) -> LangGraphConversationManager:
    """Get or create LangGraph conversation manager instance."""
    global _langgraph_manager
    if _langgraph_manager is None:
        _langgraph_manager = LangGraphConversationManager(data_service, settings)
    return _langgraph_manager


@router.post("/message", response_model=MessageResponse)
async def send_message_langgraph(
    request: MessageRequest,
    manager: LangGraphConversationManager = Depends(get_langgraph_manager),
    settings: Settings = Depends(get_settings)
):
    """
    Send a message using LangGraph + real LLM.

    This endpoint uses:
    - LangGraph for conversation flow management
    - Claude API for intent recognition
    - Claude API for entity extraction
    - Claude API for natural response generation

    Args:
        request: User message request
        manager: LangGraph conversation manager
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
        # Validate API key is set
        if not settings.ANTHROPIC_API_KEY or settings.ANTHROPIC_API_KEY == "your-api-key-here":
            raise HTTPException(
                status_code=500,
                detail="ANTHROPIC_API_KEY not configured. Please set it in .env file."
            )

        # Process message with LangGraph
        response = await manager.process_message(request)

        # Add debug info if in debug mode
        if settings.DEBUG:
            response.debugInfo = {
                "api_mode": "mock" if settings.USE_MOCK_API else "real",
                "llm_model": settings.LLM_MODEL,
                "user_id": request.userId,
                "conversation_id": response.conversationId,
                "using": "LangGraph + Claude API"
            }

        return response

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing message: {str(e)}"
        )
