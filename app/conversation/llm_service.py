"""Real LLM service using Anthropic Claude API."""

import re
from typing import Dict, Any, List, Optional
from anthropic import Anthropic
from app.config import Settings
from app.models.requests import Intent


def strip_emojis(text: str) -> str:
    emoji_pattern = re.compile("["
        u"\U0001F600-\U0001F64F"
        u"\U0001F300-\U0001F5FF"
        u"\U0001F680-\U0001F6FF"
        u"\U0001F1E0-\U0001F1FF"
        u"\U00002702-\U000027B0"
        u"\U000024C2-\U0001F251"
        u"\U0001F900-\U0001F9FF"
        u"\U00002600-\U000026FF"
        u"\U00002700-\U000027BF"
        "]+", flags=re.UNICODE)
    return emoji_pattern.sub(r'', text)


class LLMService:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = Anthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = settings.LLM_MODEL

    def recognize_intent(
        self,
        message: str,
        conversation_history: List[Dict[str, str]] = None,
        current_state: Dict[str, Any] = None
    ) -> Intent:
        context_str = ""
        if current_state:
            current_step = current_state.get("current_step", "initial")
            if current_step != "initial" and current_step != "completed":
                context_str = f"\n\nIMPORTANT CONTEXT: The user is currently in the middle of booking a service.\nCurrent step: {current_step}"
                if current_state.get("selected_vin"):
                    context_str += f"\nVehicle selected: {current_state['selected_vin']}"
                if current_state.get("selected_service_ids"):
                    context_str += f"\nServices selected: {current_state['selected_service_ids']}"

        system_prompt = f"""You are an intent classifier for a Volvo service booking chatbot.
{context_str}

Classify the user's message into ONE of these intents:
- GREETING: User is greeting or starting conversation (ONLY if they don't mention any service need)
- BOOK_SERVICE: User wants to schedule/book a service appointment OR is continuing an existing booking flow (selecting vehicle, service, time, etc.) OR mentions ANY vehicle problem/issue/service need
- CANCEL_BOOKING: User wants to cancel an existing booking
- VIEW_BOOKINGS: User wants to see their bookings
- GET_VEHICLE_INFO: User wants information about their vehicle (NOT related to booking service)
- FIND_RETAILER: User wants to find a dealer/retailer location (NOT related to booking service)
- GET_SERVICE_INFO: User wants information about available services (NOT related to booking a specific service)
- GENERAL_QUESTION: User has a general question (NOT related to service needs or vehicle problems)
- UNKNOWN: Intent is unclear

CRITICAL RULES:
1. ANY mention of vehicle problems, issues, service needs, maintenance, repairs, or symptoms (brake issue, oil change, check engine light, etc.) should be classified as BOOK_SERVICE
2. Examples of BOOK_SERVICE: "I have a brake issue", "My check engine light is on", "I need an oil change", "braking system problem", "need service", "book appointment", etc.
3. If the user is in the middle of a booking flow and responds with selections like "first one", "oil change", "tomorrow", etc., classify as BOOK_SERVICE
4. Only use GENERAL_QUESTION for questions that are NOT about service needs or vehicle problems

Respond with ONLY the intent name (e.g., "BOOK_SERVICE"), nothing else."""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=50,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": message}
                ]
            )

            intent_text = response.content[0].text.strip().upper()

            # Map to Intent enum
            intent_map = {
                "GREETING": Intent.GREETING,
                "BOOK_SERVICE": Intent.BOOK_SERVICE,
                "CANCEL_BOOKING": Intent.CANCEL_BOOKING,
                "VIEW_BOOKINGS": Intent.VIEW_BOOKINGS,
                "GET_VEHICLE_INFO": Intent.GET_VEHICLE_INFO,
                "FIND_RETAILER": Intent.FIND_RETAILER,
                "GET_SERVICE_INFO": Intent.GET_SERVICE_INFO,
                "GENERAL_QUESTION": Intent.GENERAL_QUESTION,
                "UNKNOWN": Intent.UNKNOWN,
            }

            return intent_map.get(intent_text, Intent.UNKNOWN)

        except Exception as e:
            print(f"Error recognizing intent: {e}")
            return Intent.UNKNOWN

    def extract_entities(
        self,
        message: str,
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        context_str = ""
        if context:
            if "vehicles" in context:
                vehicles = context["vehicles"]
                context_str += "\nAvailable vehicles:\n"
                for v in vehicles:
                    context_str += f"- {v.year} {v.model} (VIN: {v.vin})\n"

            if "services" in context:
                services = context["services"]
                context_str += "\nAvailable services:\n"
                for s in services[:5]:  # Show first 5
                    context_str += f"- {s.name} (ID: {s.id})\n"

            if "retailers" in context:
                retailers = context["retailers"]
                context_str += "\nAvailable retailers:\n"
                for r in retailers:
                    context_str += f"- {r.name} (ID: {r.id})\n"

        system_prompt = f"""Extract entities from the user message.

Context:{context_str}

Extract these entities if present:
- vin: Vehicle VIN code
- vehicle_model: Vehicle model name
- service_ids: List of service IDs mentioned
- retailer_id: Retailer ID
- date: Date reference (format: YYYY-MM-DD)
- time: Time reference (format: HH:MM)
- transportation: Transportation preference (loaner/shuttle/wait)
- confirmation: Boolean confirmation (yes/no)

Return ONLY a JSON object with the extracted entities. If an entity is not found, omit it.
Example: {{"vin": "YV1ABC123", "service_ids": ["service_001"], "confirmation": true}}"""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=300,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": message}
                ]
            )

            import json
            entities_text = response.content[0].text.strip()

            try:
                entities = json.loads(entities_text)
                return entities
            except json.JSONDecodeError:
                return {}

        except Exception as e:
            print(f"Error extracting entities: {e}")
            return {}

    def generate_response(
        self,
        message: str,
        intent: Intent,
        context: Dict[str, Any] = None,
        conversation_history: List[Dict[str, str]] = None
    ) -> str:
        context_str = ""
        if context:
            context_str = f"\n\nContext: {str(context)}"

        history_str = ""
        if conversation_history:
            history_str = "\n\nConversation history:\n"
            for msg in conversation_history[-5:]:  # Last 5 messages
                history_str += f"{msg['role']}: {msg['content']}\n"

        system_prompt = f"""You are a helpful Volvo service booking assistant.

Your role:
- Help users schedule service appointments
- Provide information about Volvo services
- Help find nearby retailers
- Answer questions professionally and warmly

IMPORTANT: Do NOT use emojis in your responses. Use plain text only.

Current intent: {intent.value}
{context_str}
{history_str}

Respond naturally and helpfully. Keep responses concise but friendly."""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=500,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": message}
                ]
            )

            text_response = response.content[0].text.strip()
            return strip_emojis(text_response)

        except Exception as e:
            print(f"Error generating response: {e}")
            return "I apologize, but I'm having trouble processing your request. Please try again."
