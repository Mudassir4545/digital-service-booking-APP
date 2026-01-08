"""Service name mapping for natural language understanding."""

from typing import List, Optional
from app.models.domain import Service


class ServiceMapper:
    SERVICE_ALIASES = {
        # Factory Scheduled Maintenance
        "oil change": ["factory scheduled maintenance"],
        "change oil": ["factory scheduled maintenance"],
        "scheduled service": ["factory scheduled maintenance"],
        "scheduled maintenance": ["factory scheduled maintenance"],
        "routine maintenance": ["factory scheduled maintenance"],
        "regular maintenance": ["factory scheduled maintenance"],
        "factory maintenance": ["factory scheduled maintenance"],
        "regular service": ["factory scheduled maintenance"],

        # Check Brake System
        "brake": ["check brake system", "brakes"],
        "brakes": ["check brake system"],
        "break": ["check brake system"],
        "breaks": ["check brake system"],
        "brake system": ["check brake system"],
        "break system": ["check brake system"],
        "brake check": ["check brake system"],
        "brake inspection": ["check brake system"],
        "braking system": ["check brake system"],
        "brake problem": ["check brake system"],
        "brake issue": ["check brake system"],
        "brakes squeaking": ["check brake system"],
        "brake noise": ["check brake system"],

        # Check Engine Light Diagnostics
        "check engine": ["check engine light diagnostics"],
        "check engine light": ["check engine light diagnostics"],
        "engine light": ["check engine light diagnostics"],
        "engine warning": ["check engine light diagnostics"],
        "engine warning light": ["check engine light diagnostics"],
        "cel": ["check engine light diagnostics"],
        "engine light on": ["check engine light diagnostics"],
        "engine light issue": ["check engine light diagnostics"],
        "issue with engine": ["check engine light diagnostics"],
        "problem with engine": ["check engine light diagnostics"],
        "engine problem": ["check engine light diagnostics"],
        "engine issue": ["check engine light diagnostics"],

        # Four-wheel Alignment
        "alignment": ["four-wheel alignment", "wheel alignment"],
        "wheel alignment": ["four-wheel alignment"],
        "4 wheel alignment": ["four-wheel alignment"],
        "four wheel alignment": ["four-wheel alignment"],
        "car pulling": ["four-wheel alignment"],
        "steering issue": ["four-wheel alignment"],

        # Check Light Bulbs
        "lights": ["check light bulbs", "light bulbs"],
        "light bulbs": ["check light bulbs"],
        "bulbs": ["check light bulbs"],
        "light": ["check light bulbs"],
        "headlight": ["check light bulbs"],
        "headlights": ["check light bulbs"],
        "tail light": ["check light bulbs"],
        "tail lights": ["check light bulbs"],
        "brake light": ["check light bulbs"],
        "brake lights": ["check light bulbs"],
        "turn signal": ["check light bulbs"],
        "blinker": ["check light bulbs"],
        "light not working": ["check light bulbs"],
        "light out": ["check light bulbs"],
        "bulb replacement": ["check light bulbs"],
        "check my light": ["check light bulbs"],
        "check light": ["check light bulbs"],

        # Tire Pressure and Condition
        "tire": ["tire pressure and condition", "seasonal tire changeover"],
        "tires": ["tire pressure and condition", "seasonal tire changeover"],
        "tire pressure": ["tire pressure and condition"],
        "tire check": ["tire pressure and condition"],
        "tire inspection": ["tire pressure and condition"],
        "tpms": ["tire pressure and condition"],
        "low tire pressure": ["tire pressure and condition"],

        # Replace Front Wiper Blades
        "wipers": ["replace front wiper blades", "wiper blades"],
        "wiper blades": ["replace front wiper blades"],
        "wiper": ["replace front wiper blades"],
        "windshield wipers": ["replace front wiper blades"],
        "wiper replacement": ["replace front wiper blades"],
        "wipers not working": ["replace front wiper blades"],

        # Seasonal Tire Changeover
        "tire change": ["seasonal tire changeover"],
        "winter tires": ["seasonal tire changeover"],
        "summer tires": ["seasonal tire changeover"],
        "snow tires": ["seasonal tire changeover"],
        "tire swap": ["seasonal tire changeover"],
        "seasonal tires": ["seasonal tire changeover"],
    }

    @classmethod
    def find_matching_services(
        cls,
        user_message: str,
        available_services: List[Service]
    ) -> List[Service]:
        user_message_lower = user_message.lower()
        matched_services = []

        for service in available_services:
            if (service.id in user_message or
                service.name.lower() in user_message_lower):
                matched_services.append(service)

        if not matched_services:
            for keyword, aliases in cls.SERVICE_ALIASES.items():
                if keyword in user_message_lower:
                    for service in available_services:
                        service_name_lower = service.name.lower()
                        for alias in aliases:
                            if alias in service_name_lower:
                                if service not in matched_services:
                                    matched_services.append(service)
                                break

        return matched_services

    @classmethod
    def get_service_suggestion(cls, user_message: str) -> Optional[str]:
        user_message_lower = user_message.lower()

        for keyword, aliases in cls.SERVICE_ALIASES.items():
            if keyword in user_message_lower:
                return aliases[0] if aliases else None

        return None

    @classmethod
    def detect_additional_services(
        cls,
        user_message: str,
        available_services: List[Service],
        already_selected_ids: List[str]
    ) -> tuple[List[Service], bool]:
        """
        Detect if user is requesting additional services.

        Returns:
            tuple: (List of newly detected services, Whether user wants to add more)
        """
        user_message_lower = user_message.lower()

        # Check if user is indicating they want to add more services
        add_indicators = [
            "also need", "also want", "and also", "i also",
            "need to", "want to", "can you", "could you",
            "before confirm", "before booking", "one more",
            "add", "include", "plus"
        ]

        wants_to_add = any(indicator in user_message_lower for indicator in add_indicators)

        # Find matching services
        matched_services = cls.find_matching_services(user_message, available_services)

        # Filter out already selected services
        new_services = [
            svc for svc in matched_services
            if svc.id not in already_selected_ids
        ]

        return new_services, wants_to_add
