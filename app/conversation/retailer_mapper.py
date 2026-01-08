"""Retailer selection mapping for natural language understanding."""

from typing import List, Optional, Any
import re


class RetailerMapper:
    POSITION_PATTERNS = {
        r'\b(first|1st|ist|frist|top|closest|nearest)\b': 0,
        r'\b(second|2nd)\b': 1,
        r'\b(third|3rd)\b': 2,
        r'\b(fourth|4th)\b': 3,
        r'\b(fifth|5th)\b': 4,
    }

    @classmethod
    def find_retailer_by_position(
        cls,
        user_message: str,
        retailers: List[Any]
    ) -> Optional[Any]:
        if not retailers:
            return None

        user_message_lower = user_message.lower()

        number_match = re.search(r'\b(\d+)\b', user_message)
        if number_match:
            try:
                position = int(number_match.group(1)) - 1
                if 0 <= position < len(retailers):
                    return retailers[position]
            except (ValueError, IndexError):
                pass

        for pattern, position in cls.POSITION_PATTERNS.items():
            if re.search(pattern, user_message_lower):
                if position < len(retailers):
                    return retailers[position]
                break

        return None

    @classmethod
    def find_retailer_by_name(
        cls,
        user_message: str,
        retailers: List[Any]
    ) -> Optional[Any]:
        user_message_lower = user_message.lower()

        for retailer in retailers:
            retailer_name = retailer.name if hasattr(retailer, 'name') else str(retailer.get('name', ''))
            if user_message_lower in retailer_name.lower():
                return retailer

        return None

    @classmethod
    def find_retailer(
        cls,
        user_message: str,
        retailers: List[Any]
    ) -> Optional[Any]:
        if not retailers:
            return None

        for retailer in retailers:
            retailer_id = retailer.id if hasattr(retailer, 'id') else retailer.get('id', '')
            if retailer_id and retailer_id in user_message:
                return retailer

        positional_match = cls.find_retailer_by_position(user_message, retailers)
        if positional_match:
            return positional_match

        name_match = cls.find_retailer_by_name(user_message, retailers)
        if name_match:
            return name_match

        return None
