"""
Conversation Manager - Orchestrates the booking flow.

This manages the conversation state machine:
1. Initial -> Vehicle Selection
2. Vehicle Selection -> Service Selection
3. Service Selection -> Retailer Selection
4. Retailer Selection -> Timeslot Selection
5. Timeslot Selection -> Transportation Selection
6. Transportation Selection -> Confirmation
7. Confirmation -> Completed
"""

from typing import Dict, Any, List
from datetime import datetime, timedelta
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
from app.conversation.state import StateStore
from app.conversation import mock_llm
from app.conversation.service_mapper import ServiceMapper
from app.conversation.retailer_mapper import RetailerMapper


class ConversationManager:
    """Manages conversation flow and state transitions."""

    def __init__(self, data_service: DataService, state_store: StateStore):
        """
        Initialize conversation manager.

        Args:
            data_service: Data service (mock or real)
            state_store: State storage
        """
        self.data_service = data_service
        self.state_store = state_store

    async def process_message(self, request: MessageRequest) -> MessageResponse:
        """
        Process user message and generate response.

        Args:
            request: User message request

        Returns:
            Bot response
        """
        # Get or create conversation state
        state = await self.state_store.get_or_create_conversation(
            request.conversationId,
            request.userId
        )

        # Add user message to history
        state.add_message("user", request.message)

        # Recognize intent if not already set
        if state.intent is None:
            state.intent = mock_llm.recognize_intent(request.message)

        # Route to appropriate handler based on intent and step
        if state.intent == Intent.GREETING:
            response = await self._handle_greeting(state, request)
        elif state.intent == Intent.BOOK_SERVICE:
            response = await self._handle_booking_flow(state, request)
        elif state.intent == Intent.VIEW_BOOKINGS:
            response = await self._handle_view_bookings(state, request)
        elif state.intent == Intent.CANCEL_BOOKING:
            response = await self._handle_cancel_booking(state, request)
        elif state.intent == Intent.GET_VEHICLE_INFO:
            response = await self._handle_vehicle_info(state, request)
        else:
            response = await self._handle_general(state, request)

        # Add bot message to history
        state.add_message("assistant", response.message)

        # Save state
        await self.state_store.save_conversation(state)

        return response

    async def _handle_greeting(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Handle greeting intent."""
        message = (
            "Hello! I'm your Volvo service assistant.\n\n"
            "I can help you:\n"
            "- Schedule service appointments\n"
            "- Find nearby Volvo retailers\n"
            "- View or cancel existing bookings\n"
            "- Answer questions about your vehicle\n\n"
            "What would you like to do today?"
        )

        quick_replies = [
            QuickReply(text="Schedule Service", value="I need to schedule service"),
            QuickReply(text="View My Bookings", value="Show my bookings"),
            QuickReply(text="Find Dealers", value="Find nearby dealers"),
        ]

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            quickReplies=quick_replies,
            intent=state.intent,
            currentStep=state.currentStep
        )

    async def _handle_booking_flow(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Handle the multi-step booking flow."""
        # Route to appropriate step handler
        if state.currentStep == ConversationStep.INITIAL:
            return await self._step_select_vehicle(state, request)
        elif state.currentStep == ConversationStep.VEHICLE_SELECTION:
            return await self._step_select_service(state, request)
        elif state.currentStep == ConversationStep.SERVICE_SELECTION:
            return await self._step_select_retailer(state, request)
        elif state.currentStep == ConversationStep.RETAILER_SELECTION:
            return await self._step_select_timeslot(state, request)
        elif state.currentStep == ConversationStep.TIMESLOT_SELECTION:
            return await self._step_select_transportation(state, request)
        elif state.currentStep == ConversationStep.TRANSPORTATION_SELECTION:
            return await self._step_confirm_booking(state, request)
        elif state.currentStep == ConversationStep.CONFIRMATION:
            return await self._step_create_booking(state, request)
        else:
            return await self._step_select_vehicle(state, request)

    async def _step_select_vehicle(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Step 1: Select vehicle."""
        vehicles = await self.data_service.get_connected_vehicles(request.userId)

        if not vehicles:
            return MessageResponse(
                conversationId=state.conversationId,
                message="I couldn't find any vehicles connected to your account. Please contact Volvo support.",
                intent=state.intent,
                currentStep=state.currentStep
            )

        if len(vehicles) == 1:
            # Auto-select if only one vehicle
            state.selectedVin = vehicles[0].vin
            state.currentStep = ConversationStep.VEHICLE_SELECTION
            # Move to next step
            return await self._step_select_service(state, request)

        # Multiple vehicles - let user choose
        message = "Which vehicle needs service?"

        quick_replies = [
            QuickReply(
                text=f"{v.year} {v.model}",
                value=v.vin
            ) for v in vehicles
        ]

        state.currentStep = ConversationStep.VEHICLE_SELECTION

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            quickReplies=quick_replies,
            intent=state.intent,
            currentStep=state.currentStep,
            data={"vehicles": [v.model_dump() for v in vehicles]}
        )

    async def _step_select_service(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Step 2: Select service(s)."""
        # Extract VIN from message if not already set
        if not state.selectedVin:
            vehicles = await self.data_service.get_connected_vehicles(request.userId)
            # Check if message contains a VIN
            for vehicle in vehicles:
                if vehicle.vin in request.message:
                    state.selectedVin = vehicle.vin
                    break

        if not state.selectedVin:
            return MessageResponse(
                conversationId=state.conversationId,
                message="Please select a vehicle first.",
                intent=state.intent,
                currentStep=ConversationStep.INITIAL
            )

        # Get vehicle details
        vehicle = await self.data_service.get_vehicle_details(state.selectedVin)

        # Get recommended services
        recommended = await self.data_service.get_recommended_services(state.selectedVin)
        all_services = await self.data_service.get_services()

        message = f"Great! For your {vehicle.year} {vehicle.model}:\n\n"

        if recommended:
            message += "**Recommended Services:**\n"
            for svc in recommended[:3]:  # Show top 3
                message += f"- {svc.name} (${svc.basePrice}, ~{svc.estimatedDuration}min)\n"
            message += "\n**Other Services:**\n"
            other_services = [s for s in all_services if s not in recommended]
            for svc in other_services[:6]:
                message += f"- {svc.name}\n"
        else:
            message += "**Available Services:**\n"
            for svc in all_services[:9]:
                message += f"- {svc.name} (${svc.basePrice})\n"

        message += "\nWhich service(s) do you need?"

        # Create quick replies for common services
        quick_replies = []
        for svc in (recommended[:3] if recommended else all_services[:3]):
            quick_replies.append(QuickReply(
                text=svc.name,
                value=svc.id
            ))

        state.currentStep = ConversationStep.SERVICE_SELECTION

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            quickReplies=quick_replies,
            intent=state.intent,
            currentStep=state.currentStep,
            data={
                "recommended_services": [s.model_dump() for s in recommended],
                "all_services": [s.model_dump() for s in all_services]
            }
        )

    async def _step_select_retailer(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Step 3: Select retailer."""
        # Extract service IDs from message using natural language mapping
        if not state.selectedServiceIds:
            all_services = await self.data_service.get_services()

            # Use ServiceMapper to find matching services
            matched_services = ServiceMapper.find_matching_services(
                request.message,
                all_services
            )

            # Add matched services to selection
            for service in matched_services:
                if service.id not in state.selectedServiceIds:
                    state.selectedServiceIds.append(service.id)

        if not state.selectedServiceIds:
            return MessageResponse(
                conversationId=state.conversationId,
                message="Please select at least one service.",
                intent=state.intent,
                currentStep=ConversationStep.SERVICE_SELECTION
            )

        # Get nearby retailers (using mock location: NYC)
        retailers = await self.data_service.get_retailers(40.7128, -74.0060, radius_miles=25)

        message = "Here are the nearest Volvo retailers:\n\n"
        for retailer in retailers:
            next_available = retailer.nextAvailable.strftime("%b %d, %I:%M %p") if retailer.nextAvailable else "Call for availability"
            message += (
                f"**{retailer.name}** ({retailer.rating}/5)\n"
                f"Distance: {retailer.distance} miles away\n"
                f"Next available: {next_available}\n"
                f"Phone: {retailer.phone}\n\n"
            )

        message += "Which location works best for you?"

        quick_replies = [
            QuickReply(
                text=f"{r.name} ({r.distance}mi)",
                value=r.id
            ) for r in retailers
        ]

        state.currentStep = ConversationStep.RETAILER_SELECTION

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            quickReplies=quick_replies,
            intent=state.intent,
            currentStep=state.currentStep,
            data={"retailers": [r.model_dump() for r in retailers]}
        )

    async def _step_select_timeslot(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Step 4: Select time slot."""
        # Extract retailer ID using natural language
        if not state.selectedRetailerId:
            # Get retailers to match against
            retailers = await self.data_service.get_retailers(40.7128, -74.0060, radius_miles=25)

            # Use RetailerMapper to find match
            matched_retailer = RetailerMapper.find_retailer(request.message, retailers)
            if matched_retailer:
                state.selectedRetailerId = matched_retailer.id

        if not state.selectedRetailerId:
            return MessageResponse(
                conversationId=state.conversationId,
                message="Please select a retailer first.",
                intent=state.intent,
                currentStep=ConversationStep.RETAILER_SELECTION
            )

        # Get available time slots (next 14 days)
        start_date = datetime.utcnow()
        end_date = start_date + timedelta(days=14)

        slots = await self.data_service.get_available_timeslots(
            state.selectedRetailerId,
            state.selectedServiceIds,
            (start_date, end_date)
        )

        available_slots = [s for s in slots if s.available][:10]  # Show first 10

        message = "Available appointment times:\n\n"

        # Group by date
        slots_by_date: Dict[str, list] = {}
        for slot in available_slots:
            date_key = slot.dateTime.strftime("%A, %B %d")
            if date_key not in slots_by_date:
                slots_by_date[date_key] = []
            slots_by_date[date_key].append(slot)

        for date_str, day_slots in list(slots_by_date.items())[:3]:  # Show 3 days
            message += f"**{date_str}:**\n"
            times = [s.dateTime.strftime("%I:%M %p") for s in day_slots]
            message += ", ".join(times) + "\n\n"

        message += "When would you like to come in?"

        quick_replies = [
            QuickReply(
                text=slot.dateTime.strftime("%b %d, %I:%M %p"),
                value=slot.dateTime.isoformat()
            ) for slot in available_slots[:6]
        ]

        state.currentStep = ConversationStep.TIMESLOT_SELECTION

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            quickReplies=quick_replies,
            intent=state.intent,
            currentStep=state.currentStep,
            data={"available_slots": [s.model_dump() for s in available_slots]}
        )

    async def _step_select_transportation(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Step 5: Select transportation option."""
        # Extract datetime
        if not state.selectedDateTime:
            try:
                # Try to parse ISO format
                state.selectedDateTime = datetime.fromisoformat(request.message.strip())
            except ValueError:
                pass

        if not state.selectedDateTime:
            return MessageResponse(
                conversationId=state.conversationId,
                message="Please select an appointment time.",
                intent=state.intent,
                currentStep=ConversationStep.TIMESLOT_SELECTION
            )

        message = (
            "What would you like to do during your service?\n\n"
            "- Loaner Vehicle: Complimentary Volvo to use\n"
            "- Shuttle Service: Drop-off and pick-up\n"
            "- Wait at Dealer: Comfortable lounge with WiFi\n"
        )

        quick_replies = [
            QuickReply(text="Loaner Vehicle", value="loaner"),
            QuickReply(text="Shuttle Service", value="shuttle"),
            QuickReply(text="Wait at Dealer", value="wait"),
        ]

        state.currentStep = ConversationStep.TRANSPORTATION_SELECTION

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            quickReplies=quick_replies,
            intent=state.intent,
            currentStep=state.currentStep
        )

    async def _step_confirm_booking(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Step 6: Show confirmation and ask for final approval."""
        # Extract transportation choice
        if not state.selectedTransportation:
            msg_lower = request.message.lower()
            if "loaner" in msg_lower:
                state.selectedTransportation = "loaner"
            elif "shuttle" in msg_lower:
                state.selectedTransportation = "shuttle"
            elif "wait" in msg_lower:
                state.selectedTransportation = "wait"

        if not state.selectedTransportation:
            return MessageResponse(
                conversationId=state.conversationId,
                message="Please select a transportation option.",
                intent=state.intent,
                currentStep=ConversationStep.TRANSPORTATION_SELECTION
            )

        # Get all the details for confirmation
        vehicle = await self.data_service.get_vehicle_details(state.selectedVin)
        all_services = await self.data_service.get_services()
        selected_services = [s for s in all_services if s.id in state.selectedServiceIds]
        retailers = await self.data_service.get_retailers(40.7128, -74.0060)
        retailer = next((r for r in retailers if r.id == state.selectedRetailerId), None)

        total_price = sum(s.basePrice for s in selected_services)
        total_duration = sum(s.estimatedDuration for s in selected_services)

        message = (
            "Please confirm your booking:\n\n"
            f"**Vehicle:** {vehicle.year} {vehicle.model}\n"
            f"**VIN:** {vehicle.vin}\n\n"
            f"**Services:**\n"
        )
        for svc in selected_services:
            message += f"- {svc.name} (${svc.basePrice})\n"

        message += (
            f"\n**Total:** ${total_price:.2f}\n"
            f"**Estimated Time:** {total_duration} minutes\n\n"
            f"**Location:** {retailer.name}\n"
            f"**Address:** {retailer.address}, {retailer.city}, {retailer.state}\n\n"
            f"**Date & Time:** {state.selectedDateTime.strftime('%A, %B %d at %I:%M %p')}\n"
            f"**Transportation:** {state.selectedTransportation.title()}\n\n"
            "Confirm this booking?"
        )

        quick_replies = [
            QuickReply(text="Confirm Booking", value="confirm"),
            QuickReply(text="Cancel", value="cancel"),
        ]

        state.currentStep = ConversationStep.CONFIRMATION

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            quickReplies=quick_replies,
            intent=state.intent,
            currentStep=state.currentStep
        )

    async def _step_create_booking(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Step 7: Create the booking."""
        msg_lower = request.message.lower()

        if "cancel" in msg_lower or "no" in msg_lower:
            state.reset()
            return MessageResponse(
                conversationId=state.conversationId,
                message="Booking cancelled. Is there anything else I can help you with?",
                intent=None,
                currentStep=ConversationStep.INITIAL
            )

        if "confirm" not in msg_lower and "yes" not in msg_lower:
            return MessageResponse(
                conversationId=state.conversationId,
                message="Please confirm or cancel the booking.",
                intent=state.intent,
                currentStep=ConversationStep.CONFIRMATION
            )

        # Create the booking
        booking_input = BookingInput(
            userId=state.userId,
            vin=state.selectedVin,
            retailerId=state.selectedRetailerId,
            serviceIds=state.selectedServiceIds,
            dateTime=state.selectedDateTime,
            transportationOption=TransportationOption(state.selectedTransportation)
        )

        booking = await self.data_service.create_booking(booking_input)

        message = (
            "**Booking Confirmed!**\n\n"
            f"**Confirmation Number:** {booking.confirmationNumber}\n"
            f"**Date:** {booking.dateTime.strftime('%A, %B %d, %Y at %I:%M %p')}\n"
            f"**Location:** {booking.retailer.name if booking.retailer else 'N/A'}\n\n"
            "You'll receive a confirmation email shortly.\n"
            f"See you on {booking.dateTime.strftime('%B %d')}!"
        )

        state.currentStep = ConversationStep.COMPLETED
        state.reset()  # Reset for next conversation

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            intent=state.intent,
            currentStep=ConversationStep.COMPLETED,
            data={"booking": booking.model_dump()}
        )

    async def _handle_view_bookings(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Handle view bookings intent."""
        bookings = await self.data_service.get_user_bookings(request.userId)

        if not bookings:
            message = "You don't have any upcoming bookings."
        else:
            message = "**Your Upcoming Bookings:**\n\n"
            for booking in bookings:
                message += (
                    f"**{booking.confirmationNumber}**\n"
                    f"- {booking.dateTime.strftime('%B %d, %Y at %I:%M %p')}\n"
                    f"- {booking.vehicle.year if booking.vehicle else ''} {booking.vehicle.model if booking.vehicle else ''}\n"
                    f"- {booking.retailer.name if booking.retailer else 'N/A'}\n"
                    f"Status: {booking.status.value}\n\n"
                )

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            intent=state.intent,
            currentStep=state.currentStep
        )

    async def _handle_cancel_booking(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Handle cancel booking intent."""
        message = "To cancel a booking, please provide your confirmation number."

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            intent=state.intent,
            currentStep=state.currentStep
        )

    async def _handle_vehicle_info(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Handle get vehicle info intent."""
        vehicles = await self.data_service.get_connected_vehicles(request.userId)

        if not vehicles:
            message = "No vehicles found in your account."
        else:
            message = "**Your Vehicles:**\n\n"
            for vehicle in vehicles:
                last_service = vehicle.lastServiceDate.strftime("%B %d, %Y") if vehicle.lastServiceDate else "Never"
                message += (
                    f"**{vehicle.year} {vehicle.model}**\n"
                    f"VIN: {vehicle.vin}\n"
                    f"Mileage: {vehicle.mileage:,} miles\n"
                    f"Last Service: {last_service}\n\n"
                )

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            intent=state.intent,
            currentStep=state.currentStep
        )

    async def _handle_general(
        self,
        state: ConversationState,
        request: MessageRequest
    ) -> MessageResponse:
        """Handle general/unknown intents."""
        message = (
            "I'm your Volvo service assistant. I can help you:\n"
            "- Schedule service appointments\n"
            "- Find nearby retailers\n"
            "- View or manage bookings\n"
            "- Get vehicle information\n\n"
            "What would you like to do?"
        )

        return MessageResponse(
            conversationId=state.conversationId,
            message=message,
            intent=state.intent,
            currentStep=state.currentStep
        )
