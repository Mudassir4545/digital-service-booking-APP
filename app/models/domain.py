"""Domain models - Shared across both mock and real API implementations."""

from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from enum import Enum


class Vehicle(BaseModel):
    """Vehicle information from Volvo Connected Vehicles."""
    vin: str = Field(..., description="Vehicle Identification Number")
    make: str = Field(default="Volvo", description="Vehicle manufacturer")
    model: str = Field(..., description="Vehicle model (e.g., XC90, S60)")
    year: int = Field(..., description="Model year")
    mileage: int = Field(..., description="Current mileage in miles")
    lastServiceDate: Optional[datetime] = Field(None, description="Date of last service")
    nextServiceDue: Optional[int] = Field(None, description="Mileage when next service is due")

    class Config:
        json_schema_extra = {
            "example": {
                "vin": "YV1ABC123",
                "make": "Volvo",
                "model": "XC90",
                "year": 2023,
                "mileage": 15234,
                "lastServiceDate": "2024-06-15T10:00:00Z",
                "nextServiceDue": 20000
            }
        }


class Service(BaseModel):
    """Service offering from Volvo service catalog."""
    id: str = Field(..., description="Unique service identifier")
    name: str = Field(..., description="Service display name")
    description: str = Field(..., description="Detailed service description")
    estimatedDuration: int = Field(..., description="Estimated duration in minutes")
    basePrice: float = Field(..., description="Base price in USD")
    category: str = Field(default="maintenance", description="Service category")
    isRecommended: bool = Field(default=False, description="Recommended for current vehicle")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "service_001",
                "name": "Factory Scheduled Maintenance",
                "description": "Comprehensive maintenance per factory schedule",
                "estimatedDuration": 120,
                "basePrice": 199.99,
                "category": "maintenance",
                "isRecommended": True
            }
        }


class Retailer(BaseModel):
    """Volvo authorized retailer/dealer information."""
    id: str = Field(..., description="Unique retailer identifier")
    name: str = Field(..., description="Retailer business name")
    address: str = Field(..., description="Full street address")
    city: str = Field(..., description="City")
    state: str = Field(..., description="State code")
    zipCode: str = Field(..., description="ZIP code")
    phone: str = Field(..., description="Contact phone number")
    distance: float = Field(..., description="Distance from user in miles")
    latitude: float = Field(..., description="Latitude coordinate")
    longitude: float = Field(..., description="Longitude coordinate")
    nextAvailable: Optional[datetime] = Field(None, description="Next available appointment time")
    rating: Optional[float] = Field(None, description="Customer rating (1-5)")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "retailer_001",
                "name": "Volvo Cars Manhattan",
                "address": "555 W 57th St",
                "city": "New York",
                "state": "NY",
                "zipCode": "10019",
                "phone": "212-555-0100",
                "distance": 2.3,
                "latitude": 40.7675,
                "longitude": -73.9877,
                "nextAvailable": "2025-01-01T09:00:00Z",
                "rating": 4.7
            }
        }


class TimeSlot(BaseModel):
    """Available appointment time slot."""
    dateTime: datetime = Field(..., description="Appointment date and time")
    available: bool = Field(..., description="Whether slot is available")
    advisorName: Optional[str] = Field(None, description="Service advisor name")
    estimatedCompletion: Optional[datetime] = Field(None, description="Estimated completion time")

    class Config:
        json_schema_extra = {
            "example": {
                "dateTime": "2025-01-01T09:00:00Z",
                "available": True,
                "advisorName": "John Smith",
                "estimatedCompletion": "2025-01-01T11:00:00Z"
            }
        }


class TransportationOption(str, Enum):
    """Transportation options during service."""
    LOANER = "loaner"
    SHUTTLE = "shuttle"
    WAIT = "wait"
    NONE = "none"


class BookingStatus(str, Enum):
    """Booking status states."""
    PENDING = "pending"
    CONFIRMED = "confirmed"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class BookingInput(BaseModel):
    """Input data for creating a new booking."""
    userId: str = Field(..., description="User ID making the booking")
    vin: str = Field(..., description="Vehicle VIN")
    retailerId: str = Field(..., description="Selected retailer ID")
    serviceIds: List[str] = Field(..., description="List of service IDs to book")
    dateTime: datetime = Field(..., description="Requested appointment date/time")
    transportationOption: TransportationOption = Field(..., description="Transportation preference")
    notes: Optional[str] = Field(None, description="Additional notes or requests")

    class Config:
        json_schema_extra = {
            "example": {
                "userId": "user_123",
                "vin": "YV1ABC123",
                "retailerId": "retailer_001",
                "serviceIds": ["service_001", "service_006"],
                "dateTime": "2025-01-01T09:00:00Z",
                "transportationOption": "loaner",
                "notes": "Please check tire pressure as well"
            }
        }


class Booking(BaseModel):
    """Confirmed booking information."""
    id: str = Field(..., description="Unique booking identifier")
    userId: str = Field(..., description="User ID")
    vin: str = Field(..., description="Vehicle VIN")
    vehicle: Optional[Vehicle] = Field(None, description="Full vehicle details")
    retailerId: str = Field(..., description="Retailer ID")
    retailer: Optional[Retailer] = Field(None, description="Full retailer details")
    serviceIds: List[str] = Field(..., description="Service IDs")
    services: Optional[List[Service]] = Field(None, description="Full service details")
    dateTime: datetime = Field(..., description="Appointment date/time")
    estimatedCompletion: Optional[datetime] = Field(None, description="Estimated completion")
    status: BookingStatus = Field(default=BookingStatus.PENDING, description="Booking status")
    transportationOption: TransportationOption = Field(..., description="Transportation option")
    confirmationNumber: str = Field(..., description="Booking confirmation number")
    notes: Optional[str] = Field(None, description="Booking notes")
    createdAt: datetime = Field(default_factory=datetime.utcnow, description="Creation timestamp")
    updatedAt: datetime = Field(default_factory=datetime.utcnow, description="Last update timestamp")

    class Config:
        json_schema_extra = {
            "example": {
                "id": "booking_001",
                "userId": "user_123",
                "vin": "YV1ABC123",
                "retailerId": "retailer_001",
                "serviceIds": ["service_001"],
                "dateTime": "2025-01-01T09:00:00Z",
                "status": "confirmed",
                "transportationOption": "loaner",
                "confirmationNumber": "VVC-2024-12345",
                "createdAt": "2024-12-31T10:00:00Z"
            }
        }
