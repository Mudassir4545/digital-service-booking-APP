"""
Pattern-based intent recognition and entity extraction.

This simulates LLM capabilities without API calls for the demo.
For production, replace with real Anthropic Claude API calls.
"""

import re
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from app.models.requests import Intent


def recognize_intent(message: str) -> Intent:
    """
    Recognize user intent from message using pattern matching.

    In production, replace with:
        response = anthropic_client.messages.create(
            model="claude-3-5-sonnet-20241022",
            messages=[{"role": "user", "content": message}],
            system="Classify this intent: ..."
        )

    Args:
        message: User message text

    Returns:
        Recognized intent
    """
    message_lower = message.lower()

    # Greeting patterns
    if any(word in message_lower for word in ["hello", "hi", "hey", "good morning", "good afternoon"]):
        return Intent.GREETING

    # Booking patterns
    booking_keywords = [
        "book", "schedule", "appointment", "need", "want",
        "oil change", "maintenance", "service", "brake", "tire",
        "alignment", "diagnostic", "check engine", "wiper", "bulb"
    ]
    if any(word in message_lower for word in booking_keywords):
        return Intent.BOOK_SERVICE

    # Cancellation patterns
    if any(word in message_lower for word in ["cancel", "remove", "delete"]):
        return Intent.CANCEL_BOOKING

    # View bookings
    if any(phrase in message_lower for phrase in ["my booking", "my appointment", "show booking", "view booking"]):
        return Intent.VIEW_BOOKINGS

    # Vehicle info
    if any(phrase in message_lower for phrase in ["my vehicle", "my car", "my volvo", "vehicle info"]):
        return Intent.GET_VEHICLE_INFO

    # Find retailer
    if any(word in message_lower for word in ["dealer", "retailer", "location", "nearby", "closest"]):
        return Intent.FIND_RETAILER

    # Service info
    if "service" in message_lower and any(word in message_lower for word in ["what", "which", "cost", "price", "how much"]):
        return Intent.GET_SERVICE_INFO

    # General question
    if any(word in message_lower for word in ["what", "how", "why", "when", "where", "?"]):
        return Intent.GENERAL_QUESTION

    return Intent.UNKNOWN


def extract_entities(message: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Extract entities from user message.

    In production, replace with Claude API structured extraction.

    Args:
        message: User message
        context: Optional context (available vehicles, services, etc.)

    Returns:
        Extracted entities
    """
    entities = {}
    message_lower = message.lower()

    # Extract vehicle mentions
    if context and "vehicles" in context:
        for vehicle in context["vehicles"]:
            # Check for model name
            if vehicle.model.lower() in message_lower:
                entities["vin"] = vehicle.vin
                entities["vehicle_model"] = vehicle.model
                break

            # Check for VIN
            if vehicle.vin.lower() in message_lower:
                entities["vin"] = vehicle.vin
                break

    # Extract service mentions
    if context and "services" in context:
        mentioned_services = []
        for service in context["services"]:
            if service.name.lower() in message_lower:
                mentioned_services.append(service.id)

        if mentioned_services:
            entities["service_ids"] = mentioned_services

    # Extract time/date references
    time_entities = extract_time_references(message)
    if time_entities:
        entities.update(time_entities)

    # Extract yes/no
    if re.search(r'\b(yes|yeah|yep|sure|ok|okay|confirm)\b', message_lower):
        entities["confirmation"] = True
    elif re.search(r'\b(no|nope|nah|cancel|nevermind)\b', message_lower):
        entities["confirmation"] = False

    # Extract transportation preference
    if "loaner" in message_lower:
        entities["transportation"] = "loaner"
    elif "shuttle" in message_lower:
        entities["transportation"] = "shuttle"
    elif "wait" in message_lower:
        entities["transportation"] = "wait"

    return entities


def extract_time_references(message: str) -> Dict[str, Any]:
    """
    Extract time/date references from message.

    Args:
        message: User message

    Returns:
        Dict with time-related entities
    """
    entities = {}
    message_lower = message.lower()
    now = datetime.utcnow()

    # Relative time
    if "tomorrow" in message_lower:
        entities["date"] = (now + timedelta(days=1)).date()
    elif "today" in message_lower:
        entities["date"] = now.date()
    elif "next week" in message_lower:
        entities["date"] = (now + timedelta(weeks=1)).date()

    # Day of week
    days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    for i, day in enumerate(days):
        if day in message_lower:
            # Calculate next occurrence of this day
            days_ahead = (i - now.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            entities["date"] = (now + timedelta(days=days_ahead)).date()
            break

    # Time of day (simple patterns)
    time_patterns = [
        (r'(\d{1,2})\s*am', lambda h: int(h)),
        (r'(\d{1,2})\s*pm', lambda h: int(h) + 12 if int(h) < 12 else int(h)),
        (r'(\d{1,2}):(\d{2})\s*am', lambda h, m: (int(h), int(m))),
        (r'(\d{1,2}):(\d{2})\s*pm', lambda h, m: (int(h) + 12 if int(h) < 12 else int(h), int(m))),
    ]

    for pattern, parser in time_patterns:
        match = re.search(pattern, message_lower)
        if match:
            parsed = parser(*match.groups())
            if isinstance(parsed, tuple):
                entities["hour"] = parsed[0]
                entities["minute"] = parsed[1]
            else:
                entities["hour"] = parsed
                entities["minute"] = 0
            break

    # Morning/afternoon/evening
    if "morning" in message_lower and "hour" not in entities:
        entities["hour"] = 9
    elif "afternoon" in message_lower and "hour" not in entities:
        entities["hour"] = 14
    elif "evening" in message_lower and "hour" not in entities:
        entities["hour"] = 17

    return entities


def generate_response_template(
    intent: Intent,
    context: Dict[str, Any]
) -> str:
    """
    Generate response template based on intent and context.

    In production, use Claude API for natural language generation.

    Args:
        intent: Recognized intent
        context: Conversation context

    Returns:
        Response message template
    """
    if intent == Intent.GREETING:
        return "Hello! I'm your Volvo service assistant. I can help you schedule service appointments, find nearby dealers, or answer questions about your vehicle. How can I help you today?"

    elif intent == Intent.BOOK_SERVICE:
        if "vehicles" in context and context["vehicles"]:
            vehicles = context["vehicles"]
            if len(vehicles) == 1:
                return f"I'll help you schedule service for your {vehicles[0].year} {vehicles[0].model}. What service do you need?"
            else:
                vehicle_list = "\n".join([f"• {v.year} {v.model} (VIN: {v.vin})" for v in vehicles])
                return f"I can help! Which vehicle needs service?\n{vehicle_list}"
        else:
            return "I'll help you schedule service. First, let me get your vehicle information."

    elif intent == Intent.GENERAL_QUESTION:
        return "I'm here to help with Volvo service appointments and vehicle information. Could you tell me more about what you need?"

    else:
        return "I'm not sure I understood that. I can help you schedule service appointments, find dealers, or answer questions about your Volvo. What would you like to do?"
