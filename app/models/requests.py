"""API request and response models for conversation management."""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum


class Intent(str, Enum):
    """Conversation intent classifications."""
    GREETING = "greeting"
    BOOK_SERVICE = "book_service"
    CANCEL_BOOKING = "cancel_booking"
    VIEW_BOOKINGS = "view_bookings"
    GET_VEHICLE_INFO = "get_vehicle_info"
    FIND_RETAILER = "find_retailer"
    GET_SERVICE_INFO = "get_service_info"
    GENERAL_QUESTION = "general_question"
    UNKNOWN = "unknown"


class ConversationStep(str, Enum):
    """Steps in the booking conversation flow."""
    INITIAL = "initial"
    VEHICLE_SELECTION = "vehicle_selection"
    SERVICE_SELECTION = "service_selection"
    RETAILER_SELECTION = "retailer_selection"
    TIMESLOT_SELECTION = "timeslot_selection"
    TRANSPORTATION_SELECTION = "transportation_selection"
    CONFIRMATION = "confirmation"
    COMPLETED = "completed"


class MessageRequest(BaseModel):
    """User message request."""
    conversationId: Optional[str] = Field(None, description="Conversation ID (auto-generated if not provided)")
    userId: str = Field(..., description="User ID")
    message: str = Field(..., description="User message text")
    context: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional context")

    class Config:
        json_schema_extra = {
            "example": {
                "conversationId": "conv_123",
                "userId": "user_123",
                "message": "I need an oil change for my XC90",
                "context": {}
            }
        }


class QuickReply(BaseModel):
    """Quick reply button option."""
    text: str = Field(..., description="Display text")
    value: str = Field(..., description="Value to send when clicked")
    icon: Optional[str] = Field(None, description="Optional emoji icon")


class MessageResponse(BaseModel):
    """Bot response message."""
    conversationId: str = Field(..., description="Conversation ID")
    message: str = Field(..., description="Bot response text")
    quickReplies: List[QuickReply] = Field(default_factory=list, description="Quick reply options")
    intent: Optional[Intent] = Field(None, description="Recognized intent")
    currentStep: Optional[ConversationStep] = Field(None, description="Current conversation step")
    data: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional data (vehicles, services, etc.)")
    debugInfo: Optional[Dict[str, Any]] = Field(None, description="Debug information (only in debug mode)")

    class Config:
        json_schema_extra = {
            "example": {
                "conversationId": "conv_123",
                "message": "I can help! Which vehicle?\n• 2023 Volvo XC90\n• 2021 Volvo S60",
                "quickReplies": [
                    {"text": "2023 XC90", "value": "YV1ABC123"},
                    {"text": "2021 S60", "value": "YV1DEF789"}
                ],
                "intent": "book_service",
                "currentStep": "vehicle_selection",
                "data": {}
            }
        }


class ConversationState(BaseModel):
    """Conversation state for tracking progress."""
    conversationId: str = Field(..., description="Unique conversation ID")
    userId: str = Field(..., description="User ID")
    currentStep: ConversationStep = Field(default=ConversationStep.INITIAL, description="Current step")
    intent: Optional[Intent] = Field(None, description="Recognized intent")

    # Collected entities
    selectedVin: Optional[str] = Field(None, description="Selected vehicle VIN")
    selectedServiceIds: List[str] = Field(default_factory=list, description="Selected service IDs")
    selectedRetailerId: Optional[str] = Field(None, description="Selected retailer ID")
    selectedDateTime: Optional[datetime] = Field(None, description="Selected appointment time")
    selectedTransportation: Optional[str] = Field(None, description="Selected transportation option")

    # Context from initial message
    initialServiceMentions: List[str] = Field(default_factory=list, description="Services mentioned in initial request")

    # Additional data
    notes: Optional[str] = Field(None, description="User notes")
    conversationHistory: List[Dict[str, str]] = Field(default_factory=list, description="Message history")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    # Timestamps
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)

    def add_message(self, role: str, content: str):
        """Add a message to conversation history."""
        self.conversationHistory.append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat()
        })
        self.updatedAt = datetime.utcnow()

    def reset(self):
        """Reset state for new conversation."""
        self.currentStep = ConversationStep.INITIAL
        self.intent = None
        self.selectedVin = None
        self.selectedServiceIds = []
        self.selectedRetailerId = None
        self.selectedDateTime = None
        self.selectedTransportation = None
        self.notes = None
        self.updatedAt = datetime.utcnow()


class HealthCheckResponse(BaseModel):
    """Health check response."""
    status: str = Field(..., description="Service status")
    version: str = Field(..., description="API version")
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    mode: str = Field(..., description="API mode (mock or real)")
    services: Dict[str, str] = Field(..., description="Service health status")
