"""LangGraph-based conversation manager."""

from typing import Dict, Any, List, TypedDict, Annotated
from datetime import datetime, timedelta
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import HumanMessage, AIMessage

from app.models.requests import (
    MessageRequest,
    MessageResponse,
    ConversationState,
    ConversationStep,
    Intent,
    QuickReply,
)
from app.models.domain import BookingInput, TransportationOption
from app.services.data_service import DataService
from app.conversation.llm_service import LLMService
from app.conversation.service_mapper import ServiceMapper
from app.conversation.retailer_mapper import RetailerMapper
from app.config import Settings


class GraphState(TypedDict):
    conversation_id: str
    user_id: str
    current_step: str
    intent: str
    messages: List[Dict[str, str]]
    selected_vin: str | None
    selected_service_ids: List[str]
    selected_retailer_id: str | None
    selected_datetime: str | None
    selected_transportation: str | None
    initial_service_mentions: List[str]
    vehicles: List[Dict] | None
    services: List[Dict] | None
    retailers: List[Dict] | None
    available_slots: List[Dict] | None
    response_message: str
    quick_replies: List[Dict[str, str]]


class LangGraphConversationManager:
    def __init__(self, data_service: DataService, settings: Settings):
        self.data_service = data_service
        self.settings = settings
        self.llm_service = LLMService(settings)
        self.memory = MemorySaver()
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        workflow = StateGraph(GraphState)
        workflow.add_node("recognize_intent", self._recognize_intent_node)
        workflow.add_node("greet", self._greet_node)
        workflow.add_node("select_vehicle", self._select_vehicle_node)
        workflow.add_node("select_service", self._select_service_node)
        workflow.add_node("select_retailer", self._select_retailer_node)
        workflow.add_node("select_timeslot", self._select_timeslot_node)
        workflow.add_node("select_transportation", self._select_transportation_node)
        workflow.add_node("confirm_booking", self._confirm_booking_node)
        workflow.add_node("create_booking", self._create_booking_node)
        workflow.add_node("view_bookings", self._view_bookings_node)
        workflow.add_node("get_vehicle_info", self._get_vehicle_info_node)
        workflow.add_node("general_response", self._general_response_node)

        workflow.set_entry_point("recognize_intent")

        workflow.add_conditional_edges(
            "recognize_intent",
            self._route_after_intent,
            {
                "greet": "greet",
                "select_vehicle": "select_vehicle",
                "select_service": "select_service",
                "select_retailer": "select_retailer",
                "select_timeslot": "select_timeslot",
                "select_transportation": "select_transportation",
                "confirm": "confirm_booking",
                "create": "create_booking",
                "view_bookings": "view_bookings",
                "vehicle_info": "get_vehicle_info",
                "general": "general_response",
                "end": END
            }
        )

        for node in ["greet", "select_vehicle", "select_service", "select_retailer",
                     "select_timeslot", "select_transportation", "confirm_booking",
                     "create_booking", "view_bookings", "get_vehicle_info", "general_response"]:
            workflow.add_edge(node, END)

        return workflow.compile(checkpointer=self.memory)

    async def process_message(self, request: MessageRequest) -> MessageResponse:
        conversation_id = request.conversationId or f"conv_{datetime.utcnow().timestamp()}"
        config = {"configurable": {"thread_id": conversation_id}}

        checkpoint_tuple = self.memory.get_tuple(config)

        if checkpoint_tuple and checkpoint_tuple.checkpoint:
            previous_values = checkpoint_tuple.checkpoint.get("channel_values", {})
            messages = previous_values.get("messages", [])
            messages.append({"role": "user", "content": request.message})

            state = {
                **previous_values,
                "messages": messages,
                "response_message": "",
                "quick_replies": []
            }
        else:
            state = {
                "conversation_id": conversation_id,
                "user_id": request.userId,
                "current_step": ConversationStep.INITIAL.value,
                "intent": None,
                "messages": [{"role": "user", "content": request.message}],
                "selected_vin": None,
                "selected_service_ids": [],
                "selected_retailer_id": None,
                "selected_datetime": None,
                "selected_transportation": None,
                "initial_service_mentions": [],
                "vehicles": None,
                "services": None,
                "retailers": None,
                "available_slots": None,
                "response_message": "",
                "quick_replies": []
            }

        result = await self.graph.ainvoke(state, config)

        quick_replies = [
            QuickReply(text=qr["text"], value=qr["value"])
            for qr in result.get("quick_replies", [])
        ]

        return MessageResponse(
            conversationId=conversation_id,
            message=result["response_message"],
            quickReplies=quick_replies,
            intent=Intent(result["intent"]) if result.get("intent") else None,
            currentStep=ConversationStep(result["current_step"]) if result.get("current_step") else None,
            data={
                "vehicles": result.get("vehicles"),
                "services": result.get("services"),
                "retailers": result.get("retailers")
            }
        )

    async def _recognize_intent_node(self, state: GraphState) -> GraphState:
        last_message = state["messages"][-1]["content"]

        intent = self.llm_service.recognize_intent(
            last_message,
            state.get("messages", []),
            current_state=state
        )

        state["intent"] = intent.value
        return state

    def _route_after_intent(self, state: GraphState) -> str:
        intent = state.get("intent", "")
        current_step = state.get("current_step", ConversationStep.INITIAL.value)

        if current_step != ConversationStep.INITIAL.value and current_step != ConversationStep.COMPLETED.value:
            if intent in [Intent.VIEW_BOOKINGS.value, Intent.GET_VEHICLE_INFO.value, Intent.CANCEL_BOOKING.value]:
                if intent == Intent.VIEW_BOOKINGS.value:
                    return "view_bookings"
                elif intent == Intent.GET_VEHICLE_INFO.value:
                    return "vehicle_info"
                else:
                    return "general"

            if current_step == ConversationStep.VEHICLE_SELECTION.value:
                return "select_service"
            elif current_step == ConversationStep.SERVICE_SELECTION.value:
                return "select_retailer"
            elif current_step == ConversationStep.RETAILER_SELECTION.value:
                return "select_timeslot"
            elif current_step == ConversationStep.TIMESLOT_SELECTION.value:
                return "select_transportation"
            elif current_step == ConversationStep.TRANSPORTATION_SELECTION.value:
                return "confirm"
            elif current_step == ConversationStep.CONFIRMATION.value:
                return "create"

        if intent == Intent.GREETING.value:
            return "greet"

        if intent == Intent.BOOK_SERVICE.value:
            return "select_vehicle"

        if intent == Intent.VIEW_BOOKINGS.value:
            return "view_bookings"

        if intent == Intent.GET_VEHICLE_INFO.value:
            return "vehicle_info"

        return "general"

    async def _greet_node(self, state: GraphState) -> GraphState:
        message = (
            "Hello! I'm your Volvo service assistant. 👋\n\n"
            "I can help you:\n"
            "• Schedule service appointments\n"
            "• Find nearby Volvo retailers\n"
            "• View or cancel existing bookings\n\n"
            "What would you like to do today?"
        )

        state["response_message"] = message
        state["quick_replies"] = [
            {"text": "Schedule Service", "value": "I need to schedule service"},
            {"text": "View Bookings", "value": "Show my bookings"},
            {"text": "Find Dealers", "value": "Find nearby dealers"}
        ]
        state["current_step"] = ConversationStep.INITIAL.value

        return state

    async def _select_vehicle_node(self, state: GraphState) -> GraphState:
        if not state.get("initial_service_mentions"):
            all_services = await self.data_service.get_services()
            from types import SimpleNamespace
            service_objects = [SimpleNamespace(id=svc.id, name=svc.name) for svc in all_services]

            matched_services = None
            for msg in reversed(state["messages"]):
                if msg["role"] == "user":
                    test_matched = ServiceMapper.find_matching_services(msg["content"], service_objects)
                    if test_matched:
                        matched_services = test_matched
                        break

            if matched_services:
                state["initial_service_mentions"] = [svc.name for svc in matched_services]

        vehicles = await self.data_service.get_connected_vehicles(state["user_id"])

        if len(vehicles) == 1:
            state["selected_vin"] = vehicles[0].vin
            state["current_step"] = ConversationStep.VEHICLE_SELECTION.value
            return await self._select_service_node(state)

        message = "Which vehicle needs service?"

        state["response_message"] = message
        state["quick_replies"] = [
            {"text": f"{v.year} {v.model}", "value": v.vin}
            for v in vehicles
        ]
        state["vehicles"] = [v.model_dump() for v in vehicles]
        state["current_step"] = ConversationStep.VEHICLE_SELECTION.value

        return state

    async def _select_service_node(self, state: GraphState) -> GraphState:
        last_message = state["messages"][-1]["content"].strip()

        if not state.get("selected_vin"):
            vehicles = state.get("vehicles", [])
            if vehicles:
                for v in vehicles:
                    if v["vin"] in last_message or last_message == v["vin"]:
                        state["selected_vin"] = v["vin"]
                        break

            if not state.get("selected_vin") and vehicles:
                try:
                    entities = self.llm_service.extract_entities(
                        last_message,
                        {"vehicles": vehicles}
                    )
                    if "vin" in entities:
                        state["selected_vin"] = entities["vin"]
                except Exception as e:
                    print(f"Error extracting VIN: {e}")

        if not state.get("selected_vin"):
            state["response_message"] = "Please select a vehicle first."
            return state

        vehicle = await self.data_service.get_vehicle_details(state["selected_vin"])
        recommended = await self.data_service.get_recommended_services(state["selected_vin"])
        all_services = await self.data_service.get_services()

        initial_mentions = state.get("initial_service_mentions", [])

        if initial_mentions and not state.get("selected_service_ids"):
            for mention in initial_mentions:
                for svc in all_services:
                    if svc.name.lower() == mention.lower():
                        if svc.id not in state["selected_service_ids"]:
                            state["selected_service_ids"].append(svc.id)
                        break

        if state.get("selected_service_ids"):
            selected_names = []
            for svc_id in state["selected_service_ids"]:
                for svc in all_services:
                    if svc.id == svc_id:
                        selected_names.append(f"{svc.name} (${svc.basePrice})")
                        break

            message = f"Great! Based on your request, I've selected:\n"
            for name in selected_names:
                message += f"* {name}\n"
            message += "\n**Other Available Services:**\n"
            for svc in all_services:
                if svc.id not in state["selected_service_ids"]:
                    message += f"• {svc.name} (${svc.basePrice})\n"
            message += "\nWould you like to add any other services, or continue to select a location?"
        else:
            message = f"Great! For your {vehicle.year} {vehicle.model}:\n\n"
            if recommended:
                message += "**Recommended Services:**\n"
                for svc in recommended:
                    message += f"• {svc.name} (${svc.basePrice})\n"
                message += "\n**All Available Services:**\n"
                for svc in all_services:
                    if not svc.isRecommended:
                        message += f"• {svc.name} (${svc.basePrice})\n"
            else:
                message += "**Available Services:**\n"
                for svc in all_services:
                    message += f"• {svc.name} (${svc.basePrice})\n"
            message += "\nWhich service(s) do you need?"

        state["response_message"] = message
        state["quick_replies"] = [
            {"text": s.name, "value": s.id}
            for s in all_services
        ]
        state["services"] = [s.model_dump() for s in all_services]
        state["current_step"] = ConversationStep.SERVICE_SELECTION.value

        return state

    async def _select_retailer_node(self, state: GraphState) -> GraphState:
        last_message = state["messages"][-1]["content"]
        services = [s for s in state.get("services", [])]

        # Check for additional services being mentioned
        from types import SimpleNamespace
        service_objects = [
            SimpleNamespace(id=svc["id"], name=svc["name"])
            for svc in services
        ]

        new_services, wants_to_add = ServiceMapper.detect_additional_services(
            last_message,
            service_objects,
            state.get("selected_service_ids", [])
        )

        # If new services detected, add them and go back to service selection
        if new_services:
            for new_svc in new_services:
                if new_svc.id not in state["selected_service_ids"]:
                    state["selected_service_ids"].append(new_svc.id)

            service_names = [svc.name for svc in new_services]
            state["response_message"] = (
                f"I've added the following service(s):\n"
                f"{''.join('• ' + name + chr(10) for name in service_names)}\n"
                "Let me show you the updated service list before we continue."
            )
            state["current_step"] = ConversationStep.SERVICE_SELECTION.value
            return await self._select_service_node(state)

        # Original service detection logic for first-time selection
        for service in services:
            service_name_lower = service["name"].lower()
            last_message_lower = last_message.lower()

            if service["id"] in last_message:
                if service["id"] not in state["selected_service_ids"]:
                    state["selected_service_ids"].append(service["id"])
                continue

            if service_name_lower in last_message_lower:
                if service["id"] not in state["selected_service_ids"]:
                    state["selected_service_ids"].append(service["id"])
                continue

            service_keywords = set(service_name_lower.split())
            message_words = set(last_message_lower.split())
            common_words = {"check", "the", "a", "an", "for", "and", "or"}
            service_keywords -= common_words
            if len(service_keywords) > 0 and service_keywords.issubset(message_words):
                if service["id"] not in state["selected_service_ids"]:
                    state["selected_service_ids"].append(service["id"])
                continue

        if not state["selected_service_ids"] and services:
            matched_services = ServiceMapper.find_matching_services(
                last_message,
                service_objects
            )

            for matched in matched_services:
                if matched.id not in state["selected_service_ids"]:
                    state["selected_service_ids"].append(matched.id)

        if not state["selected_service_ids"] and services:
            try:
                entities = self.llm_service.extract_entities(
                    last_message,
                    {"services": services}
                )
                if "service_ids" in entities:
                    service_ids = entities["service_ids"]
                    if isinstance(service_ids, list):
                        state["selected_service_ids"] = service_ids
                    else:
                        state["selected_service_ids"] = [service_ids]
            except Exception as e:
                print(f"Error extracting service IDs: {e}")

        if not state["selected_service_ids"]:
            state["response_message"] = "Please select at least one service."
            return state

        retailers = await self.data_service.get_retailers(40.7128, -74.0060, radius_miles=25)

        message = "Here are the nearest Volvo retailers:\n\n"
        for retailer in retailers:
            next_available = retailer.nextAvailable.strftime("%b %d, %I:%M %p") if retailer.nextAvailable else "Call"
            message += f"**{retailer.name}** ⭐{retailer.rating}\n📍 {retailer.distance} mi • 📅 Next: {next_available}\n\n"

        state["response_message"] = message
        state["quick_replies"] = [
            {"text": f"{r.name} ({r.distance}mi)", "value": r.id}
            for r in retailers
        ]
        state["retailers"] = [r.model_dump() for r in retailers]
        state["current_step"] = ConversationStep.RETAILER_SELECTION.value

        return state

    async def _select_timeslot_node(self, state: GraphState) -> GraphState:
        last_message = state["messages"][-1]["content"]

        if not state.get("selected_retailer_id"):
            retailers_data = state.get("retailers", [])

            if retailers_data:
                from types import SimpleNamespace
                retailer_objects = [
                    SimpleNamespace(id=r["id"], name=r["name"])
                    for r in retailers_data
                ]

                matched_retailer = RetailerMapper.find_retailer(last_message, retailer_objects)
                if matched_retailer:
                    state["selected_retailer_id"] = matched_retailer.id

            if not state.get("selected_retailer_id") and retailers_data:
                try:
                    from types import SimpleNamespace
                    retailer_objects_for_llm = [
                        SimpleNamespace(**r) if isinstance(r, dict) else r
                        for r in retailers_data
                    ]

                    entities = self.llm_service.extract_entities(
                        last_message,
                        {"retailers": retailer_objects_for_llm}
                    )

                    if "retailer_id" in entities:
                        state["selected_retailer_id"] = entities["retailer_id"]
                except Exception as e:
                    print(f"Error extracting retailer: {e}")

        if not state.get("selected_retailer_id"):
            state["response_message"] = "Please select a retailer."
            return state

        start_date = datetime.utcnow()
        end_date = start_date + timedelta(days=14)

        slots = await self.data_service.get_available_timeslots(
            state["selected_retailer_id"],
            state["selected_service_ids"],
            (start_date, end_date)
        )

        available_slots = [s for s in slots if s.available][:10]

        message = "Available appointment times:\n\n"
        from itertools import groupby
        slots_by_date = {}
        for slot in available_slots:
            date_key = slot.dateTime.strftime("%A, %B %d")
            if date_key not in slots_by_date:
                slots_by_date[date_key] = []
            slots_by_date[date_key].append(slot)

        for date_str, day_slots in list(slots_by_date.items())[:3]:
            message += f"**{date_str}:** "
            times = [s.dateTime.strftime("%I:%M %p") for s in day_slots]
            message += ", ".join(times) + "\n"

        state["response_message"] = message
        state["quick_replies"] = [
            {"text": slot.dateTime.strftime("%b %d, %I:%M %p"), "value": slot.dateTime.isoformat()}
            for slot in available_slots[:6]
        ]
        state["available_slots"] = [s.model_dump() for s in available_slots]
        state["current_step"] = ConversationStep.TIMESLOT_SELECTION.value

        return state

    async def _select_transportation_node(self, state: GraphState) -> GraphState:
        last_message = state["messages"][-1]["content"].strip()

        if not state.get("selected_datetime"):
            available_slots = state.get("available_slots", [])
            datetime_selected = None

            # Try to extract ISO datetime format (from button clicks)
            if "T" in last_message and ":" in last_message:
                try:
                    datetime.fromisoformat(last_message)
                    datetime_selected = last_message
                except:
                    pass

            # Try to match time mentions like "9:00 AM" or "morning slot"
            if not datetime_selected:
                msg_lower = last_message.lower()

                # Check for time patterns like "9:00 am", "9 am", "09:00"
                import re
                time_pattern = r'(\d{1,2}):?(\d{2})?\s*(am|pm)'
                time_match = re.search(time_pattern, msg_lower)

                if time_match:
                    # User mentioned a specific time, try to find matching slot
                    for slot in available_slots:
                        slot_dt = slot["dateTime"] if isinstance(slot, dict) else slot.dateTime
                        if isinstance(slot_dt, str):
                            slot_dt = datetime.fromisoformat(slot_dt)

                        slot_time = slot_dt.strftime("%I:%M %p").lower().lstrip('0')
                        mentioned_time = time_match.group(0)

                        # Match if time is in the message
                        if mentioned_time.replace(':', '').replace(' ', '') in slot_time.replace(':', '').replace(' ', ''):
                            datetime_selected = slot_dt.isoformat() if hasattr(slot_dt, 'isoformat') else slot["dateTime"]
                            break

            # Try LLM entity extraction as fallback
            if not datetime_selected:
                try:
                    entities = self.llm_service.extract_entities(
                        last_message,
                        {
                            "available_slots": available_slots[:10],
                            "context": "User is selecting appointment time"
                        }
                    )

                    if "datetime" in entities or "date" in entities or "time" in entities:
                        # LLM extracted a datetime, try to match with available slots
                        extracted_time = entities.get("datetime") or entities.get("time")
                        if extracted_time:
                            for slot in available_slots:
                                slot_dt = slot["dateTime"] if isinstance(slot, dict) else slot.dateTime
                                if isinstance(slot_dt, str) and extracted_time in slot_dt:
                                    datetime_selected = slot_dt
                                    break
                except Exception as e:
                    print(f"Error extracting datetime from LLM: {e}")

            if not datetime_selected:
                response = self.llm_service.generate_response(
                    last_message,
                    Intent.BOOK_SERVICE,
                    {
                        "current_step": "timeslot_selection",
                        "available_slots": available_slots[:10],
                        "question": "User is asking about appointment times"
                    },
                    state.get("messages", [])
                )

                state["response_message"] = response + "\n\nPlease select from the available times above."

                quick_replies = []
                for slot in available_slots[:6]:
                    dt = slot["dateTime"]
                    if isinstance(dt, str):
                        dt_obj = datetime.fromisoformat(dt)
                        dt_value = dt
                    else:
                        dt_obj = dt
                        dt_value = dt.isoformat()

                    quick_replies.append({
                        "text": dt_obj.strftime("%b %d, %I:%M %p"),
                        "value": dt_value
                    })

                state["quick_replies"] = quick_replies
                state["current_step"] = ConversationStep.TIMESLOT_SELECTION.value
                return state

            state["selected_datetime"] = datetime_selected

        message = (
            "What would you like to do during your service?\n\n"
            "🚗 **Loaner Vehicle** - Complimentary Volvo\n"
            "🚐 **Shuttle Service** - Drop-off and pick-up\n"
            "☕ **Wait at Dealer** - Comfortable lounge\n"
        )

        state["response_message"] = message
        state["quick_replies"] = [
            {"text": "Loaner Vehicle", "value": "loaner"},
            {"text": "Shuttle Service", "value": "shuttle"},
            {"text": "Wait at Dealer", "value": "wait"}
        ]
        state["current_step"] = ConversationStep.TRANSPORTATION_SELECTION.value

        return state

    async def _confirm_booking_node(self, state: GraphState) -> GraphState:
        last_message = state["messages"][-1]["content"]
        msg_lower = last_message.lower()

        # First, check if user is requesting additional services before confirming
        all_services = await self.data_service.get_services()
        from types import SimpleNamespace
        service_objects = [SimpleNamespace(id=svc.id, name=svc.name) for svc in all_services]

        new_services, wants_to_add = ServiceMapper.detect_additional_services(
            last_message,
            service_objects,
            state.get("selected_service_ids", [])
        )

        # If new services detected or user indicates wanting to add more, go back to service selection
        if new_services or (wants_to_add and ("service" in msg_lower or "check" in msg_lower or "need" in msg_lower)):
            # Add newly detected services
            for new_svc in new_services:
                if new_svc.id not in state["selected_service_ids"]:
                    state["selected_service_ids"].append(new_svc.id)

            # Inform user and go back to service selection
            if new_services:
                service_names = [svc.name for svc in new_services]
                state["response_message"] = (
                    f"I've added the following service(s) to your booking:\n"
                    f"{''.join('• ' + name + chr(10) for name in service_names)}\n"
                    "Let me show you the updated service selection."
                )
            else:
                state["response_message"] = "Let me help you add more services to your booking."

            # Go back to service selection step
            state["current_step"] = ConversationStep.SERVICE_SELECTION.value
            return await self._select_service_node(state)

        # Process transportation selection if provided
        if "loaner" in msg_lower:
            state["selected_transportation"] = "loaner"
        elif "shuttle" in msg_lower:
            state["selected_transportation"] = "shuttle"
        elif "wait" in msg_lower:
            state["selected_transportation"] = "wait"

        # Show confirmation
        vehicle = await self.data_service.get_vehicle_details(state["selected_vin"])
        services = [s for s in state.get("services", []) if s["id"] in state["selected_service_ids"]]
        retailer = next((r for r in state.get("retailers", []) if r["id"] == state["selected_retailer_id"]), None)

        total_price = sum(s["basePrice"] for s in services)
        total_duration = sum(s["estimatedDuration"] for s in services)
        selected_dt = datetime.fromisoformat(state["selected_datetime"])

        # Format duration
        if total_duration < 60:
            duration_str = f"{total_duration} minutes"
        else:
            hours = total_duration / 60
            if hours == int(hours):
                duration_str = f"{int(hours)} hour" if hours == 1 else f"{int(hours)} hours"
            else:
                duration_str = f"{hours:.1f} hours"

        # Calculate estimated completion time
        estimated_completion = selected_dt + timedelta(minutes=total_duration)

        message = (
            "Please confirm your booking:\n\n"
            f"**Vehicle:** {vehicle.year} {vehicle.model}\n"
            f"**Services:** {', '.join(s['name'] for s in services)}\n"
            f"**Total:** ${total_price:.2f}\n"
            f"**Estimated Duration:** {duration_str}\n\n"
            f"**Location:** {retailer['name'] if retailer else 'N/A'}\n"
            f"**Date & Time:** {selected_dt.strftime('%A, %B %d at %I:%M %p')}\n"
            f"**Est. Completion:** {estimated_completion.strftime('%I:%M %p')}\n"
            f"**Transportation:** {state['selected_transportation'].title()}\n\n"
            "Confirm this booking?"
        )

        state["response_message"] = message
        state["quick_replies"] = [
            {"text": "✓ Confirm", "value": "confirm"},
            {"text": "✗ Cancel", "value": "cancel"}
        ]
        state["current_step"] = ConversationStep.CONFIRMATION.value

        return state

    async def _create_booking_node(self, state: GraphState) -> GraphState:
        booking_input = BookingInput(
            userId=state["user_id"],
            vin=state["selected_vin"],
            retailerId=state["selected_retailer_id"],
            serviceIds=state["selected_service_ids"],
            dateTime=datetime.fromisoformat(state["selected_datetime"]),
            transportationOption=TransportationOption(state["selected_transportation"])
        )

        booking = await self.data_service.create_booking(booking_input)

        # Calculate total duration from services
        services = [s for s in state.get("services", []) if s["id"] in state["selected_service_ids"]]
        total_duration = sum(s["estimatedDuration"] for s in services)

        # Format duration
        if total_duration < 60:
            duration_str = f"{total_duration} minutes"
        else:
            hours = total_duration / 60
            if hours == int(hours):
                duration_str = f"{int(hours)} hour" if hours == 1 else f"{int(hours)} hours"
            else:
                duration_str = f"{hours:.1f} hours"

        # Calculate estimated completion time
        estimated_completion = booking.dateTime + timedelta(minutes=total_duration)

        message = (
            f"✅ **Booking Confirmed!**\n\n"
            f"**Confirmation Number:** {booking.confirmationNumber}\n"
            f"**Date:** {booking.dateTime.strftime('%A, %B %d, %Y at %I:%M %p')}\n"
            f"**Estimated Duration:** {duration_str}\n"
            f"**Expected Completion:** {estimated_completion.strftime('%I:%M %p')}\n\n"
            f"You'll receive a confirmation email shortly!"
        )

        state["response_message"] = message
        state["quick_replies"] = []
        state["current_step"] = ConversationStep.COMPLETED.value

        return state

    async def _view_bookings_node(self, state: GraphState) -> GraphState:
        bookings = await self.data_service.get_user_bookings(state["user_id"])

        if not bookings:
            message = "You don't have any upcoming bookings."
        else:
            message = "**Your Upcoming Bookings:**\n\n"
            for booking in bookings:
                message += f"**{booking.confirmationNumber}**\n"
                message += f"📅 {booking.dateTime.strftime('%B %d at %I:%M %p')}\n\n"

        state["response_message"] = message
        state["quick_replies"] = []

        return state

    async def _get_vehicle_info_node(self, state: GraphState) -> GraphState:
        vehicles = await self.data_service.get_connected_vehicles(state["user_id"])

        message = "**Your Vehicles:**\n\n"
        for vehicle in vehicles:
            message += f"**{vehicle.year} {vehicle.model}**\n"
            message += f"VIN: {vehicle.vin} • {vehicle.mileage:,} miles\n\n"

        state["response_message"] = message
        state["quick_replies"] = []

        return state

    async def _general_response_node(self, state: GraphState) -> GraphState:
        last_message = state["messages"][-1]["content"]

        response = self.llm_service.generate_response(
            last_message,
            Intent.GENERAL_QUESTION,
            state,
            state.get("messages", [])
        )

        state["response_message"] = response
        state["quick_replies"] = []

        return state

