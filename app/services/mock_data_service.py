"""
Mock implementation of DataService for development and testing.

"""

import uuid
from typing import List, Optional, Tuple
from datetime import datetime, timedelta
from app.services.data_service import DataService
from app.services.booking_store import BookingStore
from app.config import Settings
from app.models.domain import (
    Vehicle,
    Service,
    Retailer,
    TimeSlot,
    Booking,
    BookingInput,
    BookingStatus,
)


class MockDataService(DataService):
    """Mock implementation using hardcoded realistic data."""

    def __init__(self, settings: Settings):
        """Initialize mock data."""
        self._vehicles = self._create_mock_vehicles()
        self._services = self._create_mock_services()
        self._retailers = self._create_mock_retailers()
        self._booking_store = BookingStore(settings)

    def _create_mock_vehicles(self) -> List[Vehicle]:
        """Create mock vehicles."""
        return [
            Vehicle(
                vin="YV1ABC123",
                make="Volvo",
                model="XC90",
                year=2023,
                mileage=15234,
                lastServiceDate=datetime(2024, 6, 15, 10, 0),
                nextServiceDue=20000
            ),
            Vehicle(
                vin="YV1DEF789",
                make="Volvo",
                model="S60",
                year=2021,
                mileage=28567,
                lastServiceDate=datetime(2024, 3, 22, 14, 30),
                nextServiceDue=30000
            ),
        ]

    def _create_mock_services(self) -> List[Service]:
        """Create all 9 primary Volvo services."""
        return [
            Service(
                id="service_001",
                name="Factory Scheduled Maintenance",
                description="Comprehensive maintenance service per Volvo factory schedule. Includes oil change, filter replacement, fluid top-offs, and multi-point inspection.",
                estimatedDuration=120,
                basePrice=199.99,
                category="maintenance",
                isRecommended=True
            ),
            Service(
                id="service_002",
                name="Check Brake System",
                description="Complete brake system inspection including pads, rotors, calipers, and brake fluid condition.",
                estimatedDuration=60,
                basePrice=89.99,
                category="safety",
                isRecommended=False
            ),
            Service(
                id="service_003",
                name="Check Engine Light Diagnostics",
                description="Professional diagnostic scan to identify check engine light causes and recommend repairs.",
                estimatedDuration=90,
                basePrice=149.99,
                category="diagnostics",
                isRecommended=False
            ),
            Service(
                id="service_004",
                name="Four-wheel Alignment",
                description="Precision four-wheel alignment to ensure optimal handling, tire wear, and fuel efficiency.",
                estimatedDuration=75,
                basePrice=129.99,
                category="maintenance",
                isRecommended=False
            ),
            Service(
                id="service_005",
                name="Check Light Bulbs",
                description="Inspection and replacement of all exterior and interior light bulbs as needed.",
                estimatedDuration=30,
                basePrice=49.99,
                category="maintenance",
                isRecommended=False
            ),
            Service(
                id="service_006",
                name="Tire Pressure and Condition",
                description="Check and adjust tire pressure, inspect tread depth and overall tire condition.",
                estimatedDuration=20,
                basePrice=39.99,
                category="safety",
                isRecommended=True
            ),
            Service(
                id="service_007",
                name="Replace Front Wiper Blades",
                description="Replace front windshield wiper blades with genuine Volvo parts.",
                estimatedDuration=15,
                basePrice=59.99,
                category="maintenance",
                isRecommended=False
            ),
            Service(
                id="service_008",
                name="Seasonal Tire Changeover",
                description="Swap between winter and summer tires, including balance and pressure check.",
                estimatedDuration=45,
                basePrice=99.99,
                category="seasonal",
                isRecommended=False
            ),
            Service(
                id="service_009",
                name="Tell Us More",
                description="Describe your specific service needs or concerns. Our service advisor will contact you to discuss.",
                estimatedDuration=0,
                basePrice=0.0,
                category="custom",
                isRecommended=False
            ),
        ]

    def _create_mock_retailers(self) -> List[Retailer]:
        """Create mock retailers in the NY area."""
        return [
            Retailer(
                id="retailer_001",
                name="Volvo Cars Manhattan",
                address="555 W 57th St",
                city="New York",
                state="NY",
                zipCode="10019",
                phone="212-555-0100",
                distance=2.3,
                latitude=40.7675,
                longitude=-73.9877,
                nextAvailable=datetime.utcnow() + timedelta(days=1, hours=9),
                rating=4.7
            ),
            Retailer(
                id="retailer_002",
                name="Volvo Cars Ramsey",
                address="1234 Route 17 North",
                city="Ramsey",
                state="NJ",
                zipCode="07446",
                phone="201-555-0200",
                distance=8.7,
                latitude=41.0576,
                longitude=-74.1410,
                nextAvailable=datetime.utcnow() + timedelta(hours=5),
                rating=4.5
            ),
            Retailer(
                id="retailer_003",
                name="Volvo Cars Paramus",
                address="789 Route 4 East",
                city="Paramus",
                state="NJ",
                zipCode="07652",
                phone="201-555-0300",
                distance=12.1,
                latitude=40.9176,
                longitude=-74.0710,
                nextAvailable=datetime.utcnow() + timedelta(days=2),
                rating=4.8
            ),
        ]

    async def get_connected_vehicles(self, user_id: str) -> List[Vehicle]:
        """Get mock vehicles for any user."""
        return self._vehicles

    async def get_vehicle_details(self, vin: str) -> Optional[Vehicle]:
        """Get specific vehicle by VIN."""
        for vehicle in self._vehicles:
            if vehicle.vin == vin:
                return vehicle
        return None

    async def get_services(self) -> List[Service]:
        """Get all 9 available services."""
        return self._services

    async def get_recommended_services(self, vin: str) -> List[Service]:
        """Get recommended services based on vehicle."""
        vehicle = await self.get_vehicle_details(vin)
        if not vehicle:
            return []

        # Simple logic: recommend maintenance if near service interval
        recommended = []
        for service in self._services:
            if service.isRecommended:
                recommended.append(service)

        # If high mileage, recommend brake check
        if vehicle.mileage > 25000:
            brake_service = next((s for s in self._services if s.id == "service_002"), None)
            if brake_service and brake_service not in recommended:
                recommended.append(brake_service)

        return recommended

    async def get_retailers(
        self,
        latitude: float,
        longitude: float,
        radius_miles: int = 25
    ) -> List[Retailer]:
        """Get nearby retailers (returns all mock retailers)."""
        # In real implementation, this would filter by distance
        return sorted(self._retailers, key=lambda r: r.distance)

    async def get_available_timeslots(
        self,
        retailer_id: str,
        service_ids: List[str],
        date_range: Tuple[datetime, datetime]
    ) -> List[TimeSlot]:
        """Generate mock available time slots."""
        slots = []
        start_date, end_date = date_range

        # Generate slots for next 14 days
        current_date = start_date.replace(hour=9, minute=0, second=0, microsecond=0)

        advisors = ["John Smith", "Sarah Johnson", "Mike Chen", "Emily Davis"]

        while current_date <= end_date:
            # Skip Sundays
            if current_date.weekday() != 6:
                # Morning slots: 9am, 11am
                for hour in [9, 11]:
                    slot_time = current_date.replace(hour=hour)
                    if slot_time > datetime.utcnow():
                        slots.append(TimeSlot(
                            dateTime=slot_time,
                            available=True,
                            advisorName=advisors[hour % len(advisors)],
                            estimatedCompletion=slot_time + timedelta(hours=2)
                        ))

                # Afternoon slots: 2pm, 4pm
                for hour in [14, 16]:
                    slot_time = current_date.replace(hour=hour)
                    if slot_time > datetime.utcnow():
                        # Make some slots unavailable
                        available = (hour + current_date.day) % 3 != 0
                        slots.append(TimeSlot(
                            dateTime=slot_time,
                            available=available,
                            advisorName=advisors[hour % len(advisors)] if available else None,
                            estimatedCompletion=slot_time + timedelta(hours=2) if available else None
                        ))

            current_date += timedelta(days=1)

        return slots[:20]  # Return first 20 slots

    async def create_booking(self, booking_data: BookingInput) -> Booking:
        """Create a mock booking and persist to Redis."""
        booking_id = f"booking_{uuid.uuid4().hex[:8]}"
        confirmation_number = f"VVC-{datetime.utcnow().year}-{uuid.uuid4().hex[:5].upper()}"

        # Get related data
        vehicle = await self.get_vehicle_details(booking_data.vin)
        retailer = next((r for r in self._retailers if r.id == booking_data.retailerId), None)
        services = [s for s in self._services if s.id in booking_data.serviceIds]

        # Calculate estimated completion
        total_duration = sum(s.estimatedDuration for s in services)
        estimated_completion = booking_data.dateTime + timedelta(minutes=total_duration)

        booking = Booking(
            id=booking_id,
            userId=booking_data.userId,
            vin=booking_data.vin,
            vehicle=vehicle,
            retailerId=booking_data.retailerId,
            retailer=retailer,
            serviceIds=booking_data.serviceIds,
            services=services,
            dateTime=booking_data.dateTime,
            estimatedCompletion=estimated_completion,
            status=BookingStatus.CONFIRMED,
            transportationOption=booking_data.transportationOption,
            confirmationNumber=confirmation_number,
            notes=booking_data.notes,
            createdAt=datetime.utcnow(),
            updatedAt=datetime.utcnow()
        )

        # Persist to Redis
        await self._booking_store.save_booking(booking)
        return booking

    async def get_booking(self, booking_id: str) -> Optional[Booking]:
        """Get booking by ID from Redis."""
        return await self._booking_store.get_booking(booking_id)

    async def get_user_bookings(
        self,
        user_id: str,
        include_past: bool = False
    ) -> List[Booking]:
        """Get all bookings for a user from Redis."""
        return await self._booking_store.get_user_bookings(user_id, include_past)

    async def cancel_booking(self, booking_id: str) -> bool:
        """Cancel a booking in Redis."""
        return await self._booking_store.cancel_booking(booking_id)
