"""
Abstract base class for data access.

"""

from abc import ABC, abstractmethod
from typing import List, Optional, Tuple
from datetime import datetime
from app.models.domain import (
    Vehicle,
    Service,
    Retailer,
    TimeSlot,
    Booking,
    BookingInput,
)


class DataService(ABC):
    """
    Abstract interface for all data operations.

    This ensures that conversation logic doesn't depend on
    whether we're using mock data or the real GraphQL API.
    """

    @abstractmethod
    async def get_connected_vehicles(self, user_id: str) -> List[Vehicle]:
        """
        Get all vehicles connected to a user account.

        Args:
            user_id: User identifier

        Returns:
            List of vehicles owned/connected to the user
        """
        pass

    @abstractmethod
    async def get_vehicle_details(self, vin: str) -> Optional[Vehicle]:
        """
        Get detailed information for a specific vehicle.

        Args:
            vin: Vehicle Identification Number

        Returns:
            Vehicle details or None if not found
        """
        pass

    @abstractmethod
    async def get_services(self) -> List[Service]:
        """
        Get all available services from the service catalog.

        Returns:
            List of all available services (all 9 primary Volvo services)
        """
        pass

    @abstractmethod
    async def get_recommended_services(self, vin: str) -> List[Service]:
        """
        Get recommended services for a specific vehicle based on mileage and service history.

        Args:
            vin: Vehicle Identification Number

        Returns:
            List of recommended services for this vehicle
        """
        pass

    @abstractmethod
    async def get_retailers(
        self,
        latitude: float,
        longitude: float,
        radius_miles: int = 25
    ) -> List[Retailer]:
        """
        Find nearby authorized Volvo retailers.

        Args:
            latitude: User's latitude
            longitude: User's longitude
            radius_miles: Search radius in miles (default: 25)

        Returns:
            List of retailers sorted by distance
        """
        pass

    @abstractmethod
    async def get_available_timeslots(
        self,
        retailer_id: str,
        service_ids: List[str],
        date_range: Tuple[datetime, datetime]
    ) -> List[TimeSlot]:
        """
        Get available appointment time slots for specific services at a retailer.

        Args:
            retailer_id: Retailer identifier
            service_ids: List of service IDs to book
            date_range: Tuple of (start_date, end_date) to search

        Returns:
            List of available time slots
        """
        pass

    @abstractmethod
    async def create_booking(self, booking_data: BookingInput) -> Booking:
        """
        Create a new service booking.

        Args:
            booking_data: Booking details

        Returns:
            Confirmed booking with confirmation number

        Raises:
            ValueError: If booking data is invalid
            Exception: If booking creation fails
        """
        pass

    @abstractmethod
    async def get_booking(self, booking_id: str) -> Optional[Booking]:
        """
        Get details of a specific booking.

        Args:
            booking_id: Booking identifier

        Returns:
            Booking details or None if not found
        """
        pass

    @abstractmethod
    async def get_user_bookings(
        self,
        user_id: str,
        include_past: bool = False
    ) -> List[Booking]:
        """
        Get all bookings for a user.

        Args:
            user_id: User identifier
            include_past: Include completed/cancelled bookings

        Returns:
            List of bookings
        """
        pass

    @abstractmethod
    async def cancel_booking(self, booking_id: str) -> bool:
        """
        Cancel an existing booking.

        Args:
            booking_id: Booking identifier

        Returns:
            True if cancelled successfully, False otherwise
        """
        pass
