"""Booking persistence with Redis support."""

import json
import logging
from typing import Dict, List, Optional
from datetime import datetime
from app.models.domain import Booking, BookingStatus
from app.config import Settings

logger = logging.getLogger(__name__)

try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False


class BookingStore:
    """Persistent storage for bookings using Redis (with in-memory fallback)."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._memory_store: Dict[str, Booking] = {}
        self.redis_client = None

        if settings.USE_REDIS and REDIS_AVAILABLE:
            try:
                self.redis_client = redis.from_url(
                    settings.REDIS_URL,
                    password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
                    decode_responses=True,
                    encoding="utf-8"
                )
                logger.info("BookingStore: Redis client initialized")
            except Exception as e:
                logger.warning(f"BookingStore: Redis initialization failed: {e}. Falling back to in-memory storage")
                self.redis_client = None
        elif settings.USE_REDIS and not REDIS_AVAILABLE:
            logger.warning("BookingStore: Redis enabled but redis package not installed. Falling back to in-memory storage")

    async def save_booking(self, booking: Booking) -> None:
        """Save or update a booking."""
        booking.updatedAt = datetime.utcnow()

        if self.redis_client:
            try:
                # Store booking data
                booking_key = f"booking:{booking.id}"
                await self.redis_client.setex(
                    booking_key,
                    self.settings.REDIS_TTL,
                    booking.model_dump_json()
                )

                # Add booking ID to user's booking set
                user_bookings_key = f"user:{booking.userId}:bookings"
                await self.redis_client.sadd(user_bookings_key, booking.id)
                await self.redis_client.expire(user_bookings_key, self.settings.REDIS_TTL)

                logger.info(f"Booking {booking.id} saved to Redis")
            except Exception as e:
                logger.warning(f"Redis save failed for booking {booking.id}: {e}. Falling back to in-memory storage")
                self._memory_store[booking.id] = booking
        else:
            self._memory_store[booking.id] = booking

    async def get_booking(self, booking_id: str) -> Optional[Booking]:
        """Get a booking by ID."""
        if self.redis_client:
            try:
                booking_key = f"booking:{booking_id}"
                data = await self.redis_client.get(booking_key)

                if data:
                    return Booking.model_validate_json(data)
            except Exception as e:
                logger.warning(f"Redis get failed for booking {booking_id}: {e}")

        return self._memory_store.get(booking_id)

    async def get_user_bookings(
        self,
        user_id: str,
        include_past: bool = False
    ) -> List[Booking]:
        """Get all bookings for a user."""
        bookings = []

        if self.redis_client:
            try:
                user_bookings_key = f"user:{user_id}:bookings"
                booking_ids = await self.redis_client.smembers(user_bookings_key)

                for booking_id in booking_ids:
                    booking = await self.get_booking(booking_id)
                    if booking:
                        bookings.append(booking)
            except Exception as e:
                logger.warning(f"Redis list failed for user {user_id}: {e}")
        else:
            bookings = [
                booking for booking in self._memory_store.values()
                if booking.userId == user_id
            ]

        # Filter out past bookings if requested
        if not include_past:
            now = datetime.utcnow()
            bookings = [
                b for b in bookings
                if b.status not in [BookingStatus.COMPLETED, BookingStatus.CANCELLED]
                and b.dateTime > now
            ]

        return sorted(bookings, key=lambda b: b.dateTime)

    async def cancel_booking(self, booking_id: str) -> bool:
        """Cancel a booking."""
        booking = await self.get_booking(booking_id)
        if booking:
            booking.status = BookingStatus.CANCELLED
            booking.updatedAt = datetime.utcnow()
            await self.save_booking(booking)
            return True
        return False

    async def delete_booking(self, booking_id: str, user_id: str) -> bool:
        """Permanently delete a booking."""
        if self.redis_client:
            try:
                booking_key = f"booking:{booking_id}"
                user_bookings_key = f"user:{user_id}:bookings"

                await self.redis_client.delete(booking_key)
                await self.redis_client.srem(user_bookings_key, booking_id)
                return True
            except Exception as e:
                logger.warning(f"Redis delete failed for booking {booking_id}: {e}")

        if booking_id in self._memory_store:
            del self._memory_store[booking_id]
            return True

        return False

    async def close(self):
        """Close Redis connection."""
        if self.redis_client:
            await self.redis_client.close()
