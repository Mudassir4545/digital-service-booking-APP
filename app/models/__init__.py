"""Data models for the Volvo DSB Chatbot."""

from app.models.domain import (
    Vehicle,
    Service,
    Retailer,
    TimeSlot,
    Booking,
    BookingInput,
    TransportationOption,
    BookingStatus,
)
from app.models.requests import (
    MessageRequest,
    MessageResponse,
    ConversationState,
    Intent,
)

__all__ = [
    "Vehicle",
    "Service",
    "Retailer",
    "TimeSlot",
    "Booking",
    "BookingInput",
    "TransportationOption",
    "BookingStatus",
    "MessageRequest",
    "MessageResponse",
    "ConversationState",
    "Intent",
]
